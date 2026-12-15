"""Compare every file in gold_results/ with the same name in pred_results/ (private)."""

import json
import math
import sys
from pathlib import Path


def agrees(actual, expected):
    if isinstance(expected, bool) or expected is None or isinstance(expected, str):
        return type(actual) is type(expected) and actual == expected
    if isinstance(expected, (int, float)):
        if type(actual) not in (int, float):
            return False
        if type(expected) is int and type(actual) is int:
            return actual == expected
        return math.isfinite(actual) and math.isclose(actual, expected, abs_tol=1e-9, rel_tol=1e-8)
    if isinstance(expected, list):
        return (
            type(actual) is list
            and len(actual) == len(expected)
            and all(map(agrees, actual, expected))
        )
    return (
        type(actual) is dict
        and actual.keys() == expected.keys()
        and all(agrees(actual[key], value) for key, value in expected.items())
    )


def distinct_keys(items):
    result = dict(items)
    if len(result) != len(items):
        raise ValueError("Duplicate key")
    return result


def load(path):
    if path.stat().st_size > 5_000_000:
        raise ValueError("Output exceeds size limit")
    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=distinct_keys)


def main():
    root = Path(__file__).resolve().parent
    predicted = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("pred_results")
    golds = sorted((root / "gold_results").glob("*.json"))
    try:
        passed = bool(golds) and all(
            agrees(load(predicted / gold.name), load(gold)) for gold in golds
        )
    except (OSError, ValueError, OverflowError, RecursionError):
        passed = False
    print(json.dumps({"valid": passed}))


if __name__ == "__main__":
    main()
