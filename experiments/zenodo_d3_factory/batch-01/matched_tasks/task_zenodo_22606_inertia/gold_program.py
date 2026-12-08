import csv
import math


def limb_inertia(root):
    joints = [(1.011, 0.013), (0.849, 0.110), (0.864, 0.549), (0.721, 0.928)]
    names = ("Foot", "Leg", "Thigh")
    with (root / "dempster.tsv").open(newline="") as stream:
        table = {row["Segment"]: row for row in csv.DictReader(stream, delimiter="\t")}
    segments = []
    for i, name in enumerate(names):
        distal, proximal = joints[i : i + 2]
        row = table[name]
        mass = 100 * float(row["Mass"])
        relative = float(row["CM prox"])
        center = [p + relative * (d - p) for d, p in zip(distal, proximal, strict=True)]
        inertia = mass * (float(row["Rg CM"]) * math.dist(distal, proximal)) ** 2
        segments.append((name, mass, center, inertia))
    mass = math.fsum(s[1] for s in segments)
    center = [math.fsum(s[1] * s[2][axis] for s in segments) / mass for axis in (0, 1)]
    around_center = math.fsum(
        inertia + mass * math.dist(coords, center) ** 2 for _, mass, coords, inertia in segments
    )
    around_hip = math.fsum(
        inertia + mass * math.dist(coords, joints[-1]) ** 2 for _, mass, coords, inertia in segments
    )
    return [
        *(([name], [*coords, inertia]) for name, _, coords, inertia in segments),
        (["Lower limb"], [*center, around_center, around_hip, mass]),
    ]


if __name__ == "__main__":
    import json
    from pathlib import Path
    rows = limb_inertia(Path("benchmark/datasets"))
    destination = Path("pred_results") / 'limb_inertia.json'
    destination.parent.mkdir(exist_ok=True)
    values = [dict(key=key, values=metrics) for key, metrics in rows]
    destination.write_text(json.dumps(values, allow_nan=False) + "\n", encoding="utf-8")
