#!/usr/bin/env python3
"""Stage G (deterministic path): safe reusable evaluators from output schemas.

Stage G guidance: "For deterministic numerical outputs, generate safe
reusable evaluators from output schemas and verified numerical references."

Every factory candidate has the same deterministic output contract: a JSON
array of rows ``{"key": [...], "values": [finite numbers]}`` ordered
lexicographically by key, compared to the independent oracle under the
recorded absolute/relative tolerance. This module emits a strict,
parametric ``eval_script.py`` for a task from its manifest and gold result,
then validates it with the existing eight-control harness in the hardened
Docker sandbox.

This is explicitly a FACTORY_DETERMINISTIC evaluator, NOT an upstream
D3-Gym model-generated evaluator. The distinction is recorded in every
receipt so the two are never conflated. The generated evaluator embeds the
expected group keys and per-row value counts taken from the verified gold
output, so it rejects wrong values, missing files, malformed JSON, duplicate
keys and wrong key order, while accepting values within tolerance.
"""

import argparse
import json
import sys
from pathlib import Path
from tempfile import mkdtemp

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts import validate_zenodo_d3_batch_evaluator as controls  # noqa: E402
from scripts import zenodo_d3_batch as batch  # noqa: E402
from scripts import zenodo_task_factory as factory  # noqa: E402

TEMPLATE = """\
import json
from decimal import Decimal
from pathlib import Path

PREDICTED = Path("./pred_results/{output}")
GOLD = Path("./benchmark/eval_programs/gold_results/{output}")
EXPECTED_KEYS = {expected_keys!r}
VALUE_COUNTS = {value_counts!r}
ATOL = Decimal("{atol}")
RTOL = Decimal("{rtol}")


def _unique_object(pairs):
    obj = {{}}
    for key, value in pairs:
        if key in obj:
            raise ValueError("Duplicate JSON key: " + repr(key))
        obj[key] = value
    return obj


def _reject_constant(value):
    raise ValueError("Invalid JSON numeric constant: " + str(value))


def _load_rows(path):
    with path.open(encoding="utf-8") as handle:
        rows = json.load(
            handle,
            object_pairs_hook=_unique_object,
            parse_constant=_reject_constant,
            parse_int=Decimal,
            parse_float=Decimal,
        )
    if not isinstance(rows, list) or len(rows) != len(EXPECTED_KEYS):
        raise ValueError("Expected a JSON array of exactly %d rows" % len(EXPECTED_KEYS))
    for index, (row, key, count) in enumerate(zip(rows, EXPECTED_KEYS, VALUE_COUNTS)):
        if not isinstance(row, dict) or set(row) != {{"key", "values"}}:
            raise ValueError("Row %d must contain only 'key' and 'values'" % index)
        if row["key"] != list(key):
            raise ValueError("Row %d key mismatch: expected %r" % (index, list(key)))
        values = row["values"]
        if not isinstance(values, list) or len(values) != count:
            raise ValueError("Row %d expected %d values" % (index, count))
        for value in values:
            if not isinstance(value, Decimal) or not value.is_finite():
                raise ValueError("Row %d expected finite JSON numbers" % index)
    return rows


def eval():
    try:
        for path in (PREDICTED, GOLD):
            if not path.is_file():
                return False, "Missing file: " + str(path)
        predicted = _load_rows(PREDICTED)
        gold = _load_rows(GOLD)
        failures = []
        for index, (pred_row, gold_row) in enumerate(zip(predicted, gold)):
            for actual, expected in zip(pred_row["values"], gold_row["values"]):
                tolerance = ATOL + RTOL * abs(expected)
                if abs(actual - expected) > tolerance:
                    failures.append(
                        "row %d: got %s expected %s (tol %s)"
                        % (index, actual, expected, tolerance)
                    )
        if failures:
            return False, "; ".join(failures)
        return True, "All values match within the absolute and relative tolerances."
    except Exception as exc:
        return False, "Error: " + str(exc)


if __name__ == "__main__":
    ok, msg = eval()
    print(ok, msg)
"""


def load_candidate(package, task_id):
    try:
        return factory.verified_export(package, task_id)
    except (KeyError, ValueError):
        config, source = batch.checked_candidate(task_id)
        oracle = batch.expected_rows(task_id, source)
        return config, oracle, source


def generate(config, gold_rows):
    expected_keys = [tuple(row["key"]) for row in gold_rows]
    value_counts = [len(row["values"]) for row in gold_rows]
    return TEMPLATE.format(
        output=config["output"],
        expected_keys=expected_keys,
        value_counts=value_counts,
        atol=config["atol"],
        rtol=config["rtol"],
    )


def build_reference(task_id, config, source, oracle, out, *, executor=None):
    """Produce the step2_executed gold layout the controls harness expects."""
    run = out / "reference"
    run.mkdir(parents=True)
    receipt = batch.execute_reference(
        task_id,
        config,
        source,
        run,
        None,
        oracle_rows=oracle,
        manifest_hash=factory.recipe_key(config),
        execution_seconds=20,
        **({"executor": executor} if executor is not None else {}),
    )
    if receipt["status"] != "REFERENCE_VALIDATED":
        raise ValueError(f"Reference did not validate: {receipt.get('reason')}")
    return run


def validate_task(package, root, task_id, *, executor=None):
    config, oracle, source = load_candidate(package, task_id)
    out = Path(mkdtemp(dir=factory.private_root(root), prefix=f"{task_id}-"))
    options = {"executor": executor} if executor is not None else {}
    reference = build_reference(task_id, config, source, oracle, out, **options)
    gold_rows = oracle  # reference already proved gold == oracle
    script_text = generate(config, gold_rows)
    evaluator_path = out / "eval_script.py"
    evaluator_path.write_text(script_text, encoding="utf-8")
    compile(script_text, "eval_script.py", "exec")
    actual = out / "controls"
    actual.mkdir()
    receipt = controls.validate(
        config, source, evaluator_path, reference, actual, oracle_rows=oracle, **options
    )
    result = {
        "task_id": task_id,
        "evaluator_kind": "FACTORY_DETERMINISTIC",
        "evaluator_sha256": receipt["evaluator_sha256"],
        "controls": len(receipt["controls"]),
        "passed": bool(receipt["passed"]),
        "evaluator_path": str(evaluator_path.relative_to(ROOT)),
        "controls_receipt": str((actual / "evaluator-controls.json").relative_to(ROOT)),
    }
    factory.atomic_json(out / "evaluator-summary.json", result)
    return result


def run_cli(args):
    package = args.package.resolve()
    root = factory.private_root(args.output)
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    candidates = json.loads((package / "candidates.json").read_text())
    selected = [t for t in sorted(candidates) if not args.task or args.task == t]
    results = []
    for task_id in selected:
        try:
            result = validate_task(package, root, task_id)
        except (OSError, ValueError, KeyError) as exc:
            result = {"task_id": task_id, "passed": False, "reason": f"{type(exc).__name__}: {exc}"}
        results.append(result)
        print(json.dumps({k: result[k] for k in ("task_id", "passed") if k in result}))
    summary = {
        "tasks": len(results),
        "passed": sum(1 for r in results if r.get("passed")),
        "evaluator_kind": "FACTORY_DETERMINISTIC",
        "results": results,
    }
    factory.atomic_json(root / "evaluator-summary.json", summary)
    print(json.dumps({k: summary[k] for k in ("tasks", "passed", "evaluator_kind")}, indent=2))
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--package", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--task")
    args = parser.parse_args()
    return run_cli(args)


if __name__ == "__main__":
    raise SystemExit(main())
