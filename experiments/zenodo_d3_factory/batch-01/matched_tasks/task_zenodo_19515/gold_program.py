import csv
import math
import statistics
from collections import defaultdict


def county_agreement(root):
    grouped = defaultdict(list)
    with (root / "nass.csv").open(newline="") as stream:
        observed = {}
        for row in csv.DictReader(stream):
            if not (row["state_fips_code"].isdigit() and row["county_code"].isdigit()):
                continue
            try:
                area = float(row["Value"].replace(",", "")) * 4046.86 / 1e6
            except ValueError:
                continue
            county = str(int(row["state_fips_code"]) * 1000 + int(row["county_code"]))
            observed[county] = area
    with (root / "csdl.csv").open(newline="") as stream:
        for row in csv.DictReader(stream):
            if row["masterid"] in observed and row["1"]:
                state = f"{int(row['STATEFP']):02d}"
                grouped[state].append((observed[row["masterid"]], float(row["1"]) / 1e6))
    results = []
    for key, pairs in sorted(grouped.items()):
        x = [observed_area for observed_area, _ in pairs]
        errors = [b - a for a, b in pairs]
        mse = math.fsum(e**2 for e in errors) / len(pairs)
        results.append(
            ([key], [len(pairs), statistics.mean(errors), mse, 1 - mse / statistics.pvariance(x)])
        )
    return results


if __name__ == "__main__":
    import json
    from pathlib import Path
    rows = county_agreement(Path("benchmark/datasets"))
    destination = Path("pred_results") / 'county_agreement.json'
    destination.parent.mkdir(exist_ok=True)
    values = [dict(key=key, values=metrics) for key, metrics in rows]
    destination.write_text(json.dumps(values, allow_nan=False) + "\n", encoding="utf-8")
