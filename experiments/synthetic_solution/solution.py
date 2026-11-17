"""SYNTHETIC solution for command planning only, not a D3 task_1 solution."""

import csv
import json
from pathlib import Path
from statistics import fmean


def main():
    with Path("datasets/numbers.csv").open(newline="", encoding="utf-8") as handle:
        values = [float(row["value"]) for row in csv.DictReader(handle)]
    destination = Path("pred_results")
    destination.mkdir(exist_ok=True)
    (destination / "summary.json").write_text(
        json.dumps({"mean": fmean(values), "n": len(values)}), encoding="utf-8"
    )


if __name__ == "__main__":
    main()
