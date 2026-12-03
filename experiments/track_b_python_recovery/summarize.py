"""Combine numerical validations and whole-notebook execution receipts."""

import argparse
import json
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent


def load(name):
    return json.loads((HERE / name).read_text(encoding="utf-8"))


def summarize():
    cohort = load("cohort.json")
    results = load("results.json")
    notes = load("whole-results.json")
    expected = {row["id"] for row in cohort["review_batch"]}
    numeric = {row["id"]: row for row in results["cases"]}
    whole = {row["id"]: row for row in notes["cases"]}
    if expected != set(numeric) or not set(whole) <= expected:
        raise ValueError("A recovery receipt does not match the review batch")
    if len(numeric) != len(results["cases"]) or len(whole) != len(notes["cases"]):
        raise ValueError("A notebook ID was recorded more than once")
    confirmed = {i for i, row in numeric.items() if row["status"] == "VALIDATED_CALCULATION"}
    completed = {i for i, row in whole.items() if row["status"] == "PASSED_HEADLESS_TWICE"}
    real = {i for i in confirmed if numeric[i]["evidence_type"] == "TESTED_REAL"}
    ready = {
        i for i in real if numeric[i]["data_terms"].startswith("CC BY 4.0")
    }
    return {
        "cohort_size": sum(r["notebooks"] for r in cohort["cohorts"]),
        "reviewed_notebook_ids": len(expected),
        "reviewed_by_cohort": dict(Counter(row["cohort"] for row in cohort["review_batch"])),
        "passed_whole_notebook_twice": len(completed),
        "whole_notebook_attempts": len(whole),
        "validated_numerical_notebooks": len(confirmed),
        "distinct_validated_calculations": len({numeric[i]["calculation_family"] for i in confirmed}),
        "numerical_notebooks_with_real_inputs": len(real),
        "numerical_notebooks_with_synthetic_inputs": len(confirmed - real),
        "real_input_tasks_with_reviewed_terms": sorted(ready),
        "passed_both": len(completed & confirmed),
        "notebooks_with_a_measured_recovery": len(confirmed | completed),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    report = json.dumps(summarize(), indent=2, allow_nan=False) + "\n"
    if args.output:
        if HERE.parents[1] not in args.output.resolve().parents:
            parser.error("Choose an output below the project root")
        with args.output.open("x", encoding="utf-8") as stream:
            stream.write(report)
    print(report, end="")


if __name__ == "__main__":
    main()
