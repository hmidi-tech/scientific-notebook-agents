"""Behaviour of D3-Gym-generated evaluators on a stratified sample of the 1,958 export.

Design (fixed before the run):

* Population: all 1,958 tasks of ``d3_creation_1958_combined.zip`` (Stage-4
  PASS in the team's two creation runs), including evaluators that are not
  valid Python, sorted by task ID.
* Sample: 20 tasks per source group (NOAA air, ocean, precipitation; Zenodo
  record 8276087; other Zenodo records), seed 20261216, 100 tasks.
* Controls, derived from the stored gold output with
  ``paper_sandbox_audit.derive_controls``: the gold output itself (expected
  accept), a wrong value (``v + max(1, |v|)`` or a changed string; expected
  reject), a missing output (reject) and truncated JSON (reject).
* Execution: each generated evaluator is untrusted model-written code. It runs
  only inside the Docker sandbox of the union audit (no network, read-only
  root, unprivileged user, no capabilities, 1 CPU, 1 GiB, 128 processes), with
  D3-Gym's interface: ``eval()`` is called from the task directory and returns
  ``(passed, message)``. A crash, timeout (60 s per control) or non-boolean
  result counts as *not as expected*.
* Score: share of applicable controls with the expected verdict, per control
  and per group. No model is called.

Usage::

    python scripts/paper_creation_evaluators.py --creation-zip <zip> --image sna-sci:v3
"""

from __future__ import annotations

import argparse
import ast
import json
import random
import subprocess
import sys
import tempfile
import zipfile
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from paper_creation_audit import CREATION_SHA256, source_group  # noqa: E402
from paper_sandbox_audit import EXPECTED, derive_controls, docker, wilson  # noqa: E402

OUT = ROOT / "paper" / "data" / "creation_evaluators.json"
CONTROLS = ("positive", "wrong_value", "missing_output", "malformed_json")
GOLD_DIR = "benchmark/eval_programs/gold_results/"

DRIVER = r"""
import json, os, shutil, subprocess, sys
RUN = ("import json,runpy,sys; ns=runpy.run_path('eval_script.py'); r=ns['eval']();"
       "ok=r[0] if isinstance(r,(tuple,list)) else r;"
       "print('VERDICT', json.dumps(ok if isinstance(ok,bool) else None))")
out = {}
for control in sorted(os.listdir('/controls')):
    work = f'/tmp/{control}'
    os.makedirs(work)
    shutil.copy('/task/eval_script.py', work)
    os.symlink('/task/benchmark', f'{work}/benchmark')
    os.symlink(f'/controls/{control}', f'{work}/pred_results')
    try:
        p = subprocess.run([sys.executable, '-c', RUN], cwd=work, capture_output=True,
                           text=True, timeout=60)
        lines = [l for l in p.stdout.splitlines() if l.startswith('VERDICT ')]
        out[control] = json.loads(lines[-1][8:]) if lines else 'CRASH'
    except subprocess.TimeoutExpired:
        out[control] = 'TIMEOUT'
print('RESULT', json.dumps(out))
"""


def sample(task_ids: list[str], per_group: int, seed: int) -> list[str]:
    rng = random.Random(seed)
    groups = defaultdict(list)
    for task_id in sorted(task_ids):
        groups[source_group(task_id)].append(task_id)
    return [
        t for g in sorted(groups) for t in rng.sample(groups[g], min(per_group, len(groups[g])))
    ]


def check_task(archive: zipfile.ZipFile, prefix: str, image: str, work: Path) -> dict:
    members = [m for m in archive.namelist() if m.startswith(prefix) and not m.endswith("/")]
    task = work / "task"
    for member in members:
        rel = member[len(prefix) :]
        if rel == "eval_script.py" or rel.startswith("benchmark/"):
            target = task / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(archive.read(member))
    gold = {
        m[len(prefix) + len(GOLD_DIR) :]: archive.read(m)
        for m in members
        if m[len(prefix) :].startswith(GOLD_DIR)
    }
    derived = derive_controls(gold)
    controls = work / "controls"
    applicable = []
    for name in CONTROLS:
        if derived.get(name) is None:
            continue
        applicable.append(name)
        (controls / name).mkdir(parents=True)
        for fname, data in derived[name].items():
            (controls / name / fname).write_bytes(data)
    (work / "driver.py").write_text(DRIVER)
    for path in [work, *work.rglob("*")]:
        path.chmod(0o755 if path.is_dir() else 0o644)
    try:
        proc, _ = docker(
            [
                "-v", f"{task}:/task:ro",
                "-v", f"{controls}:/controls:ro",
                "-v", f"{work / 'driver.py'}:/driver.py:ro",
                image, "python", "/driver.py",
            ],
            timeout=600,
        )  # fmt: skip
        lines = [x for x in proc.stdout.splitlines() if x.startswith("RESULT ")]
        verdicts = json.loads(lines[-1][7:]) if lines else {}
    except subprocess.TimeoutExpired:
        verdicts = {}
    try:
        ast.parse((task / "eval_script.py").read_text(encoding="utf-8"))
        parses = True
    except SyntaxError:
        parses = False
    return {
        "_evaluator_is_python": parses,
        **{
            name: {
                "verdict": verdicts.get(name, "NO_RESULT"),
                "as_expected": verdicts.get(name) is EXPECTED[name],
            }
            for name in applicable
        },
    }


def summarize(results: dict[str, dict]) -> dict:
    def tally(rows):
        out = {}
        for name in CONTROLS:
            cells = [r[name] for r in rows if name in r]
            k = sum(c["as_expected"] for c in cells)
            out[name] = {
                "as_expected": k,
                "applicable": len(cells),
                "wilson95": wilson(k, len(cells)),
            }
        out["all_controls_as_expected"] = sum(
            all(c["as_expected"] for c in r.values()) for r in rows
        )
        out["tasks"] = len(rows)
        return out

    python_rows = [r for r in results.values() if r["_evaluator_is_python"]]
    results = {t: {k: v for k, v in r.items() if not k.startswith("_")} for t, r in results.items()}
    by_group = defaultdict(list)
    for task_id, row in results.items():
        by_group[source_group(task_id)].append(row)
    crashes = sum(
        c["verdict"] in ("CRASH", "TIMEOUT", "NO_RESULT", None)
        for r in results.values()
        for c in r.values()
    )
    return {
        "ALL": tally(list(results.values())),
        **{g: tally(rows) for g, rows in sorted(by_group.items())},
        "crash_timeout_or_non_boolean_verdicts": crashes,
        "evaluators_that_are_python": len(python_rows),
        "python_evaluators_all_controls_as_expected": sum(
            all(c["as_expected"] for k, c in r.items() if not k.startswith("_"))
            for r in python_rows
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--creation-zip", type=Path, required=True)
    parser.add_argument("--image", required=True, help="Local image (never pulled).")
    parser.add_argument("--per-group", type=int, default=20)
    parser.add_argument("--seed", type=int, default=20261216)
    parser.add_argument("--output", type=Path, default=OUT)
    args = parser.parse_args()

    import hashlib

    digest = hashlib.sha256()
    with args.creation_zip.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 23), b""):
            digest.update(block)
    if digest.hexdigest() != CREATION_SHA256:
        raise SystemExit(f"creation export SHA-256 mismatch: {digest.hexdigest()}")

    with zipfile.ZipFile(args.creation_zip) as archive:
        root = archive.namelist()[0].split("/")[0]
        task_ids = sorted(
            {m.split("/")[1] for m in archive.namelist() if m.count("/") >= 2 and "/task_" in m}
        )
        chosen = sample(task_ids, args.per_group, args.seed)
        results = {}
        for i, task_id in enumerate(chosen, 1):
            with tempfile.TemporaryDirectory(prefix="sna-evalcheck-") as tmp:
                results[task_id] = check_task(archive, f"{root}/{task_id}/", args.image, Path(tmp))
            ok = all(c["as_expected"] for k, c in results[task_id].items() if k[0] != "_")
            print(f"[{i}/{len(chosen)}] {task_id}: {'ok' if ok else 'NOT as expected'}", flush=True)

    report = {
        "status": "MEASURED_IN_THIS_RUN",
        "design": {
            "population": len(task_ids),
            "per_group": args.per_group,
            "seed": args.seed,
            "controls": {c: EXPECTED[c] for c in CONTROLS},
            "image": args.image,
            "timeout_seconds_per_control": 60,
        },
        "summary": summarize(results),
        # Task IDs and verdicts only; no gold values, programs or evaluator text.
        "per_task": results,
    }
    args.output.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report["summary"], indent=1))


if __name__ == "__main__":
    main()
