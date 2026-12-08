# ruff: noqa: B905
"""Recover daily floor-area normalization from notebook 18879."""

import csv
import math
from collections import defaultdict
from datetime import datetime
from io import StringIO


def recover(inputs):
    meters = csv.DictReader(StringIO(inputs["solar.csv"]))
    buildings = sorted(set(meters.fieldnames) - {"timestamp"})[:3]
    dates = [f"2016-01-{day:02d}" for day in range(1, 8)]
    areas = {
        row["building_id"]: float(row["sqm"])
        for row in csv.DictReader(StringIO(inputs["metadata.csv"]))
        if row["building_id"] in buildings
    }
    if len(buildings) != 3 or set(areas) != set(buildings) or min(areas.values()) <= 0:
        raise ValueError("Expected three buildings with positive floor areas")

    readings = defaultdict(dict)
    for row in meters:
        day = row["timestamp"][:10]
        if day not in dates:
            continue
        timestamp = datetime.fromisoformat(row["timestamp"])
        for building in buildings:
            hourly = readings[building, day]
            if timestamp.hour in hourly or timestamp.minute or timestamp.second:
                raise ValueError("Expected unique readings at whole hours")
            value = float(row[building])
            if not math.isfinite(value) or value < 0:
                raise ValueError("Expected finite nonnegative solar readings")
            hourly[timestamp.hour] = value

    values = []
    for building in buildings:
        daily = []
        for day in dates:
            hourly = readings[building, day]
            if set(hourly) != set(range(24)):
                raise ValueError("A selected meter day is incomplete")
            daily.append(math.fsum(hourly.values()) / areas[building])
        low, high = min(daily), max(daily)
        for day, value in zip(dates, daily):
            scaled = (value - low) / (high - low) if high != low else 0.0
            values.append({"key": [building, day], "values": [value, scaled]})
    return {"status": "EXECUTED", "rows": values}


if __name__ == "__main__":
    import json
    from pathlib import Path

    datasets = Path("benchmark/datasets")
    inputs = {
        name: (datasets / name).read_text(encoding="utf-8")
        for name in ("metadata.csv", "solar.csv")
    }
    result = recover(inputs)
    output = Path("pred_results/solar_daily.json")
    output.parent.mkdir(exist_ok=True)
    output.write_text(
        json.dumps(result["rows"], allow_nan=False) + "\n",
        encoding="utf-8",
    )
