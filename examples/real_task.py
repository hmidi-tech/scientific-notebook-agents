"""One real, rights-cleared task from start to finish: Zenodo catalog notebook 4083.

Source: the analysis notebook of ``coleygroup/polymer-chemprop-data`` (commit
2af92df9, MIT code license; phase labels CC-BY-4.0, model scores reused with
attribution; article DOI 10.1039/d2sc02839e). The task asks for the ten-fold
validation summary of a published model of diblock copolymer phases: per fold,
the macro ROC AUC and macro average precision over five phases, then the mean
and the standard error across folds. Inputs are the authors' archived held-out
labels and scores (4,780 rows), unchanged except for column projection and an
added fold number (``experiments/zenodo_d3_batch/candidates.json``).

The script plays both roles and keeps them apart:

1. Integrity: every task file must match the SHA-256 in the candidate manifest.
2. Solver view: the files a solver may see (instruction and dataset) are
   copied to ``solver_view/``. The reference program never goes there.
3. Curator reference, run twice (``--docker-image`` for the sandbox; otherwise
   ``python -I``, which is not a security boundary but is acceptable here because
   the reference is reviewed project code). Both runs must give identical
   bytes, equal to the output hash recorded in the historical receipt.
4. Independent oracle with exact rational arithmetic
   (``experiments/zenodo_d3_batch/oracles.py``), within the task tolerances.
5. Ground truth from the authors: the pinned notebook (SHA-256 6684c985...)
   prints ``PRC = 0.47 +/- 0.01  ROC = 0.79 +/- 0.00`` (mean +/- SEM) for this
   model. The reference must round to the same four values.
6. Evaluator: the project's shared evaluator judges the frozen output and the
   derived wrong-answer controls, plus a task-specific control that rounds all
   values to the notebook's two-decimal display (must be rejected).
7. Optional ``--prediction DIR``: score your own solution's ``pred_results``.

Usage::

    python examples/real_task.py
    python examples/real_task.py --docker-image sna-sci:v3
    python examples/real_task.py --prediction path/to/pred_results

No network and no model calls. Output: ``.local/real_task/<stamp>/receipt.json``.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from paper_sandbox_audit import EXPECTED, SANDBOX, derive_controls  # noqa: E402

from experiments.zenodo_d3_batch.oracles import polymer_reference  # noqa: E402

TASK_ID = "task_zenodo_4083"
BATCH = ROOT / "experiments" / "zenodo_d3_batch"
TASK = BATCH / "matched_tasks" / TASK_ID
OUTPUT_NAME = "diblock_metrics.json"
EVALUATOR = ROOT / "scripts" / "tolerant_evaluator.py"
SOLVER_FILES = ("task_instruction.txt", "benchmark/datasets/diblock_fold_scores.csv")
# Output hash of both Docker runs in evidence/4083-reference.json (26 Nov 2026).
RECORDED_OUTPUT_SHA256 = "a0bee2f946b442b3f605c5ca58ce210f91d168822209f600f23b6caab8b87a43"
# Printed by the pinned notebook for cv10-stratified/master (mean, SEM).
NOTEBOOK_DISPLAY = {"roc_mean": 0.79, "roc_sem": 0.00, "prc_mean": 0.47, "prc_sem": 0.01}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def agrees_with_oracle(rows: list[dict], oracle: list[dict], rel: float, abs_tol: float) -> bool:
    """Same keys in the same order, and every value within the task tolerances."""
    return len(rows) == len(oracle) and all(
        row["key"] == ref["key"]
        and len(row["values"]) == len(ref["values"])
        and all(
            abs(a - b) <= max(abs_tol, rel * abs(b))
            for a, b in zip(row["values"], ref["values"], strict=True)
        )
        for row, ref in zip(rows, oracle, strict=False)
    )


def check_integrity(manifest: dict) -> dict:
    files = manifest["files"]
    return {name: sha256(TASK / name) == meta["sha256"] for name, meta in files.items()}


def build_solver_view(dest: Path) -> list[str]:
    for rel in SOLVER_FILES:
        (dest / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(TASK / rel, dest / rel)
    (dest / "pred_results").mkdir()
    return sorted(str(p.relative_to(dest)) for p in dest.rglob("*") if p.is_file())


def run_reference(work: Path, image: str | None) -> dict:
    shutil.copytree(TASK, work)
    (work / "pred_results").mkdir()
    for path in [work, *work.rglob("*")]:
        path.chmod(0o777 if path.is_dir() else 0o644)
    if image:
        cmd = ["docker", "run", *SANDBOX, "-v", f"{work.resolve()}:/work:rw", "-w", "/work"]
        cmd += [image, "python", "gold_program.py"]
        env, cwd = None, None
    else:
        cmd, env, cwd = [sys.executable, "-I", "gold_program.py"], {"PATH": "/usr/bin:/bin"}, work
    start = time.monotonic()
    proc = subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True, timeout=120)
    out = work / "pred_results" / OUTPUT_NAME
    return {
        "environment": f"docker:{image}" if image else "subprocess:python -I (not a sandbox)",
        "returncode": proc.returncode,
        "seconds": round(time.monotonic() - start, 3),
        "output": out.read_bytes() if out.exists() else None,
    }


def notebook_agreement(rows: list[dict]) -> dict:
    values = {row["key"][0]: row["values"] for row in rows}
    ours = {
        "roc_mean": values["mean"][0],
        "prc_mean": values["mean"][1],
        "roc_sem": values["sem"][0],
        "prc_sem": values["sem"][1],
    }
    return {
        name: {"ours": ours[name], "notebook": shown, "agrees": round(ours[name], 2) == shown}
        for name, shown in NOTEBOOK_DISPLAY.items()
    }


def evaluate(gold: bytes, prediction_dirs: dict[str, Path], root: Path) -> dict:
    """Run the shared evaluator once per prediction directory, in its own process."""
    evaluation = root / "evaluation"
    (evaluation / "gold_results").mkdir(parents=True)
    (evaluation / "gold_results" / OUTPUT_NAME).write_bytes(gold)
    shutil.copyfile(EVALUATOR, evaluation / "eval_script.py")
    verdicts = {}
    for name, pred in prediction_dirs.items():
        proc = subprocess.run(
            [sys.executable, "-I", str(evaluation / "eval_script.py"), str(pred)],
            capture_output=True,
            text=True,
            timeout=60,
        )
        try:
            verdicts[name] = json.loads(proc.stdout.strip().splitlines()[-1])["valid"]
        except (IndexError, KeyError, json.JSONDecodeError):
            verdicts[name] = None  # evaluator crashed: never counted as expected
    return verdicts


def control_dirs(gold: bytes, root: Path) -> tuple[dict[str, Path], dict[str, bool]]:
    controls = derive_controls({OUTPUT_NAME: gold})
    rounded = [
        {"key": row["key"], "values": [round(v, 2) for v in row["values"]]}
        for row in json.loads(gold)
    ]
    controls["display_precision"] = {OUTPUT_NAME: json.dumps(rounded).encode()}
    expected = {**EXPECTED, "display_precision": False}
    dirs = {}
    for name, files in controls.items():
        if files is None:
            continue
        pred = root / "controls" / name
        pred.mkdir(parents=True)
        for fname, data in files.items():
            (pred / fname).write_bytes(data)
        dirs[name] = pred
    return dirs, expected


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Real task 4083, end to end (no network).")
    parser.add_argument("--output", type=Path, default=ROOT / ".local" / "real_task")
    parser.add_argument("--docker-image", help="A local image with Python 3 (never pulled).")
    parser.add_argument("--prediction", type=Path, help="A solver's pred_results directory.")
    args = parser.parse_args(argv)

    stamp = time.strftime("%Y%m%dT%H%M%S", time.gmtime()) + f"{time.time_ns() % 10**9:09d}Z"
    root = args.output / stamp
    root.mkdir(parents=True)
    manifest = json.loads((BATCH / "candidates.json").read_text())[TASK_ID]

    integrity = check_integrity(manifest)
    solver_view = build_solver_view(root / "solver_view")
    runs = [run_reference(root / "curator" / f"run{i}", args.docker_image) for i in (1, 2)]
    outputs = [r.pop("output") for r in runs]
    executed = all(r["returncode"] == 0 for r in runs) and outputs[0] is not None
    gold = outputs[0] if executed else b"[]"
    repeatable = executed and outputs[0] == outputs[1]
    matches_record = executed and hashlib.sha256(gold).hexdigest() == RECORDED_OUTPUT_SHA256
    rows = json.loads(gold)
    oracle = polymer_reference(TASK / "benchmark" / "datasets" / "diblock_fold_scores.csv")
    matches_oracle = executed and agrees_with_oracle(
        rows, oracle, rel=manifest["rtol"], abs_tol=manifest["atol"]
    )
    notebook = notebook_agreement(rows) if executed else {}
    dirs, expected = control_dirs(gold, root) if executed else ({}, {})
    verdicts = evaluate(gold, dirs, root / "check") if executed else {}
    controls = {
        n: {"valid": v, "expected": expected[n], "as_expected": v is expected[n]}
        for n, v in verdicts.items()
    }
    prediction = None
    if args.prediction and executed:
        prediction = evaluate(gold, {"prediction": args.prediction}, root / "prediction")
        prediction = prediction["prediction"]

    checks = {
        "inputs_match_manifest": all(integrity.values()),
        "solver_view_has_no_reference": not any("gold" in f for f in solver_view),
        "two_runs_identical": repeatable,
        "output_equals_recorded_hash": matches_record,
        "matches_independent_oracle": matches_oracle,
        "rounds_to_notebook_output": bool(notebook) and all(v["agrees"] for v in notebook.values()),
        "all_controls_as_expected": bool(controls)
        and all(c["as_expected"] for c in controls.values()),
    }
    passed = all(checks.values())
    receipt = {
        "task_id": TASK_ID,
        "evidence_label": "REAL_INPUTS_ORIGINAL_OUTPUT_AT_DISPLAY_PRECISION",
        "source": manifest["source"]["source_url"],
        "code_license": manifest["source"]["license_spdx"],
        "data_license": manifest["source"]["data_license"],
        "external_model_calls": 0,
        "solver_view": solver_view,
        "runs": runs,
        "output_sha256": hashlib.sha256(gold).hexdigest() if executed else None,
        "notebook_comparison": notebook,
        "controls": controls,
        "prediction_verdict": prediction,
        "checks": checks,
        "passed": passed,
    }
    (root / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
    for name, ok in checks.items():
        print(f"  {'PASS' if ok else 'FAIL'}  {name}")
    for name, cmp in notebook.items():
        print(f"  {name}: ours {cmp['ours']:.6f}  notebook {cmp['notebook']:.2f}")
    if prediction is not None:
        print(f"  Your prediction: {'ACCEPTED' if prediction else 'REJECTED'}")
    print(f"Receipt: {root / 'receipt.json'}")
    print(f"REAL TASK {TASK_ID} " + ("PASS" if passed else "FAIL") + " (no model calls)")
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
