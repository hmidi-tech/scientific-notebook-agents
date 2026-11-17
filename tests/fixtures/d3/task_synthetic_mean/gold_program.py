"""SYNTHETIC matched-task program. Never exported to a solving session.

This authored fixture makes the upstream command planner testable. It is not
executed by the default reproducer or claimed as an upstream-generated program.
"""

import csv
import json
from pathlib import Path
from statistics import fmean


def main():
    with Path("datasets/numbers.csv").open(newline="", encoding="utf-8") as handle:
        values = [float(row["value"]) for row in csv.DictReader(handle)]
    output = Path("pred_results")
    output.mkdir(exist_ok=True)
    (output / "summary.json").write_text(
        json.dumps({"mean": fmean(values), "n": len(values)}), encoding="utf-8"
    )


if __name__ == "__main__":
    main()
