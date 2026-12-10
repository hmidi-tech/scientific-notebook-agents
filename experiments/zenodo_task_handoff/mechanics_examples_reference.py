"""Calculate numerical outputs for selected biomechanics and statistics examples."""

import json
from math import atan2, degrees, dist, exp, factorial, floor, hypot, sqrt
from pathlib import Path


def dot(a, b):
    return sum(x * y for x, y in zip(a, b, strict=True))


def cross(a, b):
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2],
            a[0] * b[1] - a[1] * b[0]]


def frame(p):
    first, second, third = p["markers"]
    axis = [a - b for a, b in zip(second, first, strict=True)]
    offset = [a - b for a, b in zip(third, first, strict=True)]
    normal = cross(axis, offset)
    vectors = [axis, normal, cross(axis, normal)]
    result = []
    for index, vector in enumerate(vectors, 1):
        length = sqrt(dot(vector, vector))
        x, y, z = (component / length for component in vector)
        result.append({"axis": index, "x": x, "y": y, "z": z})
    return result


def coordinates(p):
    markers = p["markers"]
    centroid = [sum(values) / 3 for values in zip(*markers, strict=True)]
    axes = frame(p)
    result = []
    for index, marker in enumerate(markers, 1):
        relative = [a - b for a, b in zip(marker, centroid, strict=True)]
        x, y, z = (dot(relative, [axis["x"], axis["y"], axis["z"]]) for axis in axes)
        result.append({"marker": index, "u": x, "v": y, "w": z})
    return result


def jerk(p):
    duration = p["duration"]
    difference = p["end"] - p["start"]
    coefficients = [p["start"], 0, 0, 10 * difference, -15 * difference, 6 * difference]
    result = []
    for t in p["times"]:
        row = {"time": t}
        for order, name in enumerate(("position", "velocity", "acceleration", "jerk")):
            row[name] = sum(
                coefficients[k] * factorial(k) / factorial(k - order)
                * (t / duration) ** (k - order) / duration ** order
                for k in range(order, 6)
            )
        result.append(row)
    return result


def constant_acceleration(p):
    return [{"time": t, "position": p["position"] + (p["velocity"] + p["acceleration"] * t / 2) * t,
             "velocity": p["velocity"] + p["acceleration"] * t, "acceleration": p["acceleration"]}
            for t in p["times"]]


def curvature(p):
    result = []
    for t in p["times"]:
        vx = p["horizontal_speed"]
        vy = p["initial_vertical_speed"] - p["gravity"] * t
        s = hypot(vx, vy)
        result.append({"time": t, "speed": s, "tangent_x": vx / s, "tangent_y": vy / s,
                       "curvature": abs(vx * p["gravity"]) / s ** 3})
    return result


def posterior(p):
    rows = []
    for base in p["priors"]:
        positive = base * p["true_positive"] + (1 - base) * p["false_positive"]
        rows.append({"prior": base, "positive_probability": positive,
                     "posterior": base * p["true_positive"] / positive})
    return rows


def planar_alignment(p):
    a, b = p["before"], p["after"]
    dx, dy = b[1][0] - b[0][0], b[1][1] - b[0][1]
    length = hypot(dx, dy)
    c, s = dx / length, dy / length
    x = b[0][0] - (c*a[0][0] - s*a[0][1])
    y = b[0][1] - (s*a[0][0] + c*a[0][1])
    errors = [dist((c*left[0]-s*left[1]+x, s*left[0]+c*left[1]+y), right)
              for left, right in zip(a, b, strict=True)]
    return [{"r00": c, "r01": -s, "r10": s, "r11": c, "translation_x": x,
             "translation_y": y, "rmse": sqrt(sum(e**2 for e in errors) / len(errors))}]


def triangle(p):
    return [{"x": (p["base"] + p["apex_x"]) / 3, "y": p["height"] / 3,
             "area": 0.5 * p["base"] * p["height"]}]


def normalized_signal(p):
    values = p["samples"]
    intervals = len(values) - 1
    result = []
    for percent in p["percent"]:
        left, remainder = divmod(percent * intervals, 100)
        right = min(left + 1, intervals)
        amplitude = values[left] + (values[right] - values[left]) * remainder / 100
        result.append({"percent": percent, "amplitude": amplitude})
    return result


def projectile_angle(p):
    return [{"speed": speed, "angle_deg": degrees(
        atan2(speed, sqrt(speed**2 + 2 * p["gravity"] * p["height"]))
    )} for speed in p["speeds"]]


def periodic_position(p):
    rows = []
    for index, (position, velocity, acceleration) in enumerate(p["states"]):
        advanced = position + (velocity + acceleration * p["dt"] / 2) * p["dt"]
        wraps = floor(advanced / p["length"])
        rows.append({"particle": index, "wraps": wraps,
                     "position": advanced - wraps * p["length"]})
    return rows


def bond_energy(p):
    return [{"length": r, "energy": p["k"] * (r - p["equilibrium"])**2 / 2,
             "force": p["k"] * (p["equilibrium"] - r)} for r in p["lengths"]]


def electrostatic_energy(p):
    return [{"distance": r, "energy": (p["constant"] / r) * p["q1"] * p["q2"]}
            for r in p["distances"]]


def buckingham(p):
    return [{"distance": r, "energy": p["a"] * exp(-p["b"] * r) - p["c"] / r**6}
            for r in p["distances"]]


def cutoff_force(p):
    result = []
    for r in p["distances"]:
        ratio = p["sigma"] / r
        force = 24 * p["epsilon"] * ratio**6 / r * (2 * ratio**6 - 1) if r < p["cutoff"] else 0.0
        result.append({"distance": r, "force": force})
    return result


METHODS = {"frame": frame, "coordinates": coordinates, "jerk": jerk,
           "constant_acceleration": constant_acceleration, "curvature": curvature,
           "posterior": posterior, "planar_alignment": planar_alignment, "triangle": triangle,
           "normalized_signal": normalized_signal, "projectile_angle": projectile_angle,
           "periodic_position": periodic_position, "bond_energy": bond_energy,
           "electrostatic_energy": electrostatic_energy, "buckingham": buckingham,
           "cutoff_force": cutoff_force}


def main():
    root = Path(__file__).resolve().parent
    config = json.loads((root / "computation.json").read_text())
    data = json.loads((root / "benchmark/datasets/input.json").read_text())
    results = METHODS[config["method"]](data)
    output = Path("pred_results/result.json")
    output.parent.mkdir(exist_ok=True)
    output.write_text(json.dumps(results, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
