"""Standalone numerical operations embedded in deterministic factory references."""

import csv
import json
import math
import statistics
from collections import defaultdict
from pathlib import Path


def read_groups(path, spec):
    groups = defaultdict(list)
    with path.open(encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream):
            key = tuple(row[name] for name in spec["group"])
            groups[key].append(tuple(float(row[name]) for name in spec["columns"]))
    return groups


def describe(values):
    flat = [row[0] for row in values]
    return [len(flat), statistics.mean(flat), statistics.stdev(flat), min(flat), max(flat)]


def paired_error(values):
    truth, pred = zip(*values, strict=True)
    errors = [a - b for a, b in values]
    mse = math.fsum(error**2 for error in errors) / len(values)
    bias = statistics.mean(errors)
    return [
        len(truth),
        bias,
        mse,
        1 - len(values) * mse / (len(truth) * statistics.pvariance(truth)),
    ]


def calculate(path, spec):
    methods = {"describe": describe, "paired_error": paired_error}
    method = methods[spec["template"]]
    groups = read_groups(path, spec)
    return [{"key": list(key), "values": method(groups[key])} for key in sorted(groups)]


def run(spec):
    path = Path("benchmark/datasets") / spec["filename"]
    output = Path("pred_results") / spec["output"]
    output.parent.mkdir(exist_ok=True)
    output.write_text(json.dumps(calculate(path, spec), allow_nan=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    run(
        {'template': 'describe',
         'group': ['state'],
         'columns': ['mean_images'],
         'output': 'landsat_coverage.json',
         'filename': 'landsat_coverage.csv'}
    )
