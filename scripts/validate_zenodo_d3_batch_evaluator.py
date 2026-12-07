#!/usr/bin/env python3
"""Check a reviewed D3-Gym evaluator against isolated positive and negative controls."""

import argparse
import copy
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts import zenodo_d3_batch as batch  # noqa: E402

RUNNER = """
import json
import runpy
import sys

with open("/dev/null", "w") as sink:
    stdout = sys.stdout
    try:
        sys.stdout = sink
        result = runpy.run_path("eval_script.py")["eval"]()
    finally:
        sys.stdout = stdout
if (
    not isinstance(result, tuple)
    or len(result) != 2
    or type(result[0]) is not bool
    or not isinstance(result[1], str)
):
    raise ValueError("Expected eval() to return (bool, str)")
print(json.dumps(result[0]))
"""


def controls(config, gold, oracle):
    task_id = config["task_id"]
    if not batch.verify_rows(task_id, gold, oracle, config=config)["passed"]:
        raise ValueError("Reference output differs from the independent oracle")

    def payload(rows):
        return json.dumps(rows, allow_nan=False).encode("utf-8")

    def perturb(delta):
        rows = copy.deepcopy(gold)
        rows[0]["values"][0] += delta
        return payload(rows)

    limit = config["atol"] + config["rtol"] * abs(gold[0]["values"][0])
    bad_keys = copy.deepcopy(gold)
    if len(bad_keys) > 1:
        bad_keys[0], bad_keys[1] = bad_keys[1], bad_keys[0]
        key_control = "SYNTHETIC_wrong_order"
    else:
        bad_keys[0]["key"] = ["SYNTHETIC_UNKNOWN"]
        key_control = "SYNTHETIC_wrong_key"
    return (
        ("positive_independent", payload(oracle), True),
        ("SYNTHETIC_within_tolerance", perturb(0.5 * limit), True),
        ("SYNTHETIC_outside_tolerance", perturb(2.0 * limit), False),
        ("SYNTHETIC_altered_value", perturb(max(0.01, 10 * limit)), False),
        ("SYNTHETIC_missing", None, False),
        ("SYNTHETIC_malformed", b'{"keys":', False),
        (
            "SYNTHETIC_duplicate_keys",
            payload(gold).replace(b'"key":', b'"key": [], "key":', 1),
            False,
        ),
        (key_control, payload(bad_keys), False),
    )


def run_control(fixture, script, prediction, gold, filename, *, executor=None):
    pred_dir = fixture / "pred_results"
    pred_dir.mkdir(parents=True)
    gold_dir = fixture / "benchmark/eval_programs/gold_results"
    gold_dir.mkdir(parents=True)
    (gold_dir / filename).write_bytes(gold)
    if prediction is not None:
        (pred_dir / filename).write_bytes(prediction)
    (fixture / "eval_script.py").write_bytes(script)
    if executor is None:
        argv = batch.docker_command(fixture, filename)
        tmpfs = argv.index("--tmpfs")
        del argv[tmpfs : tmpfs + 2]
        argv[-2:] = [RUNNER]
        completed = subprocess.run(argv, capture_output=True, timeout=30, check=False)
    else:
        completed = executor.run(fixture, RUNNER, [], timeout=30, writable=False)
    record = {"exit_code": completed.returncode, "observed": None}
    if completed.returncode:
        record["reason"] = "Evaluator exited nonzero"
    else:
        result = batch.parse_json(completed.stdout)
        if type(result) is not bool:
            raise ValueError("Evaluator did not produce a boolean verdict")
        record["observed"] = result
    return record


def validate(config, source, evaluator, reference, out, *, oracle_rows=None, executor=None):
    task = config["task_id"]
    check = batch.parse_json((reference / "reference-receipt.json").read_bytes())
    if check["status"] != "REFERENCE_VALIDATED" or check["task_id"] != task:
        raise ValueError("Expected a validated reference run for the same task")
    gold = (
        reference
        / "step2_executed"
        / task
        / "benchmark/eval_programs/gold_results"
        / config["output"]
    ).read_bytes()
    if not check["runs"] or any(batch.sha(gold) != run["output_sha256"] for run in check["runs"]):
        raise ValueError("Reference output differs from the recorded execution")
    with evaluator.open("rb") as stream:
        script = stream.read(65_537)
    if len(script) > 65_536:
        raise ValueError("Evaluator source exceeds 64 KiB")
    compile(script, "eval_script.py", "exec")
    records = []
    oracle = batch.expected_rows(task, source) if oracle_rows is None else oracle_rows
    for name, pred, expected in controls(config, batch.parse_json(gold), oracle):
        try:
            result = run_control(
                out / name, script, pred, gold, config["output"],
                **({"executor": executor} if executor is not None else {}),
            )
        except (OSError, ValueError, subprocess.TimeoutExpired) as error:
            result = {"observed": None, "reason": type(error).__name__}
        records.append({"name": name, "expected": expected, **result})
    receipt = {
        "task_id": task,
        "evaluator_sha256": batch.sha(script),
        "reference_sha256": batch.sha(gold),
        "image": executor.image if executor else batch.IMAGE,
        **({"execution_backend": executor.backend} if executor else {}),
        "controls": records,
        "passed": all(record["observed"] is record["expected"] for record in records),
    }
    batch.write_json(out / "evaluator-controls.json", receipt)
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--task", required=True)
    parser.add_argument("--package", type=Path, help="Validated factory export for this task")
    parser.add_argument("--evaluator", type=Path, required=True)
    parser.add_argument("--reference", type=Path, required=True)
    parser.add_argument("--run", type=Path, required=True)
    args = parser.parse_args()
    oracle = None
    if args.package:
        from scripts.zenodo_task_factory import verified_export

        config, oracle, source = verified_export(args.package, args.task)
    else:
        config, source = batch.checked_candidate(args.task)
    out = batch.new_run(args.run)
    result = validate(config, source, args.evaluator, args.reference, out, oracle_rows=oracle)
    print("PASS" if result["passed"] else "FAIL", out / "evaluator-controls.json")
    return int(not result["passed"])


if __name__ == "__main__":
    raise SystemExit(main())
