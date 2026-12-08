import csv
import math


def pendulum(root):
    def difference(a, b):
        return [u - v for u, v in zip(a, b, strict=True)]

    def cross(a, b):
        return [a[(i + 1) % 3] * b[(i + 2) % 3] - a[(i + 2) % 3] * b[(i + 1) % 3] for i in range(3)]

    def unit(a):
        length = math.hypot(*a)
        return [v / length for v in a]

    frames = []
    time = []
    with (root / "pendulum.csv").open(newline="") as stream:
        rows = csv.reader(stream)
        next(rows)
        for raw in rows:
            t, *xyz = map(float, raw)
            axis = difference(xyz[3:6], xyz[:3])
            plane = difference(xyz[6:9], xyz[3:6])
            e1, e2 = unit(axis), unit(cross(plane, axis))
            time.append(t)
            frames.append((e1, e2, cross(e1, e2)))
    result = []
    for index in (20, 75, 125, 175, 220, 275):
        left, right = frames[index - 1], frames[index + 1]
        current = frames[index]
        dt = 2 * time[1]
        angular = []
        for i in range(3):
            a, b = (i + 1) % 3, (i + 2) % 3
            rate = [delta / dt for delta in difference(right[a], left[a])]
            angular.append(math.fsum(x * y for x, y in zip(rate, current[b], strict=True)))
        result.append(([str(index)], [time[index], *angular]))
    return result


if __name__ == "__main__":
    import json
    from pathlib import Path
    rows = pendulum(Path("benchmark/datasets"))
    destination = Path("pred_results") / 'pendulum.json'
    destination.parent.mkdir(exist_ok=True)
    values = [dict(key=key, values=metrics) for key, metrics in rows]
    destination.write_text(json.dumps(values, allow_nan=False) + "\n", encoding="utf-8")
