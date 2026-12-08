"""Curator reference for the first planar motion of notebook 22652.

Authored transcription using complex arithmetic for the rotation and derivative.
The source notebook used a homogeneous transform and an angular-velocity cross product.
"""

import cmath
import json
import math
from pathlib import Path


def main() -> None:
    model = json.loads(Path("datasets/kinematics.json").read_bytes())
    start, stop = model["time_span_s"]
    angular_speed = model["angular_speed_rad_s"]
    translation_velocity = complex(*model["center_velocity_m_s"])
    axis_x, axis_y = model["semi_axes_m"]
    phase = math.tau * model["point_index"] / (model["contour_samples"] - 1)
    point = complex(axis_x * math.cos(phase), axis_y * math.sin(phase))
    rows = []
    for frame in model["frames"]:
        elapsed = (stop - start) * frame / (model["time_samples"] - 1)
        offset = point * cmath.exp(1j * angular_speed * elapsed)
        position = translation_velocity * elapsed + offset
        velocity = translation_velocity + 1j * angular_speed * offset
        rows.append(
            {
                "frame": frame,
                "time_s": start + elapsed,
                "position": [position.real, position.imag],
                "velocity": [velocity.real, velocity.imag],
            }
        )

    output = Path("pred_results/kinematics.json")
    output.parent.mkdir(exist_ok=True)
    with output.open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(rows, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
