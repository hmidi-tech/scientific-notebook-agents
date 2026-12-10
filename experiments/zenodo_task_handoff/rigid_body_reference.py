"""Compute rigid-body marker kinematics from the supplied motion parameters."""

import cmath
import json
from pathlib import Path


def main():
    root = Path(__file__).resolve().parent
    spec = json.loads((root / "benchmark/datasets/motion.json").read_text())
    initial = complex(spec["a"] * cmath.cos(spec["marker_angle"]).real,
                      spec["b"] * cmath.sin(spec["marker_angle"]).real)
    center_v0 = complex(*spec["center_v0"])
    center_a = complex(*spec["center_a"])
    rows = []
    for frame in spec["frames"]:
        t = spec["duration"] * frame / (spec["frame_count"] - 1)
        phase = t * (spec["omega0"] + spec["alpha"] * t / 2)
        omega = spec["omega0"] + spec["alpha"] * t
        relative = cmath.exp(1j * phase) * initial
        position = relative + (center_v0 + center_a * t / 2) * t
        row = {"frame": frame, "time_s": t, "x": position.real, "y": position.imag}
        if spec["quantity"] == "velocity":
            derivative = center_v0 + center_a * t + 1j * omega * relative
            row.update(vx=derivative.real, vy=derivative.imag)
        else:
            derivative = center_a + (1j * spec["alpha"] - omega ** 2) * relative
            row.update(ax=derivative.real, ay=derivative.imag)
        rows.append(row)
    output = Path("pred_results/result.json")
    output.parent.mkdir(exist_ok=True)
    output.write_text(json.dumps(rows, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
