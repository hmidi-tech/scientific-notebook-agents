"""Recompute the archived signed capacities from timestamped current."""

import csv
import gzip
import json
import math
from pathlib import Path


def integrate(series):
    return math.fsum(
        (b_time - a_time) * (a_current + b_current) * 0.5
        for (a_time, a_current), (b_time, b_current) in zip(series, series[1:], strict=False)
    ) / 3.6


def main():
    root = Path(__file__).resolve().parent
    spec = json.loads((root / "computation.json").read_text())
    charge, discharge = [], []
    with gzip.open(root / "benchmark/datasets/input.csv.gz", "rt", encoding="utf-8", newline="") as source:
        for row in csv.DictReader(source):
            step = int(row["step"])
            series = charge if step in spec["charge_steps"] else discharge
            series.append((float(row["time_s"]), float(row["current_a"])))
    results = [{"charge_mah": integrate(charge), "signed_discharge_mah": integrate(discharge)}]
    output = Path("pred_results/result.json")
    output.parent.mkdir(exist_ok=True)
    output.write_text(json.dumps(results, allow_nan=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
