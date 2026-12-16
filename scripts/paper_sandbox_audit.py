"""Fresh sandboxed re-execution and evaluator controls on a random task sample.

For a stratified random sample of the private 1,064-task union this script:

1. runs each reference (gold) program twice in a fresh container with no
   network, a read-only root file system, read-only inputs, an unprivileged
   user, all capabilities dropped and CPU, memory, PID and time limits;
2. compares both outputs byte for byte with the archived gold output;
3. runs the archived evaluator, in a separate container, on a positive control
   (the frozen output) and on derived controls: wrong value, missing output,
   malformed JSON, non-finite value, relative-tolerance boundary (on a float
   with magnitude at least 1e-3, so that the relative term dominates the
   absolute tolerance), absolute offsets near zero, integer written as float,
   reordered object keys and a reversed list.

Every control is derived from the archived gold output by this trusted script.
No model output is involved: a positive control is only a control, not a solved
task. Results go to ``paper/data/sandbox_audit.json`` (aggregates plus per-task
verdicts; no gold values or hashes are written).

Usage::

    python scripts/paper_sandbox_audit.py --handoff <dir> --curator <dir> \\
        --image sna-sci:v3 --per-family 20 --seed 20261216
"""

from __future__ import annotations

import argparse
import copy
import csv
import hashlib
import json
import math
import random
import re
import shutil
import subprocess
import tempfile
import time
import uuid
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "paper" / "data" / "sandbox_audit.json"

SANDBOX = [
    "--rm",
    "--network",
    "none",
    "--read-only",
    "--user",
    "65534:65534",
    "--cap-drop",
    "ALL",
    "--security-opt",
    "no-new-privileges",
    "--cpus",
    "1",
    "--memory",
    "1g",
    "--pids-limit",
    "128",
    "--tmpfs",
    "/tmp:rw,size=64m",
    "-e",
    "HOME=/tmp",
    "-e",
    "MPLBACKEND=Agg",
]

# Expected evaluator verdict for each control under the archived contract.
EXPECTED = {
    "positive": True,
    "wrong_value": False,
    "missing_output": False,
    "malformed_json": False,
    "non_finite": False,
    "within_tolerance": True,
    "beyond_tolerance": False,
    "int_as_float": True,
    "reordered_keys": True,
    "reversed_list": False,
    "absolute_within": True,
    "near_zero_beyond": False,
}
# Evaluator contract (archived eval_script.py, identical for all tasks):
# math.isclose(actual, expected, rel_tol=1e-8, abs_tol=1e-9).
REL_TOL, ABS_TOL = 1e-8, 1e-9
# Relative perturbations are applied only to |v| >= this value, so that a 1e-5
# relative change (>= 1e-8 absolute) clearly exceeds both tolerance terms.
TOLERANCE_MIN_MAGNITUDE = 1e-3
ORDER_WORDS = re.compile(r"\b(sort|sorted|order|ordered|ascending|descending|rank|chronolog)", re.I)

DRIVER = r"""
import json, subprocess, sys
from pathlib import Path
out = {}
for control in sorted(Path('/controls').iterdir()):
    proc = subprocess.run([sys.executable, '/eval/eval_script.py', str(control)],
                          capture_output=True, text=True, timeout=60)
    try:
        out[control.name] = json.loads(proc.stdout.strip().splitlines()[-1])['valid']
    except Exception:
        out[control.name] = None
print(json.dumps(out))
"""


def _leaves(node, path=()):
    """Yield (path, value) for scalar leaves of a JSON document."""
    if isinstance(node, dict):
        for key, value in node.items():
            yield from _leaves(value, path + (key,))
    elif isinstance(node, list):
        for index, value in enumerate(node):
            yield from _leaves(value, path + (index,))
    else:
        yield path, node


def _set(doc, path, value):
    target = doc
    for key in path[:-1]:
        target = target[key]
    target[path[-1]] = value


def _first(doc, predicate):
    return next((p for p, v in _leaves(doc) if predicate(v)), None)


def _is_float(v):
    return type(v) is float and math.isfinite(v) and v != 0.0


def _is_tolerance_float(v):
    return _is_float(v) and abs(v) >= TOLERANCE_MIN_MAGNITUDE


def _is_finite_float(v):
    return type(v) is float and math.isfinite(v)


def _is_int(v):
    return type(v) is int


def derive_controls(gold: dict[str, bytes]) -> dict[str, dict[str, bytes] | None]:
    """Build control prediction directories from the archived gold files.

    Returns ``None`` for a control that does not apply to this output (for
    example, no float leaf for a tolerance test).
    """
    if not gold:
        raise ValueError("no archived gold output to derive controls from")
    # Only the first gold file (by name) is perturbed; others are copied as is.
    name, raw = sorted(gold.items())[0]
    doc = json.loads(raw)
    controls: dict[str, dict[str, bytes] | None] = {
        "positive": dict(gold),
        "missing_output": {},
        # Truncate and append an opening brace, so the bytes cannot parse as
        # JSON even when a truncated scalar would (for example "12" -> "1").
        "malformed_json": {**gold, name: raw[: max(1, len(raw) // 2)] + b"{"},
    }

    def variant(path, value):
        if path is None:
            return None
        if path == ():
            new = value  # the whole document is one scalar
        else:
            new = copy.deepcopy(doc)
            _set(new, path, value)
        return {**gold, name: json.dumps(new, allow_nan=True).encode()}

    def value_at(path):
        return dict(_leaves(doc))[path]

    numeric = _first(doc, lambda v: _is_float(v) or (_is_int(v) and not isinstance(v, bool)))
    string = _first(doc, lambda v: isinstance(v, str))
    if numeric is not None:
        v = value_at(numeric)
        controls["wrong_value"] = variant(numeric, v + max(1, abs(v)))
    elif string is not None:
        controls["wrong_value"] = variant(string, value_at(string) + "_x")
    else:
        controls["wrong_value"] = None
    fpath = _first(doc, _is_float)
    controls["non_finite"] = variant(fpath, float("nan")) if fpath is not None else None
    tpath = _first(doc, _is_tolerance_float)
    if tpath is not None:
        v = value_at(tpath)
        controls["within_tolerance"] = variant(tpath, v * (1 + 1e-10))
        controls["beyond_tolerance"] = variant(tpath, v * (1 + 1e-5))
    else:
        controls["within_tolerance"] = controls["beyond_tolerance"] = None
    # Absolute branch of the contract, near zero: for |v| < 0.05 the relative
    # term (1e-8 |v|) is below abs_tol, so a 5e-10 shift is accepted only through
    # abs_tol; a 1e-6 shift of a value with |v| < 1e-2 exceeds both terms.
    apath = _first(doc, lambda v: _is_finite_float(v) and abs(v) < 0.05)
    controls["absolute_within"] = (
        variant(apath, value_at(apath) + ABS_TOL / 2) if apath is not None else None
    )
    zpath = _first(doc, lambda v: _is_finite_float(v) and abs(v) < 1e-2)
    controls["near_zero_beyond"] = (
        variant(zpath, value_at(zpath) + 1e-6) if zpath is not None else None
    )
    ipath = _first(doc, lambda v: _is_int(v) and not isinstance(v, bool))
    controls["int_as_float"] = variant(ipath, float(value_at(ipath))) if ipath is not None else None
    dict_path = _find_container(doc, dict, 2)
    if dict_path is not None:
        new = copy.deepcopy(doc)
        target = _get(new, dict_path)
        reordered = dict(reversed(list(target.items())))
        if dict_path:
            _set(new, dict_path, reordered)
        else:
            new = reordered
        controls["reordered_keys"] = {**gold, name: json.dumps(new).encode()}
    else:
        controls["reordered_keys"] = None
    list_path = _find_container(doc, list, 2, distinct=True)
    if list_path is not None:
        new = copy.deepcopy(doc)
        reversed_list = list(reversed(_get(new, list_path)))
        if list_path:
            _set(new, list_path, reversed_list)
        else:
            new = reversed_list
        controls["reversed_list"] = {**gold, name: json.dumps(new).encode()}
    else:
        controls["reversed_list"] = None
    return controls


def _get(doc, path):
    for key in path:
        doc = doc[key]
    return doc


def _find_container(doc, kind, min_len, path=(), distinct=False):
    if isinstance(doc, kind) and len(doc) >= min_len:
        if not distinct or list(reversed(doc)) != list(doc):
            return path
    children = (
        doc.items() if isinstance(doc, dict) else enumerate(doc) if isinstance(doc, list) else []
    )
    for key, value in children:
        found = _find_container(value, kind, min_len, path + (key,), distinct)
        if found is not None:
            return found
    return None


def _readable_copy(src: Path, dst: Path) -> Path:
    """Copy a tree with world-readable modes so the unprivileged user can read it."""
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(src, dst)
    for path in [dst, *dst.rglob("*")]:
        path.chmod(0o755 if path.is_dir() else 0o644)
    return dst


def docker(args, timeout):
    """Run one sandbox container; on timeout, kill it before re-raising."""
    name = f"sna-audit-{uuid.uuid4().hex[:12]}"
    start = time.monotonic()
    try:
        proc = subprocess.run(
            ["docker", "run", "--name", name, *SANDBOX, *args],
            capture_output=True,
            text=True,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        # Killing the client does not stop the container; stop only our own.
        subprocess.run(["docker", "kill", name], capture_output=True, timeout=30)
        raise
    return proc, time.monotonic() - start


def run_reference(task_dir: Path, image: str, work: Path, timeout: int):
    """Run one gold program in a fresh sandbox; return output files and status."""
    if work.exists():
        shutil.rmtree(work)
    work.mkdir(parents=True)
    shutil.copyfile(task_dir / "gold_program.py", work / "gold_program.py")
    (work / "gold_program.py").chmod(0o644)
    # Parameterized references read computation.json next to the program.
    if (task_dir / "computation.json").exists():
        shutil.copyfile(task_dir / "computation.json", work / "computation.json")
        (work / "computation.json").chmod(0o644)
    (work / "pred_results").mkdir()
    (work / "benchmark").mkdir()
    for path in (work, work / "pred_results", work / "benchmark"):
        path.chmod(0o777)
    inputs = _readable_copy(task_dir / "benchmark", work.parent / f"{work.name}-inputs")
    try:
        proc, seconds = docker(
            [
                "-v",
                f"{work}:/work:rw",
                "-v",
                f"{inputs.resolve()}:/work/benchmark:ro",
                "-w",
                "/work",
                image,
                "python",
                "gold_program.py",
            ],
            timeout,
        )
    except subprocess.TimeoutExpired:
        return {}, "TIMEOUT", timeout
    outputs = {p.name: p.read_bytes() for p in sorted((work / "pred_results").glob("*.json"))}
    status = "OK" if proc.returncode == 0 and outputs else f"EXIT_{proc.returncode}"
    return outputs, status, seconds


def run_controls(eval_dir: Path, controls: dict, image: str, work: Path, timeout: int):
    cdir = work / "controls"
    if cdir.exists():
        shutil.rmtree(cdir)
    cdir.mkdir(parents=True)
    for cname, files in controls.items():
        if files is None:
            continue
        target = cdir / cname
        target.mkdir()
        for fname, data in files.items():
            (target / fname).write_bytes(data)
    for path in [cdir, *cdir.rglob("*")]:
        path.chmod(0o755 if path.is_dir() else 0o644)
    (work / "driver.py").write_text(DRIVER)
    (work / "driver.py").chmod(0o644)
    eval_dir = _readable_copy(eval_dir, work / "eval")
    try:
        proc, _ = _docker_controls(eval_dir, cdir, work, image, timeout)
    except subprocess.TimeoutExpired:
        return {"_error": "TIMEOUT"}
    try:
        return json.loads(proc.stdout.strip().splitlines()[-1])
    except (IndexError, json.JSONDecodeError):
        return {"_error": proc.stderr[-500:]}


def _docker_controls(eval_dir: Path, cdir: Path, work: Path, image: str, timeout: int):
    return docker(
        [
            "-v",
            f"{eval_dir.resolve()}:/eval:ro",
            "-v",
            f"{cdir}:/controls:ro",
            "-v",
            f"{(work / 'driver.py')}:/driver.py:ro",
            image,
            "python",
            "/driver.py",
        ],
        timeout,
    )


def sample(ledger: list[dict], per_family: int, seed: int) -> list[dict]:
    rng = random.Random(seed)
    by_family = defaultdict(list)
    for row in sorted(ledger, key=lambda r: r["task_id"]):
        by_family[row["diversity_family"]].append(row)
    chosen = []
    for family in sorted(by_family):
        chosen.extend(rng.sample(by_family[family], min(per_family, len(by_family[family]))))
    return chosen


def exact_lower_bound(k: int, n: int, alpha: float = 0.05) -> float | None:
    """One-sided Clopper-Pearson lower bound; closed form when k == n."""
    if n == 0:
        return None
    if k == n:
        return alpha ** (1.0 / n)
    raise NotImplementedError("only the all-success case is needed here")


def wilson(k: int, n: int, z: float = 1.959964) -> list[float]:
    if n == 0:
        return [0.0, 1.0]
    p = k / n
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return [max(0.0, centre - half), min(1.0, centre + half)]


def run_audit(
    handoff: Path,
    curator: Path,
    image: str = "sna-sci:v3",
    per_family: int = 20,
    seed: int = 20261216,
    timeout: int = 120,
    progress=print,
) -> dict:
    """Sample, re-execute and control-test tasks; return the result document.

    ``progress`` receives one row dict per finished task.
    """
    args = argparse.Namespace(
        handoff=handoff,
        curator=curator,
        image=image,
        per_family=per_family,
        seed=seed,
        timeout=timeout,
    )
    ledger = list(csv.DictReader((args.handoff / "evidence-ledger.PRIVATE.csv").open()))
    chosen = sample(ledger, args.per_family, args.seed)
    image_id = subprocess.run(
        ["docker", "image", "inspect", "--format", "{{.Id}}", args.image],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    docker_version = subprocess.run(
        ["docker", "version", "--format", "{{.Server.Version}}"], capture_output=True, text=True
    ).stdout.strip()

    rows = []
    (ROOT / ".local").mkdir(exist_ok=True)
    scratch = Path(tempfile.mkdtemp(prefix="sna-sandbox-", dir=ROOT / ".local"))
    try:
        for row in chosen:
            tid = row["task_id"]
            task_dir = args.curator / "union" / "matched_tasks" / tid
            eval_dir = args.curator / "evaluation" / "matched_tasks" / tid
            gold = {
                p.name: p.read_bytes() for p in sorted((eval_dir / "gold_results").glob("*.json"))
            }
            runs = []
            for i in range(2):
                outputs, status, seconds = run_reference(
                    task_dir, args.image, scratch / tid / f"run{i}", args.timeout
                )
                runs.append(
                    {
                        "status": status,
                        "seconds": round(seconds, 3),
                        # Hashes of outputs are kept in memory only: a published
                        # hash of a gold output would act as an answer oracle.
                        "_digest": {k: hashlib.sha256(v).hexdigest() for k, v in outputs.items()},
                        "matches_archived_gold": outputs == gold,
                    }
                )
            # Pop output hashes unconditionally: they must never be published.
            digests = [r.pop("_digest") for r in runs]
            controls = derive_controls(gold)
            verdicts = run_controls(eval_dir, controls, args.image, scratch / tid, args.timeout)
            rows.append(
                {
                    "task_id": tid,
                    "diversity_family": row["diversity_family"],
                    "historical_correctness_evidence": row["historical_correctness_evidence"],
                    "reference_program_sha256": row["reference_program_sha256"],
                    "instruction_mentions_order": bool(
                        ORDER_WORDS.search((task_dir / "task_instruction.txt").read_text())
                    ),
                    "runs": runs,
                    "repeatable": all(r["status"] == "OK" for r in runs)
                    and digests[0] == digests[1],
                    "matches_archived_gold": all(r["matches_archived_gold"] for r in runs),
                    "controls": {
                        c: verdicts.get(c) for c in EXPECTED if controls.get(c) is not None
                    },
                }
            )
            progress(rows[-1])
    finally:
        shutil.rmtree(scratch, ignore_errors=True)

    n = len(rows)
    ok = sum(r["matches_archived_gold"] and r["repeatable"] for r in rows)
    control_summary = {}
    for cname, expected in EXPECTED.items():
        applicable = [r for r in rows if cname in r["controls"]]
        agree = sum(r["controls"][cname] is expected for r in applicable)
        control_summary[cname] = {
            "expected_verdict": expected,
            "applicable": len(applicable),
            "as_expected": agree,
            "unexpected_task_ids": [
                r["task_id"] for r in applicable if r["controls"][cname] is not expected
            ],
        }
    population_sizes = Counter(r["diversity_family"] for r in ledger)
    per_family = {}
    for family in sorted(population_sizes):
        fam_rows = [r for r in rows if r["diversity_family"] == family]
        k = sum(r["matches_archived_gold"] and r["repeatable"] for r in fam_rows)
        per_family[family] = {
            "population": population_sizes[family],
            "sampled": len(fam_rows),
            "reproduced": k,
            "distinct_reference_programs_in_sample": len(
                {r["reference_program_sha256"] for r in fam_rows}
            ),
            "exact_one_sided_95_lower_bound": (
                exact_lower_bound(k, len(fam_rows)) if k == len(fam_rows) else None
            ),
        }
    for r in rows:
        r.pop("reference_program_sha256")  # used for counting only, not published
    reversed_rows = [r for r in rows if "reversed_list" in r["controls"]]
    result = {
        "status": "MEASURED_IN_THIS_RUN",
        "date_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "population": len(ledger),
        "design": f"stratified by diversity_family, {args.per_family} per family, seed {args.seed}",
        "image": {"tag": args.image, "id": image_id},
        "docker_server_version": docker_version,
        "sandbox_flags": SANDBOX,
        "sampled": n,
        "strata": dict(Counter(r["diversity_family"] for r in rows)),
        "reexecuted_twice_identical_and_matching_archive": ok,
        "wilson95_unweighted": wilson(ok, n),
        "per_family": per_family,
        "stratified_point_estimate": sum(
            population_sizes[f] * v["reproduced"] / v["sampled"]
            for f, v in per_family.items()
            if v["sampled"]
        )
        / len(ledger),
        "evaluator_contract": {"rel_tol": REL_TOL, "abs_tol": ABS_TOL},
        "reversed_list_instruction_mentions_order": {
            "applicable": len(reversed_rows),
            "mentions_order": sum(r["instruction_mentions_order"] for r in reversed_rows),
            "method": "keyword heuristic on the instruction text",
        },
        "controls": control_summary,
        "note": (
            "Re-execution and evaluator controls test determinism and evaluator behaviour, "
            "not the scientific correctness of the reference. Interval and bounds assume "
            "independent draws; tasks share reference programs (see per_family), so they "
            "are descriptive only. All tasks use one byte-identical evaluator."
        ),
        "tasks": rows,
    }
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--handoff", type=Path, required=True)
    parser.add_argument("--curator", type=Path, required=True, help="Extracted curator archive")
    parser.add_argument("--image", default="sna-sci:v3")
    parser.add_argument("--per-family", type=int, default=20)
    parser.add_argument("--seed", type=int, default=20261216)
    parser.add_argument("--timeout", type=int, default=120)
    parser.add_argument("--output", type=Path, default=OUT)
    args = parser.parse_args()
    result = run_audit(
        args.handoff,
        args.curator,
        args.image,
        args.per_family,
        args.seed,
        args.timeout,
        progress=lambda r: print(
            r["task_id"], r["repeatable"], r["matches_archived_gold"], r["controls"]
        ),
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({k: v for k, v in result.items() if k != "tasks"}, indent=1))


if __name__ == "__main__":
    main()
