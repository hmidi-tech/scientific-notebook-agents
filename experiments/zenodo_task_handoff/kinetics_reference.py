"""Compute mechanics quantities from the archived marker trajectories."""

import csv
import json
import math
from pathlib import Path


def difference(left, right):
    return [a - b for a, b in zip(left, right, strict=True)]


def dot(left, right):
    return math.fsum(a * b for a, b in zip(left, right, strict=True))


def evaluate(rows, method):
    if method == "pendulum_marker_lengths":
        return [
            {"pair": name, "mean_m": math.fsum(lengths) / len(lengths),
             "span_m": max(lengths) - min(lengths)}
            for name, a, b in (("m1_m2", 1, 4), ("m1_m3", 1, 7), ("m2_m3", 4, 7))
            for lengths in [[math.dist(row[a:a+3], row[b:b+3]) for row in rows]]
        ]
    result = []
    indices = range(2, len(rows) - 2) if method.startswith("pendulum") else range(0, len(rows), 100)
    dt = rows[1][0] - rows[0][0]
    for i in indices:
        row = rows[i]
        answer = {"time_s": row[0]}
        first, second, third = row[1:4], row[4:7], row[7:10]
        if method == "pendulum_lean":
            direction = difference(second, first)
            answer["cosine"] = -direction[2] / math.hypot(*direction)
        elif method == "pendulum_translational_energy":
            velocity = [value / (2 * dt) for value in difference(rows[i+1][4:7], rows[i-1][4:7])]
            answer.update(kinetic_j=dot(velocity, velocity) / 2, potential_j=9.81 * second[2])
        elif method == "pendulum_pivot_force":
            outward = difference(rows[i+2][4:7], second)
            inward = difference(second, rows[i-2][4:7])
            forces = [a / (4 * dt**2) for a in difference(outward, inward)]
            answer.update(fx_n=forces[0], fy_n=forces[1], fz_n=forces[2] + 9.81)
        elif method == "posture_ankle_midpoint":
            midpoint = [(a + b) / 2 for a, b in zip(second, third, strict=True)]
            dx, dy, dz = difference(first, midpoint)
            answer.update(horizontal_offset_m=math.hypot(dx, dz), height_m=dy)
        elif method == "posture_lateral_sway":
            lateral = (third[0] - second[0], third[2] - second[2])
            relative = (first[0] - second[0], first[2] - second[2])
            answer["fraction"] = dot(lateral, relative) / dot(lateral, lateral)
        else:
            raise ValueError(f"Unknown kinetics method: {method}")
        result.append(answer)
    return result


def main():
    root = Path(__file__).resolve().parent
    method = json.loads((root / "computation.json").read_text())["method"]
    with (root / "benchmark/datasets/motion.csv").open(newline="") as stream:
        reader = csv.reader(stream)
        next(reader)
        rows = [list(map(float, row)) for row in reader]
    output = Path("pred_results/result.json")
    output.parent.mkdir(exist_ok=True)
    output.write_text(json.dumps(evaluate(rows, method), allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
