"""Re-execute every reference of a union twice in isolated containers.

This measures that a reference runs and is deterministic, and that the generated
evaluator accepts that output and rejects altered ones. It does not show that the
reference is scientifically correct: no independent calculation is made here.
"""

import argparse
import base64
import hashlib
import json
import subprocess
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

if __package__ in (None, ""):
    import sys

    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.audit_diversified_continuation import DOCKER, IMAGE  # noqa: E402
from scripts.tolerant_evaluator import agrees  # noqa: E402

EVALUATOR = Path(__file__).with_name("tolerant_evaluator.py")
# Archived answers are withheld from the container so outputs are produced afresh.
ARCHIVED = ("gold_results/", "benchmark/eval_programs/")
ARCHIVED_NAMES = {"validation-reference.json", "independent-oracle-result.json"}

WORKER = r"""
import base64, copy, contextlib, io, json, os, pathlib, runpy, signal, subprocess, sys
signal.alarm(80)
payload = json.load(sys.stdin)
root = pathlib.Path('/tmp/t'); root.mkdir()
for name, blob in payload['files'].items():
    p = root / name; p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(base64.b64decode(blob))
run = subprocess.run([sys.executable, '-B', 'gold_program.py'], cwd=root,
                     capture_output=True, timeout=60)
if run.returncode:
    print(json.dumps({'status': 'REFERENCE_FAILED',
                      'reason': run.stderr.decode(errors='replace')[-600:]}))
    raise SystemExit
outputs = {}
for p in sorted(root.rglob('*.json')):
    rel = p.relative_to(root).as_posix()
    if rel not in payload['files']:
        outputs[rel] = p.read_text()
controls = {}
names = [pathlib.PurePosixPath(n).name for n in outputs]
if outputs and len(set(names)) == len(names):
    (root / 'gold_results').mkdir(exist_ok=True)
    values = {pathlib.PurePosixPath(n).name: json.loads(t) for n, t in outputs.items()}
    for n, v in values.items():
        (root / 'gold_results' / n).write_text(json.dumps(v))
    (root / 'eval_generated.py').write_text(payload['evaluator'])
    def alter(v):
        if isinstance(v, bool): return not v
        if isinstance(v, (int, float)): return v + max(1.0, abs(v))
        if isinstance(v, str): return v + '_wrong'
        if v is None: return 0
        v = copy.deepcopy(v)
        if v:
            k = 0 if isinstance(v, list) else next(iter(v))
            v[k] = alter(v[k])
            return v
        return [0] if isinstance(v, list) else {'wrong': 0}
    first = next(iter(values))
    cases = {'accepts_reference': (values, True),
             'rejects_altered_value': ({**values, first: alter(values[first])}, False),
             'rejects_extra_content': ({**values, first: [values[first], 0]}, False),
             'rejects_missing_file': ({}, False)}
    for label, (files, wanted) in cases.items():
        folder = root / 'controls' / label; folder.mkdir(parents=True)
        for n, v in files.items():
            (folder / n).write_text(json.dumps(v))
        sys.argv = ['eval_generated.py', str(folder)]
        stream = io.StringIO()
        with contextlib.redirect_stdout(stream):
            runpy.run_path(str(root / 'eval_generated.py'), run_name='__main__')
        controls[label] = json.loads(stream.getvalue())['valid'] is wanted
print(json.dumps({'status': 'EXECUTED', 'outputs': outputs, 'controls': controls}))
"""


def sha(blob):
    return hashlib.sha256(blob).hexdigest()


def run_once(files):
    payload = {
        "files": {name: base64.b64encode(blob).decode() for name, blob in files.items()},
        "evaluator": EVALUATOR.read_text(),
    }
    try:
        done = subprocess.run(
            [*DOCKER, "-c", WORKER],
            input=json.dumps(payload).encode(),
            capture_output=True,
            timeout=100,
            check=False,
        )
        if done.returncode:
            reason = done.stderr.decode(errors="replace")[-600:]
            return {"status": "DOCKER_FAILED", "reason": reason}
        return json.loads(done.stdout)
    except subprocess.TimeoutExpired:
        return {"status": "DOCKER_TIMEOUT"}


def check(task, files):
    inputs = {
        name: blob
        for name, blob in files.items()
        if not name.startswith(ARCHIVED) and name not in ARCHIVED_NAMES
    }
    first, second = run_once(inputs), run_once(inputs)
    row = {"task_id": task, "runs": [first["status"], second["status"]]}
    if first["status"] != "EXECUTED" or second["status"] != "EXECUTED":
        row.update(status="REFERENCE_NOT_REPRODUCED", reason=first.get("reason", "")[-300:])
        return row, {}
    outputs = first["outputs"]
    if not outputs or outputs != second["outputs"]:
        row["status"] = "NO_OUTPUT" if not outputs else "NONDETERMINISTIC_OUTPUT"
        return row, {}
    archived = {
        name: blob
        for name, blob in files.items()
        if name.endswith(".json") and (name.startswith(ARCHIVED) or name in ARCHIVED_NAMES)
    }
    comparisons = {}
    for name, blob in archived.items():
        value = json.loads(blob)
        fresh = [json.loads(text) for text in outputs.values()]
        comparisons[name] = any(agrees(item, value) for item in fresh)
    row.update(
        status="REEXECUTED_TWICE_IDENTICAL",
        output_sha256={name: sha(text.encode()) for name, text in outputs.items()},
        evaluator_controls=first["controls"],
        evaluator_controls_pass=bool(first["controls"]) and all(first["controls"].values()),
        archived_output_comparison=comparisons,
    )
    return row, outputs


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--union", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=6)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    tasks = {}
    with ZipFile(args.union) as archive:
        for name in archive.namelist():
            parts = name.split("/", 2)
            if parts[0] == "matched_tasks" and len(parts) == 3 and not name.endswith("/"):
                tasks.setdefault(parts[1], {})[parts[2]] = archive.read(name)
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        results = list(pool.map(lambda item: check(*item), sorted(tasks.items())))
    rows = [row for row, _ in results]
    with ZipFile(args.output / "reexecuted-gold-outputs.PRIVATE.zip", "w", ZIP_DEFLATED) as bundle:
        for row, outputs in results:
            for name, text in outputs.items():
                bundle.writestr(
                    f"matched_tasks/{row['task_id']}/gold_results/{Path(name).name}", text
                )
    summary = {
        "created_at_utc": datetime.now(UTC).isoformat(),
        "union_sha256": sha(args.union.read_bytes()),
        "image": IMAGE,
        "tasks": len(rows),
        "status": dict(Counter(row["status"] for row in rows)),
        "evaluator_controls_pass": sum(row.get("evaluator_controls_pass", False) for row in rows),
        "tasks_with_archived_output": sum(
            bool(row.get("archived_output_comparison")) for row in rows
        ),
        "archived_output_all_match": sum(
            bool(row.get("archived_output_comparison"))
            and all(row["archived_output_comparison"].values())
            for row in rows
        ),
        "independent_correctness": "NOT_MEASURED",
    }
    (args.output / "reexecution-ledger.json").write_text(
        json.dumps({**summary, "rows": rows}, indent=1, sort_keys=True) + "\n"
    )
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
