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


def summary(values, metric):
    series = [row[0] for row in values]
    methods = {
        "mean": statistics.mean,
        "median": statistics.median,
        "count": len,
        "sum": math.fsum,
        "min": min,
        "max": max,
        "std": statistics.stdev,
    }
    return [methods[metric](series)]


def correlation(values):
    x, y = zip(*values, strict=True)
    return [statistics.correlation(x, y)]


def regression(values):
    x, y = zip(*values, strict=True)
    fit = statistics.linear_regression(x, y)
    return [fit.slope, fit.intercept, statistics.correlation(x, y) ** 2]


def binary_metrics(values):
    if any(a not in (0, 1) or b not in (0, 1) for a, b in values):
        raise ValueError("Expected binary labels and predictions")
    return [sum(a == b for a, b in values) / len(values)]


def integration(values):
    if len(values) < 2 or any(b[0] <= a[0] for a, b in zip(values[:-1], values[1:], strict=True)):
        raise ValueError("Expected at least two strictly increasing coordinates")
    return [
        math.fsum(
            (x1 - x0) * (y0 + y1) / 2
            for (x0, y0), (x1, y1) in zip(values[:-1], values[1:], strict=True)
        )
    ]


def calculate(path, spec):
    if spec["template"] == "summary":
        return [
            {"key": list(key), "values": summary(values, spec["metric"])}
            for key, values in sorted(read_groups(path, spec).items())
        ]
    methods = {
        "describe": describe,
        "paired_error": paired_error,
        "correlation": correlation,
        "regression": regression,
        "binary_metrics": binary_metrics,
        "integration": integration,
    }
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
        {'template': 'correlation',
         'group': [],
         'columns': ['RMSD RNA', 'fulllength|FULL|tanimoto'],
         'output': 'model_b65e8b62e4.json',
         'metric': 'correlation',
         'filename': 'ligrmsd_similarity.csv'}
    )
