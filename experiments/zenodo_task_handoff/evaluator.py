"""Match a prediction against a trusted expected result without exposing answers."""

import json
import math
import sys
from pathlib import Path


def distinct_keys(items):
    result = {}
    for name, value in items:
        if name in result:
            raise ValueError("Duplicate key")
        result[name] = value
    return result


def invalid_constant(value):
    raise ValueError(f"Invalid JSON constant {value}")


def read_rows(path):
    if path.stat().st_size > 1_000_000:
        raise ValueError("Output exceeds size limit")
    return json.loads(
        path.read_text(encoding="utf-8"),
        object_pairs_hook=distinct_keys,
        parse_constant=invalid_constant,
    )


def agrees(actual, expected):
    if not isinstance(actual, list) or len(actual) != len(expected):
        return False
    for answer, reference in zip(actual, expected, strict=True):
        if not isinstance(answer, dict) or answer.keys() != reference.keys():
            return False
        for key, value in reference.items():
            observed = answer[key]
            if type(value) is float:
                if (
                    type(observed) not in (int, float)
                    or not math.isfinite(observed)
                    or not math.isclose(observed, value, abs_tol=1e-9, rel_tol=1e-8)
                ):
                    return False
            elif type(observed) is not type(value) or observed != value:
                return False
    return True


def main():
    predicted = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("pred_results/result.json")
    expected = Path(__file__).resolve().parent / "gold_results/result.json"
    gold = read_rows(expected)
    try:
        passed = agrees(read_rows(predicted), gold)
    except (OSError, ValueError, OverflowError, RecursionError):
        passed = False
    print(json.dumps({"valid": passed, "reason": "Output matches" if passed else "Output mismatch"}))


if __name__ == "__main__":
    main()
