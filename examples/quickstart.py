"""End-to-end quickstart: build, execute, check and evaluate two scientific tasks.

Everything here is SYNTHETIC and offline. The input is a small, seeded table of
river-gauge readings that this script generates; it is not a recovered notebook
or real measurement. The run mirrors the production pipeline:

1. Specification and provenance for two tasks, one per construction route:
   a template group-by task (mean discharge per station) and a named-method
   task (Theil-Sen slope of discharge over time per station).
2. Task generation: instruction, input file, reference program,
   ``computation.json`` and ``provenance.json`` in the handoff layout.
3. Reference execution, twice, in a controlled environment: a Docker sandbox
   with the production flags when ``--docker-image`` names a local image, else
   an isolated subprocess (``python -I``, empty environment, timeout). The
   subprocess fallback is *not* an operating-system security boundary.
4. Oracle comparison against an independent implementation using exact
   rational arithmetic.
5. Evaluator controls with the production evaluator template
   (``scripts/tolerant_evaluator.py``) in a separate process: the frozen output
   and up to eleven derived controls (wrong value, missing file, malformed JSON,
   NaN, relative-tolerance boundary, absolute offset near zero, integer as float,
   key order, reversed list). A control that does not apply to an output (for
   example no list to reverse) is skipped and left out of the denominator.

No model is called. A positive control is a control, not a solved task.

Usage::

    python examples/quickstart.py                      # subprocess fallback
    python examples/quickstart.py --docker-image sna-sci:v3
"""

from __future__ import annotations

import argparse
import hashlib
import json
import random
import shutil
import subprocess
import sys
import time
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from scripts.paper_sandbox_audit import EXPECTED, SANDBOX, derive_controls  # noqa: E402

EVALUATOR_TEMPLATE = ROOT / "scripts" / "tolerant_evaluator.py"

INPUT_HEADER = ["station", "day", "discharge_m3s"]

GROUPBY_PROGRAM = '''\
"""Reference: mean discharge per station (SYNTHETIC quickstart task)."""
import csv, json
from pathlib import Path

params = json.loads(Path(__file__).with_name("computation.json").read_text())
groups = {}
with open("benchmark/datasets/input.csv", newline="") as handle:
    for row in csv.DictReader(handle):
        groups.setdefault(row[params["group"]], []).append(float(row[params["value"]]))
result = [{"station": key, "mean": sum(v) / len(v), "count": len(v)}
          for key, v in sorted(groups.items())]
Path("pred_results").mkdir(exist_ok=True)
Path("pred_results/result.json").write_text(json.dumps(result))
'''

THEIL_SEN_PROGRAM = '''\
"""Reference: Theil-Sen slope of discharge over day per station (SYNTHETIC)."""
import csv, json, statistics
from pathlib import Path

series = {}
with open("benchmark/datasets/input.csv", newline="") as handle:
    for row in csv.DictReader(handle):
        series.setdefault(row["station"], []).append(
            (float(row["day"]), float(row["discharge_m3s"])))
result = []
for station, points in sorted(series.items()):
    slopes = [(y2 - y1) / (x2 - x1) for i, (x1, y1) in enumerate(points)
              for x2, y2 in points[i + 1:] if x2 != x1]
    result.append({"station": station, "slope_per_day": statistics.median(slopes),
                   "pairs": len(slopes)})
Path("pred_results").mkdir(exist_ok=True)
Path("pred_results/result.json").write_text(json.dumps(result))
'''

TASKS = {
    "quickstart_groupby_mean_discharge": {
        "route": "TEMPLATE_GROUPBY",
        "instruction": (
            "Read benchmark/datasets/input.csv. For each station, compute the mean of "
            "discharge_m3s and the number of rows. Write pred_results/result.json as a "
            "JSON array of objects with keys station, mean and count, sorted by station."
        ),
        "computation": {"group": "station", "value": "discharge_m3s", "statistics": ["mean"]},
        "program": GROUPBY_PROGRAM,
    },
    "quickstart_theil_sen_trend": {
        "route": "NAMED_METHOD",
        "instruction": (
            "Read benchmark/datasets/input.csv. For each station, estimate the trend of "
            "discharge_m3s over day with the Theil-Sen estimator: the median of the slopes "
            "(y2 - y1) / (x2 - x1) over all pairs of rows with different day. Write "
            "pred_results/result.json as a JSON array of objects with keys station, "
            "slope_per_day and pairs (number of slopes), sorted by station."
        ),
        "computation": {"method": "theil_sen_slope"},
        "program": THEIL_SEN_PROGRAM,
    },
}


def synthetic_rows(seed: int = 7) -> list[list[str]]:
    """Seeded SYNTHETIC gauge readings: three stations, 12 days, linear trend + noise."""
    rng = random.Random(seed)
    rows = []
    for station, base, trend in (("A", 12.0, 0.25), ("B", 30.0, -0.5), ("C", 5.0, 0.0)):
        for day in range(1, 13):
            value = base + trend * day + rng.gauss(0, 1.0)
            rows.append([station, str(day), f"{value:.3f}"])
    return rows


def oracle(task_id: str, rows: list[list[str]]) -> list[dict]:
    """Independent implementation with exact rational arithmetic."""
    by_station: dict[str, list[tuple[Fraction, Fraction]]] = {}
    for station, day, value in rows:
        by_station.setdefault(station, []).append((Fraction(day), Fraction(value)))
    out = []
    for station in sorted(by_station):
        pts = by_station[station]
        if task_id == "quickstart_groupby_mean_discharge":
            mean = sum(y for _, y in pts) / len(pts)
            out.append({"station": station, "mean": float(mean), "count": len(pts)})
        else:
            slopes = sorted(
                (b[1] - a[1]) / (b[0] - a[0])
                for i, a in enumerate(pts)
                for b in pts[i + 1 :]
                if b[0] != a[0]
            )
            n = len(slopes)
            mid = slopes[n // 2] if n % 2 else (slopes[n // 2 - 1] + slopes[n // 2]) / 2
            out.append({"station": station, "slope_per_day": float(mid), "pairs": n})
    return out


def build_task(task_id: str, spec: dict, rows: list[list[str]], root: Path) -> Path:
    task = root / "tasks" / task_id
    (task / "benchmark" / "datasets").mkdir(parents=True)
    csv_text = "\n".join(",".join(r) for r in [INPUT_HEADER, *rows]) + "\n"
    (task / "benchmark" / "datasets" / "input.csv").write_text(csv_text)
    (task / "task_instruction.txt").write_text(spec["instruction"] + "\n")
    (task / "gold_program.py").write_text(spec["program"])
    (task / "computation.json").write_text(json.dumps(spec["computation"]))
    (task / "provenance.json").write_text(
        json.dumps(
            {
                "evidence_label": "SYNTHETIC",
                "analysis_origin": "QUICKSTART_SYNTHETIC_FIXTURE",
                "construction_route": spec["route"],
                "input": {
                    "generator": "examples/quickstart.py:synthetic_rows(seed=7)",
                    "sha256": hashlib.sha256(csv_text.encode()).hexdigest(),
                    "license": "SYNTHETIC",
                },
            },
            indent=2,
        )
    )
    return task


def _stage(task: Path, work: Path) -> None:
    if work.exists():
        shutil.rmtree(work)
    shutil.copytree(task / "benchmark", work / "benchmark")
    for name in ("gold_program.py", "computation.json"):
        shutil.copyfile(task / name, work / name)
    (work / "pred_results").mkdir()
    for path in [work, *work.rglob("*")]:
        path.chmod(0o777 if path.is_dir() else 0o644)


def run_reference(task: Path, work: Path, image: str | None, timeout: int = 60) -> dict:
    """Execute the reference once in the controlled environment."""
    _stage(task, work)
    start = time.monotonic()
    if image:
        cmd = [
            "docker",
            "run",
            *SANDBOX,
            "-v",
            f"{work.resolve()}:/work:rw",
            "-v",
            f"{(work / 'benchmark').resolve()}:/work/benchmark:ro",
            "-w",
            "/work",
            image,
            "python",
            "gold_program.py",
        ]
        env = None
        cwd = None
    else:
        cmd = [sys.executable, "-I", "gold_program.py"]
        env = {"PATH": "/usr/bin:/bin"}
        cwd = work
    proc = subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True, timeout=timeout)
    output = work / "pred_results" / "result.json"
    return {
        "environment": f"docker:{image}" if image else "subprocess:python -I (not a sandbox)",
        "returncode": proc.returncode,
        "seconds": round(time.monotonic() - start, 3),
        "stderr_tail": proc.stderr[-300:],
        "output": output.read_bytes() if output.exists() else None,
    }


def agrees_with_oracle(actual, expected, rel=1e-9, abs_tol=1e-12) -> bool:
    if isinstance(expected, list):
        return (
            isinstance(actual, list)
            and len(actual) == len(expected)
            and all(map(agrees_with_oracle, actual, expected))
        )
    if isinstance(expected, dict):
        return (
            isinstance(actual, dict)
            and actual.keys() == expected.keys()
            and all(agrees_with_oracle(actual[k], v) for k, v in expected.items())
        )
    if isinstance(expected, float):
        return (
            isinstance(actual, (int, float))
            and not isinstance(actual, bool)
            and abs(actual - expected) <= max(abs_tol, rel * abs(expected))
        )
    return type(actual) is type(expected) and actual == expected


def run_controls(gold: bytes, root: Path) -> dict:
    """Run the production evaluator on every derived control, one process each."""
    evaluation = root / "evaluation"
    (evaluation / "gold_results").mkdir(parents=True)
    (evaluation / "gold_results" / "result.json").write_bytes(gold)
    shutil.copyfile(EVALUATOR_TEMPLATE, evaluation / "eval_script.py")
    verdicts = {}
    for name, files in derive_controls({"result.json": gold}).items():
        if files is None:
            continue
        pred = root / "controls" / name
        pred.mkdir(parents=True)
        for fname, data in files.items():
            (pred / fname).write_bytes(data)
        proc = subprocess.run(
            [sys.executable, "-I", str(evaluation / "eval_script.py"), str(pred)],
            capture_output=True,
            text=True,
            timeout=60,
        )
        try:
            valid = json.loads(proc.stdout.strip().splitlines()[-1])["valid"]
        except (IndexError, KeyError, json.JSONDecodeError):
            valid = None  # evaluator crashed: recorded, never counted as expected
        verdicts[name] = {
            "valid": valid,
            "expected": EXPECTED[name],
            "as_expected": valid is EXPECTED[name],
        }
    return verdicts


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="SYNTHETIC end-to-end quickstart.")
    parser.add_argument("--output", type=Path, default=ROOT / ".local" / "quickstart")
    parser.add_argument("--docker-image", help="A local image with Python 3 (no pull).")
    args = parser.parse_args(argv)

    stamp = time.strftime("%Y%m%dT%H%M%S", time.gmtime()) + f"{time.time_ns() % 10**9:09d}Z"
    root = args.output / stamp
    root.mkdir(parents=True, exist_ok=False)
    rows = synthetic_rows()
    receipt = {"evidence_label": "SYNTHETIC", "external_model_calls": 0, "tasks": {}}
    ok = True
    for task_id, spec in TASKS.items():
        task = build_task(task_id, spec, rows, root)
        runs = [
            run_reference(task, root / "runs" / task_id / f"run{i}", args.docker_image)
            for i in range(2)
        ]
        outputs = [r.pop("output") for r in runs]
        executed = all(r["returncode"] == 0 for r in runs) and outputs[0] is not None
        repeatable = executed and outputs[0] == outputs[1]
        matches_oracle = executed and agrees_with_oracle(
            json.loads(outputs[0]), oracle(task_id, rows)
        )
        controls = run_controls(outputs[0], root / "check" / task_id) if executed else {}
        task_ok = (
            repeatable
            and matches_oracle
            and controls
            and all(c["as_expected"] for c in controls.values())
        )
        ok = ok and bool(task_ok)
        receipt["tasks"][task_id] = {
            "route": spec["route"],
            "runs": runs,
            "repeatable": repeatable,
            "output_sha256": hashlib.sha256(outputs[0]).hexdigest() if executed else None,
            "matches_independent_oracle": matches_oracle,
            "controls": controls,
            "passed": bool(task_ok),
        }
        print(
            f"{task_id}: repeatable={repeatable} oracle={matches_oracle} "
            f"controls={sum(c['as_expected'] for c in controls.values())}/{len(controls)}"
        )
    receipt["passed"] = ok
    (root / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(f"Receipt: {root / 'receipt.json'}")
    print("QUICKSTART " + ("PASS" if ok else "FAIL") + " (SYNTHETIC; no model calls)")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
