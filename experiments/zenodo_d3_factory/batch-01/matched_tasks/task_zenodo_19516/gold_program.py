import csv
import statistics


def rotation(root):
    def rows(name):
        with (root / name).open(newline="") as stream:
            return list(csv.DictReader(stream))

    estimates = {(r["state"], r["year"]): r for r in rows("survey.csv")}
    results = []
    for year in ("2001", "2005", "2010"):
        pairs = []
        for row in rows(f"rotation_{year}.csv"):
            survey = estimates.get((row["STATE_ABBR"], year))
            if survey is None or not survey["corn_estimate"] or not survey["soy_estimate"]:
                continue
            if not row["1"] or not row["5"]:
                continue
            a, b = float(survey["corn_estimate"]), float(survey["soy_estimate"])
            c, d = float(row["1"]), float(row["5"])
            if a + b and c + d:
                pairs.append((b / (a + b), d / (c + d)))
        x, y = zip(*pairs, strict=True)
        slope, intercept = statistics.linear_regression(x, y)
        results.append(([year], [len(x), slope, intercept, statistics.correlation(x, y) ** 2]))
    return results


if __name__ == "__main__":
    import json
    from pathlib import Path
    rows = rotation(Path("benchmark/datasets"))
    destination = Path("pred_results") / 'rotation.json'
    destination.parent.mkdir(exist_ok=True)
    values = [dict(key=key, values=metrics) for key, metrics in rows]
    destination.write_text(json.dumps(values, allow_nan=False) + "\n", encoding="utf-8")
