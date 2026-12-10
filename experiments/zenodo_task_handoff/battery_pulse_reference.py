"""Evaluate the archived voltage-drop measurements at selected pulse indices."""

import csv
import gzip
import json
from pathlib import Path


def phase_measurements(rows, on_step, minimum):
    on, off = [], []
    start = end = None
    length = 0
    for row in rows:
        if row["previous_current_a"] and length >= minimum and (
            float(row["current_a"]) != float(row["previous_current_a"])
        ):
            groups = on if int(row["step"]) == on_step else off
            groups.append((start, end))
            length = 0
        end = float(row["voltage_v"])
        if length == 0:
            start = end
        length += 1
    return on, off


def main():
    root = Path(__file__).resolve().parent
    spec = json.loads((root / "computation.json").read_text())
    with gzip.open(root / "benchmark/datasets/input.csv.gz", "rt", encoding="utf-8", newline="") as stream:
        on, off = phase_measurements(csv.DictReader(stream), spec["on_step"], spec["minimum"])
    results = []
    for percent in spec["percentages"]:
        index = round(len(on) * percent / 100)
        end = on[index][1]
        start_off, end_off = off[index]
        results.append({"percent": percent, "cycle_index": index,
                        "ir_drop_v": end - start_off, "pseudo_ir_drop_v": end - end_off})
    output = Path("pred_results/result.json")
    output.parent.mkdir(exist_ok=True)
    output.write_text(json.dumps(results, allow_nan=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
