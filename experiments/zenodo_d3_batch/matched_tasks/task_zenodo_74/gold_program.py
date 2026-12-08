"""Reconstruct the three costs plotted in notebook 74."""

import csv
import json
from decimal import Decimal
from pathlib import Path


def main():
    path = Path("benchmark/datasets/spatial_cost_inputs.csv")
    with path.open(encoding="utf-8", newline="") as stream:
        inputs = {row["method"]: row for row in csv.DictReader(stream)}

    result = []
    for method in ("Visium", "DBiT-seq", "xDBiT"):
        row = inputs[method]
        sections, spots = int(row["sections_per_slide"]), int(row["spots_per_section"])
        slide = Decimal(row["cost_per_slide_eur"])
        result.append(
            {
                "key": [method],
                "values": [
                    float(value) for value in (slide, slide / sections, slide / (sections * spots))
                ],
            }
        )
    path = Path("pred_results/spatial_costs.json")
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(result, allow_nan=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
