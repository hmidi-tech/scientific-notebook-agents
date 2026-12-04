import statistics


def jump_data(root):
    force = [float(line) for line in (root / "vertical_force.txt").read_text().splitlines()]
    minimum = min(force)
    return statistics.mean(force[:60]) / 9.8, [value - minimum for value in force]


def propulsion(root):
    mass, corrected = jump_data(root)
    weight = mass * 9.8
    start = next(i for i, value in enumerate(corrected) if value < 0.95 * weight)
    end = next(i for i, value in enumerate(corrected) if value < 10)
    force = corrected[start : end + 1]
    velocity = displacement = 0.0
    powers = [0.0]
    for left, right in zip(force[:-1], force[1:], strict=True):
        following = velocity + ((left + right) / 2 - weight) / (mass * 600)
        displacement += (velocity + following) / 1200
        velocity = following
        powers.append(right * velocity)
    return [
        (
            ["propulsion"],
            [start / 600, end / 600, mass, mass * velocity, velocity, displacement, max(powers)],
        )
    ]


if __name__ == "__main__":
    import json
    from pathlib import Path
    rows = propulsion(Path("benchmark/datasets"))
    destination = Path("pred_results") / 'propulsion.json'
    destination.parent.mkdir(exist_ok=True)
    values = [dict(key=key, values=metrics) for key, metrics in rows]
    destination.write_text(json.dumps(values, allow_nan=False) + "\n", encoding="utf-8")
