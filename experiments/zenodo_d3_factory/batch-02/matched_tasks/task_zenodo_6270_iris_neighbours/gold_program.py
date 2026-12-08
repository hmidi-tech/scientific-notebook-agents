import csv
import math


def iris_neighbours(folder):
    from statistics import mean, median, pstdev

    with (folder / "iris.csv").open(encoding="utf-8") as stream:
        reader = csv.reader(stream)
        next(reader)
        items = [(tuple(map(float, row[:4])), int(row[4])) for row in reader]
    centres = [mean(col) for col in zip(*(p for p, _ in items), strict=True)]
    scales = [pstdev(col) for col in zip(*(p for p, _ in items), strict=True)]
    points = [
        (tuple((x - m) / s for x, m, s in zip(point, centres, scales, strict=True)), label)
        for point, label in items
    ]
    results = []
    for label, name in enumerate(("setosa", "versicolor", "virginica")):
        ratios = []
        for index, (point, target) in enumerate(points):
            if target != label:
                continue
            by_class = [[], [], []]
            for j, (other, other_class) in enumerate(points):
                if j != index:
                    by_class[other_class].append(math.dist(point, other))
            second = [sorted(values)[1] for values in by_class]
            ratio = min(value for k, value in enumerate(second) if k != label) / second[label]
            ratios.append(ratio)
        results.append(
            ([name], [len(ratios), mean(ratios), median(ratios), sum(x < 1 for x in ratios)])
        )
    return results


if __name__ == "__main__":
    import json
    from pathlib import Path
    rows = iris_neighbours(Path("benchmark/datasets"))
    destination = Path("pred_results") / 'iris_neighbours.json'
    destination.parent.mkdir(exist_ok=True)
    values = [dict(key=key, values=metrics) for key, metrics in rows]
    destination.write_text(json.dumps(values, allow_nan=False) + "\n", encoding="utf-8")
