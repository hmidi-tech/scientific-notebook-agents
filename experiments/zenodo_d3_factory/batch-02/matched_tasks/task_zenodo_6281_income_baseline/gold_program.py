import csv
from collections import Counter
from statistics import mean


def income_baseline(folder):
    def tier(hours):
        return 0 if hours <= 30 else (1 if hours <= 44 else 2)

    with (folder / "hours_income.csv").open(encoding="utf-8") as stream:
        data = [
            (tier(int(row["hours"])), int(row["income"] == ">50K"))
            for row in csv.DictReader(stream)
        ]
    cutoff = 2 * len(data) // 3
    train, test = data[:cutoff], data[cutoff:]
    counts = Counter(group for group, _ in train)
    positives = Counter(group for group, label in train if label)
    rates = {group: positives[group] / count for group, count in counts.items()}
    baseline = mean((rates[group] - label) ** 2 for group, label in test)
    common_rate = sum(positives.values()) / cutoff
    unconditional = mean((common_rate - label) ** 2 for _, label in test)
    rows = [(["brier"], [len(test), baseline, unconditional])]
    for threshold in (0.25, 0.35):
        cells = Counter((label, rates[group] >= threshold) for group, label in test)
        tn, fp, fn, tp = (cells[pair] for pair in ((0, False), (0, True), (1, False), (1, True)))
        balanced = ((tn / (tn + fp)) + (tp / (tp + fn))) / 2
        rows.append(([f"threshold_{threshold:.2f}"], [tn, fp, fn, tp, balanced]))
    return rows


if __name__ == "__main__":
    import json
    from pathlib import Path
    rows = income_baseline(Path("benchmark/datasets"))
    destination = Path("pred_results") / 'income_baseline.json'
    destination.parent.mkdir(exist_ok=True)
    values = [dict(key=key, values=metrics) for key, metrics in rows]
    destination.write_text(json.dumps(values, allow_nan=False) + "\n", encoding="utf-8")
