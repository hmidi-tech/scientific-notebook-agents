"""Replay numerical repairs and check them against independent references."""

import argparse
import copy
import csv
import hashlib
import json
import math
import re
from fractions import Fraction
from io import StringIO
from pathlib import Path

from replay import HERE, PROTOCOL, isolated_run, local_image_id


def solar_reference(inputs):
    meta = csv.reader(StringIO(inputs["metadata.csv"]))
    meta_header = next(meta)
    building_col, area_col = (meta_header.index(name) for name in ("building_id", "sqm"))
    areas = {row[building_col]: row[area_col] for row in meta}
    meters = csv.reader(StringIO(inputs["solar.csv"]))
    header = next(meters)
    rows = list(meters)[:168]
    expected_times = [
        f"2016-01-{day:02d} {hour:02d}:00:00"
        for day in range(1, 8) for hour in range(24)
    ]
    if [row[0] for row in rows] != expected_times:
        raise ValueError("Reference requires the first 168 consecutive timestamp rows")

    expected = []
    for building in sorted(header[1:])[:3]:
        column = header.index(building)
        area = Fraction(areas[building])
        totals = [
            sum(Fraction(row[column]) for row in rows[start:start + 24]) / area
            for start in range(0, 168, 24)
        ]
        span = max(totals) - min(totals)
        for day, daily in enumerate(totals, 1):
            scaled = (daily - min(totals)) / span if span else 0
            expected.append({
                "key": [building, f"2016-01-{day:02d}"],
                "values": [float(daily), float(scaled)],
            })
    return expected


def reflectometry_reference(inputs):
    scan = re.search(r"(?ms)^#S 1046 .*?^#L ([^\n]+)\n(.*?)(?=^#S )", inputs["example.spec"])
    if scan is None:
        raise ValueError("Scan 1046 is missing")
    header = scan[1].split()
    point, angle, counts, attenuator = (
        header.index(name) for name in ("Pt_No", "tt", "p100k_roi2", "atten_position")
    )
    rows = re.findall(r"(?m)^\d+\s+[^\n]+", scan[2])
    expected = []
    for line in rows[3:]:
        fields = line.split()
        x = float(fields[angle]) * math.pi / 360
        # The odd Taylor series is sufficient over this scan's small angle range.
        sine = x - x**3 / 6 + x**5 / 120 - x**7 / 5040
        expected.append({
            "key": [int(fields[point])],
            "values": [4 * math.pi * sine / 0.6889, float(fields[counts]), float(fields[attenuator])],
        })
    return expected


CASES = {
    "18879": ("solar.py", solar_reference),
    "6959": ("reflectometry.py", reflectometry_reference),
}
ATOL = 1e-12
RTOL = 1e-10


def compare(rows, expected):
    if not expected or len(rows) != len(expected):
        return {"passed": False, "reason": "Wrong row count"}
    errors = []
    for row, target in zip(rows, expected):
        if row["key"] != target["key"] or len(row["values"]) != len(target["values"]):
            return {"passed": False, "reason": "Wrong row key or value count"}
        for actual, value in zip(row["values"], target["values"]):
            if type(actual) not in (float, int) or not math.isfinite(actual):
                return {"passed": False, "reason": "Nonfinite or nonnumeric result"}
            errors.append((abs(actual - value), ATOL + RTOL * abs(value)))
    return {
        "passed": bool(errors) and all(error <= limit for error, limit in errors),
        "rows": len(rows),
        "compared_values": len(errors),
        "max_absolute_error": max(error for error, _ in errors),
    }


def check_repair(notebook_id, raw, assets, image, source_file, reference):
    inputs = {}
    for filename, metadata in assets["files"].items():
        data = (raw / notebook_id / filename).read_bytes()
        if len(data) != metadata["bytes"] or hashlib.sha256(data).hexdigest() != metadata["sha256"]:
            raise ValueError(f"Unexpected {filename} bytes for notebook {notebook_id}")
        inputs[filename] = data.decode("utf-8")
    source = (HERE / source_file).read_text()
    expected = reference(inputs)
    payload = {"mode": "repair", "inputs": inputs, "source": source}
    runs = []
    for _ in range(PROTOCOL["budgets"]["required_successful_replays"]):
        run = isolated_run(image, payload)
        if run["status"] == "EXECUTED":
            rows = run.pop("rows")
            run["check"] = compare(rows, expected)
            run["output_sha256"] = hashlib.sha256(
                json.dumps(rows, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
            ).hexdigest()
        runs.append(run)

    wrong = copy.deepcopy(expected)
    wrong[0]["values"][0] += 0.01
    negative = compare(wrong, expected)
    passed = (
        all(run.get("check", {}).get("passed", False) for run in runs)
        and len({run["output_sha256"] for run in runs}) == 1
        and not negative["passed"]
    )
    return {
        "id": int(notebook_id),
        "status": "VALIDATED_NUMERICAL_SUBTASK" if passed else "VALIDATION_FAILED",
        "source_sha256": hashlib.sha256(source.encode()).hexdigest(),
        "data_license": assets["data_license"],
        "absolute_tolerance": ATOL,
        "relative_tolerance": RTOL,
        "runs": runs,
        "negative_control": {"evidence_type": "SYNTHETIC", **negative},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    assets = json.loads((HERE / "assets.json").read_text())
    image = local_image_id()
    cases = [
        check_repair(notebook_id, args.raw, assets[notebook_id], image, filename, reference)
        for notebook_id, (filename, reference) in CASES.items()
    ]
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump({"image": image, "cases": cases}, stream, indent=2, allow_nan=False)
        stream.write("\n")
    return 0 if all(case["status"] == "VALIDATED_NUMERICAL_SUBTASK" for case in cases) else 1


if __name__ == "__main__":
    raise SystemExit(main())
