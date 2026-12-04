import csv
import statistics


def regional(root):
    means = {}
    with (root / "regions.csv").open(newline="") as stream:
        rows = csv.reader(stream)
        next(rows)
        for row in rows:
            if row[0] in ("RCP2.6", "RCP8.5"):
                means[row[1].strip(), row[0]] = statistics.mean(map(float, row[-20:]))
    return [
        ([region], [low, means[region, "RCP8.5"], means[region, "RCP8.5"] - low])
        for (region, scenario), low in sorted(means.items())
        if scenario == "RCP2.6"
    ]


if __name__ == "__main__":
    import json
    from pathlib import Path
    rows = regional(Path("benchmark/datasets"))
    destination = Path("pred_results") / 'regional.json'
    destination.parent.mkdir(exist_ok=True)
    values = [dict(key=key, values=metrics) for key, metrics in rows]
    destination.write_text(json.dumps(values, allow_nan=False) + "\n", encoding="utf-8")
