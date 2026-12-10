"""Reference calculations for six structurally distinct mechanics and signal tasks."""

import json
import math
from pathlib import Path


def stereo(p):
    output = []
    for i, (left_x, left_y, right_x) in enumerate(p["observations"]):
        z = p["focal"] * p["baseline"] / (left_x - right_x)
        output.append({"point": i, "x": z*(left_x-p["cx"])/p["focal"],
                       "y": z*(left_y-p["cy"])/p["focal"], "z": z})
    return output


def cusum(p):
    high = low = 0
    output = []
    for i, value in enumerate(p["signal"]):
        residual = value-p["center"]
        high = max(0, high+residual-p["drift"])
        low = max(0, low-residual-p["drift"])
        if high >= p["threshold"] or low >= p["threshold"]:
            output.append({"index": i, "direction": "up" if high >= p["threshold"] else "down"})
            high = low = 0
    return output


def composite_inertia(p):
    parts = p["segments"]
    mass = sum(row["mass"] for row in parts)
    center = sum(row["mass"]*row["center"] for row in parts)/mass
    def about(axis):
        return sum(row["inertia"] + row["mass"]*(row["center"]-axis)**2 for row in parts)
    return [{"center": center, "centroidal_inertia": about(center), "pivot_inertia": about(p["pivot"])}]


def drag_apex(p):
    beta = p["drag"]/p["mass"]
    gravity = p["gravity"]
    time_scale = 1/math.sqrt(gravity*beta)
    speed_scale = math.sqrt(gravity/beta)
    result = []
    for speed in p["speeds"]:
        angle = math.atan(speed/speed_scale)
        result.append({"speed": speed, "apex_time": time_scale*angle,
                       "height_gain": -math.log(math.cos(angle))/beta})
    return result


def spring_modes(p):
    total_mass = p["mass1"] + p["mass2"]
    ratio = p["mass1"] / total_mass
    omega_squared = p["spring"]*(1/p["mass1"] + 1/p["mass2"])
    return [{"translation_omega": 0.0, "relative_omega": math.sqrt(omega_squared),
             "relative_amplitude1": 1-ratio, "relative_amplitude2": -ratio}]


def cell_flux(p):
    output = []
    for i, (left,right,bottom,top) in enumerate(p["cells"]):
        vertical_common = math.sin(top)-math.sin(bottom)
        right_flux = vertical_common - math.cos(right)*(top-bottom)
        left_flux = vertical_common - math.cos(left)*(top-bottom)
        horizontal_common = math.cos(right)-math.cos(left)
        up_flux = horizontal_common + math.sin(top)*(right-left)
        down_flux = horizontal_common + math.sin(bottom)*(right-left)
        flux = right_flux-left_flux+up_flux-down_flux
        output.append({"cell": i, "net_flux": flux, "mean_divergence": flux/((right-left)*(top-bottom))})
    return output


METHODS = {
    "rectified_stereo_triangulation": stereo,
    "two_sided_cusum_reset": cusum,
    "composite_parallel_axis_inertia": composite_inertia,
    "quadratic_drag_apex": drag_apex,
    "free_spring_normal_modes": spring_modes,
    "finite_volume_face_flux": cell_flux,
}


def main():
    root = Path(__file__).resolve().parent
    params = json.loads((root / "benchmark/datasets/model.json").read_text())
    method = json.loads((root / "computation.json").read_text())["method"]
    output = Path("pred_results/result.json")
    output.parent.mkdir(exist_ok=True)
    output.write_text(json.dumps(METHODS[method](params), allow_nan=False)+"\n")


if __name__ == "__main__":
    main()
