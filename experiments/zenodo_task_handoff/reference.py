"""Run the reviewed tabular computation with the Python standard library."""

import csv
import json
import math
import statistics
from collections import Counter, defaultdict
from pathlib import Path


def compute(dataset, spec):
    grouped = defaultdict(list)
    with dataset.open(encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream):
            key = tuple(row[field] for field in spec["group"])
            if "" not in key or spec.get("missing_groups"):
                grouped[key].append(row)
    results = []
    for key, rows in sorted(grouped.items()):
        result = dict(zip(spec["group"], key, strict=True))
        if "ecdf" in spec:
            field = spec["ecdf"]
            counts = Counter(float(row[field]) for row in rows if row[field] != "")
            total = sum(counts.values())
            seen = 0
            for measurement, count in sorted(counts.items()):
                seen += count
                results.append({
                    **result, field: measurement, "cumulative_fraction": seen / total,
                })
            continue
        if "regression" in spec:
            x, y = spec["regression"]
            pairs = [(float(row[x]), float(row[y])) for row in rows if row[x] and row[y]]
            intercept = slope = None
            if len(pairs) >= 2 and len({p[0] for p in pairs}) >= 2:
                fit = statistics.linear_regression(*zip(*pairs, strict=True))
                intercept, slope = fit.intercept, fit.slope
            result.update(intercept=intercept, slope=slope)
        if "correlation" in spec:
            x, y = spec["correlation"]
            pairs = [(float(row[x]), float(row[y])) for row in rows if row[x] and row[y]]
            pearson = None
            if len(pairs) >= 2:
                try:
                    pearson = statistics.correlation(*zip(*pairs, strict=True))
                except statistics.StatisticsError:
                    pass
            result["pearson_r"] = pearson
        for field, methods in spec["statistics"].items():
            if field == "*":
                result["count"] = len(rows)
                continue
            if methods == ["files_with_short_names"]:
                result[f"{field}_files_with_short_names"] = sum(
                    any(name not in {"r", "R"} and len(name) < 3
                        for name in row[field].split(";"))
                    for row in rows
                    if row[field]
                )
                continue
            values = [float(row[field]) for row in rows if row[field] != ""]
            for name in methods:
                answer = None
                if name == "nonzero_count":
                    answer = sum(value != 0 for value in values)
                elif name == "sum":
                    answer = math.fsum(values)
                elif name == "missing_count":
                    answer = len(rows) - len(values)
                elif name == "range" and values:
                    answer = max(values) - min(values)
                elif name == "minimum" and values:
                    answer = min(values)
                elif name == "maximum" and values:
                    answer = max(values)
                elif name == "iqr" and values:
                    quartiles = statistics.quantiles(values, n=4, method="inclusive") if len(values) > 1 else None
                    answer = quartiles[2] - quartiles[0] if quartiles else 0.0
                elif name == "mean" and values:
                    answer = statistics.fmean(values)
                elif name == "median" and values:
                    answer = statistics.median(values)
                elif name == "sample_stdev" and len(values) >= 2:
                    answer = statistics.stdev(values)
                result[f"{field}_{name}"] = answer
        results.append(result)
    if "top" in spec:
        results.sort(key=lambda row: (-row["count"], *(row[field] for field in spec["group"])))
        results = results[: spec["top"]]
    return results


def main():
    root = Path(__file__).resolve().parent
    spec = json.loads((root / "computation.json").read_text())
    values = compute(root / "benchmark/datasets/input.csv", spec)
    target = Path("pred_results/result.json")
    target.parent.mkdir(exist_ok=True)
    target.write_text(json.dumps(values, allow_nan=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
