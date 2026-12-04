import csv
import statistics


def municipal(root):
    result = []
    for code in ("26", "45", "60", "85"):
        with (root / f"municipal_{code}.csv").open(newline="") as stream:
            rows = csv.reader(stream)
            next(rows)
            row = next(r for r in rows if r[1].strip() == "AMHERSTBURG")
        samples = [float(x) for x in row[2:]]
        early, late = samples[:30], samples[2071 - 1981 : 2100 - 1981]
        a, b = statistics.mean(early), statistics.mean(late)
        result.append(([row[0]], [len(early), len(late), a, b, b - a]))
    return result


if __name__ == "__main__":
    import json
    from pathlib import Path
    rows = municipal(Path("benchmark/datasets"))
    destination = Path("pred_results") / 'municipal.json'
    destination.parent.mkdir(exist_ok=True)
    values = [dict(key=key, values=metrics) for key, metrics in rows]
    destination.write_text(json.dumps(values, allow_nan=False) + "\n", encoding="utf-8")
