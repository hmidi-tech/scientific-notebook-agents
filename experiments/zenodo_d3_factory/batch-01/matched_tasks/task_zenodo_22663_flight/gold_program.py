import statistics


def jump_data(root):
    force = [float(line) for line in (root / "vertical_force.txt").read_text().splitlines()]
    minimum = min(force)
    return statistics.mean(force[:60]) / 9.8, [value - minimum for value in force]


def flight(root):
    _, corrected = jump_data(root)
    airborne = [i for i, val in enumerate(corrected) if val < 10]
    first, last = airborne[0] / 600, airborne[-1] / 600
    duration = last - first
    return [(["flight"], [first, last, duration, 9.8 * duration**2 / 8])]


if __name__ == "__main__":
    import json
    from pathlib import Path
    rows = flight(Path("benchmark/datasets"))
    destination = Path("pred_results") / 'flight.json'
    destination.parent.mkdir(exist_ok=True)
    values = [dict(key=key, values=metrics) for key, metrics in rows]
    destination.write_text(json.dumps(values, allow_nan=False) + "\n", encoding="utf-8")
