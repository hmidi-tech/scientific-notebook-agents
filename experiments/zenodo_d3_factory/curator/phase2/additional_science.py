"""Reviewed Iris and arm26 computations for the Phase 2 task factory."""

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


def mot_rows(path):
    with path.open(encoding="utf-8") as stream:
        for line in stream:
            if line.strip() == "endheader":
                break
        next(stream)
        return [tuple(map(float, line.split())) for line in stream if line.strip()]


def elbow_forces(folder):
    arms = mot_rows(folder / "moment_arms.mot")
    forces = mot_rows(folder / "force_limits.mot")
    out = []
    for index, (arm, force) in enumerate(zip(arms, forces, strict=True)):
        if arm[:2] != force[:2]:
            raise ValueError("Unaligned model angle tables")
        lever, capacity = arm[2:], force[2:]
        maximum = sum(r * bound for r, bound in zip(lever, capacity, strict=True))
        if maximum < 20:
            result = [0, 0.0, 0.0, 0.0]
        else:
            active = set(range(3))
            solution = [0.0] * 3
            remaining = 20.0
            while active:
                multiplier = remaining / sum(lever[i] ** 2 for i in active)
                saturated = {i for i in active if multiplier * lever[i] > capacity[i]}
                if not saturated:
                    for i in active:
                        solution[i] = multiplier * lever[i]
                    break
                for i in saturated:
                    solution[i] = capacity[i]
                    remaining -= lever[i] * capacity[i]
                active.difference_update(saturated)
            result = [1, *solution]
        out.append(([f"{index:03}"], [arm[1], maximum, *result]))
    return out
