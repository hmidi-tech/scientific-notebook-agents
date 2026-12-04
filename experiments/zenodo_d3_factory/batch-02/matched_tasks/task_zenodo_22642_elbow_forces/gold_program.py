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


if __name__ == "__main__":
    import json
    from pathlib import Path
    rows = elbow_forces(Path("benchmark/datasets"))
    destination = Path("pred_results") / 'elbow_forces.json'
    destination.parent.mkdir(exist_ok=True)
    values = [dict(key=key, values=metrics) for key, metrics in rows]
    destination.write_text(json.dumps(values, allow_nan=False) + "\n", encoding="utf-8")
