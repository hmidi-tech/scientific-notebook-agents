"""Build independently checked numerical tasks from acquired historical notebooks."""

import argparse
import json
import math
import tempfile
from collections import Counter
from decimal import Decimal, localcontext
from fractions import Fraction
from pathlib import Path

from scripts.build_zenodo_task_handoff import FACTORY, ROOT, check_task, encoded, pack, sha, stage_task, write_file

DATA = "benchmark/datasets/input.json"
MARKERS = {"markers": [[1, 2, 5], [2, 3, 3], [4, 0, 2]]}
RECIPES = {
    "frame": (22605, 13, "np.cross(v1, m3 - m1)", MARKERS,
              "Construct a right-handed orthonormal frame from the three markers. Normalize the "
              "vector from marker 1 to 2 as axis 1. Axis 2 is the normalized cross product of "
              "axis 1 and the vector from marker 1 to 3. Axis 3 is axis 1 cross axis 2. Return "
              "three rows in order with integer axis and numeric x, y, z."),
    "coordinates": (
        22605, 20, "np.mean((m1, m2, m3)", MARKERS,
        "Use the centroid as the origin. Construct axis 1 along marker 1 to marker 2, axis 2 "
        "from the cross product of axis 1 with marker 1 to marker 3, and axis 3 from axis 1 "
        "cross axis 2. Normalize each axis. Project each centered marker onto those axes. "
        "Return marker (1-based index), u, v, and w in marker order.",
    ),
    "planar_alignment": (
        22616, 3, "four markers",
        {"before": [[0, 0], [1, 0], [0, 1], [1, 1]], "after": [[0, 0], [0, 1], [-1, 0], [-1, 1]]},
        "Recover the rotation without reflection and translation mapping the before markers "
        "onto the after markers in the plane. Return one row with the four matrix coefficients "
        "r00, r01, r10 and r11, translation_x, translation_y, and the root mean squared "
        "Euclidean distance rmse across all matched markers.",
    ),
    "jerk": (
        22661, 17, "[(xi, 0), (xf, 1), (d, 1)]",
        {"start": 0, "end": 1, "duration": 1, "times": [0, 0.25, 0.5, 0.75, 1]},
        "Solve the quintic trajectory with the specified endpoints and duration and with zero "
        "velocity and acceleration at both endpoints. Evaluate it and its first three time "
        "derivatives. Return time, position, velocity, acceleration and jerk in time order.",
    ),
    "constant_acceleration": (
        22672, 24, "a0 = 4", {"position": 1, "velocity": 2, "acceleration": 4, "times": [0, 0.5, 1, 1.5, 2]},
        "Reconstruct the constant-acceleration motion at the supplied times. Return time, "
        "position, velocity and acceleration in time order.",
    ),
    "curvature": (
        22650, 29, "9.81", {
            "horizontal_speed": 10, "initial_vertical_speed": 50, "gravity": 9.81, "times": [0, 2, 5, 8, 10],
        },
        "Compute the Frenet tangent and unsigned curvature of the notebook's planar curve at "
        "the given times. The horizontal velocity is constant, and the vertical acceleration is "
        "minus gravity. Return time, speed, tangent_x, tangent_y and curvature in time order.",
    ),
    "posterior": (
        22671, 8, "0.09016", {"priors": [0.001, 0.09016], "true_positive": 0.99, "false_positive": 0.01},
        "For both prior probabilities in the notebook's illustrative Bayesian example, compute "
        "the marginal probability of a positive signal and the posterior probability conditional "
        "on a positive signal. Return prior, positive_probability and posterior in the input order.",
    ),
}
ADDITIONAL_RECIPES = {
    "triangle": (22599, 13, "for x",
                 {"base": 12, "apex_x": 3, "height": 6},
                 "A uniform triangular plate has vertices (0,0), (base,0), and (apex_x,height). "
                 "Calculate its centroid and area. Return one object with x, y, and area."),
    "normalized_signal": (
        22588, 5, "y = [5,", {"samples": [5, 4, 10, 8, 1, 10, 2, 7, 1, 3],
                               "percent": [0, 25, 50, 75, 100]},
        "Resample the notebook's illustrative profile onto the requested percentages of the cycle. "
        "The original samples are equally spaced from 0 through 100 percent. Use piecewise "
        "linear interpolation. Return percent and amplitude in input percentage order.",
    ),
    "projectile_angle": (
        22670, 20, "def angle(", {"height": 2, "gravity": 9.8, "speeds": [5, 10, 25]},
        "For each positive launch speed, find the angle above horizontal that maximizes horizontal "
        "range from the given height, under constant downward gravity and no drag. "
        "Return speed and angle_deg in speed order.",
    ),
    "periodic_position": (
        23439, 3, "new_pos = new_pos % box_length",
        {"length": 10, "dt": 0.5, "states": [[9, 4, 0], [1, -4, 0], [2, 0, 8], [1, 40, 0]]},
        "Advance each particle in one dimension for dt using constant acceleration. Each input "
        "state is [position, velocity, acceleration]. Report the zero-based particle index, "
        "wrapped position in [0, length), and signed wraps, the number of box lengths subtracted.",
    ),
    "bond_energy": (
        23440, 1, "def bonded(", {"k": 8, "equilibrium": 1.5, "lengths": [1, 1.5, 1.75, 2]},
        "Evaluate the harmonic bond potential with force constant k and its signed restoring "
        "force (negative derivative with respect to length). Use zero energy at equilibrium. "
        "Return length, energy, and force in input order.",
    ),
    "electrostatic_energy": (
        23442, 1, "def coulomb_energy(",
        {"constant": 14.3996, "q1": 1, "q2": -1, "distances": [3, 4, 5]},
        "Compute the Coulomb potential energy in eV for charges in elementary-charge units "
        "separated by each distance in angstroms. Use the given Coulomb conversion constant "
        "in eV angstrom. Return distance and energy in input order.",
    ),
    "buckingham": (
        23443, 3, "def buckingham_energy(",
        {"a": 10549.313, "b": 3.66, "c": 63.670, "distances": [3, 4, 5]},
        "Evaluate the Buckingham potential A exp(-B r) - C/r^6 at each distance r. Parameters "
        "use eV and angstroms. Return distance and energy in input order.",
    ),
    "cutoff_force": (
        23438, 3, "if r < cutoff:",
        {"epsilon": 0.0103, "sigma": 3.4, "cutoff": 15, "distances": [3.4, 4, 10, 15, 16]},
        "Evaluate the signed radial Lennard-Jones force in eV per angstrom, defined as the "
        "negative derivative of 4 epsilon ((sigma/r)^12 - (sigma/r)^6). Set the force "
        "to zero for r at or beyond cutoff. Return distance and force in input order.",
    ),
}


def additional_oracle(method, data):
    if method == "triangle":
        return [{"x": 5.0, "y": 2.0, "area": 36.0}]
    if method == "normalized_signal":
        return [{"percent": p, "amplitude": y} for p, y in zip(
            data["percent"], [5.0, 9.5, 5.5, 5.75, 3.0], strict=True,
        )]
    if method == "projectile_angle":
        return [{"speed": speed, "angle_deg": math.degrees(math.asin(
            speed / math.sqrt(2 * speed**2 + 2 * data["gravity"] * data["height"])
        ))} for speed in data["speeds"]]
    if method == "periodic_position":
        return [{"particle": i, "position": x, "wraps": n} for i, (x, n) in enumerate(
            [(1.0, 1), (9.0, -1), (3.0, 0), (1.0, 2)],
        )]
    if method == "bond_energy":
        return [{"length": r, "energy": e, "force": f} for r, (e, f) in zip(
            data["lengths"], [(1.0, 4.0), (0.0, 0.0), (0.25, -2.0), (1.0, -4.0)], strict=True,
        )]
    with localcontext() as context:
        context.prec = 45
        def dec(key):
            return Decimal(str(data[key]))

        result = []
        for r in data["distances"]:
            d = Decimal(str(r))
            if method == "buckingham":
                value = dec("a") / (dec("b") * d).exp() - dec("c") / d**6
            elif method == "cutoff_force":
                value = (48 * dec("epsilon") * dec("sigma")**12 / d**13
                         - 24 * dec("epsilon") * dec("sigma")**6 / d**7
                         if d < dec("cutoff") else Decimal(0))
            elif method == "electrostatic_energy":
                value = -dec("constant") / d
            else:
                raise ValueError(f"Unknown additional recipe: {method}")
            result.append({"distance": r, "force" if method == "cutoff_force" else "energy": float(value)})
        return result


def odds_receipt(data):
    true_positive = Fraction(str(data["true_positive"]))
    false_positive = Fraction(str(data["false_positive"]))
    rows = []
    for p in data["priors"]:
        prior = Fraction(str(p))
        posterior_odds = prior / (1 - prior) * true_positive / false_positive
        rows.append({"prior": p, "positive_probability": float(
            false_positive + (true_positive - false_positive) * prior
        ), "posterior": float(posterior_odds / (1 + posterior_odds))})
    return rows


def oracle(method, data):
    if method == "posterior":
        return odds_receipt(data)
    if method == "planar_alignment":
        return [{"r00": 0.0, "r01": -1.0, "r10": 1.0, "r11": 0.0,
                 "translation_x": 0.0, "translation_y": 0.0, "rmse": 0.0}]
    if method in {"frame", "coordinates"}:
        # Integer direction vectors independently reduced by hand from the archived markers.
        directions = [[1, 1, -2], [-7, -3, -5], [-11, 19, 4]]
        norms = [math.sqrt(sum(value ** 2 for value in direction)) for direction in directions]
        if method == "frame":
            return [dict(axis=i, **{k: v / norm for k, v in zip("xyz", direction, strict=True)})
                    for i, (direction, norm) in enumerate(zip(directions, norms, strict=True), 1)]
        triple_center = [7, 5, 10]
        return [{"marker": index, **{axis: sum((3 * c - total) * coef
                                               for c, total, coef in zip(marker, triple_center, direction, strict=True))
                                     / (3 * norm)
                                     for axis, direction, norm in zip("uvw", directions, norms, strict=True)}}
                for index, marker in enumerate(data["markers"], 1)]
    if method == "constant_acceleration":
        return [{"time": t, "position": 1.0 + 2.0 * t + 2.0 * t ** 2,
                 "velocity": 2.0 + 4.0 * t, "acceleration": 4.0} for t in data["times"]]
    if method == "curvature":
        return [{"time": t, "speed": math.sqrt(100 + (50 - 9.81*t)**2),
                 "tangent_x": 1 / math.sqrt(1 + (5 - 0.981*t)**2),
                 "tangent_y": (5 - 0.981*t) / math.sqrt(1 + (5 - 0.981*t)**2),
                 "curvature": 0.0981 / (1 + (5 - 0.981*t)**2)**1.5}
                for t in data["times"]]
    return [{"time": t, "position": float(t**3 * (10 + t*(-15 + 6*t))),
             "velocity": float(30 * (t * (1 - t)) ** 2),
             "acceleration": float(60 * t * (1-t) * (1-2*t)),
             "jerk": float(60 * (1-6*t*(1-t)))} for t in data["times"]]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--additional", action="store_true")
    args = parser.parse_args()
    out = args.output.resolve()
    if ROOT not in out.parents or out.exists():
        parser.error("Use a new output directory within the project")
    sources = {}
    for receipt in (ROOT / ".local").glob("diverse-sources-*/acquisition-receipt.json"):
        sources.update({row["notebook_id"]: (receipt.parent, row) for row in json.loads(receipt.read_text())
                        if row["status"] == "ACQUIRED_FOR_REVIEW"
                        and row["repository"] in {"demotu/BMC", "pythoninchemistry/sim_and_scat"}})
    license_text = (ROOT / "experiments/track_b_notebook_22652/LICENSE-BMC.txt").read_text()
    worker = (FACTORY / "verification_worker.py").read_text()
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        work = Path(tmp)
        accepted, unresolved = [], []
        recipes = ADDITIONAL_RECIPES if args.additional else RECIPES
        for method, (source, index, required, data, instruction) in recipes.items():
            directory, receipt = sources[source]
            notebook = (directory / f"{source}.ipynb").read_bytes()
            assert sha(notebook) == receipt["sha256"]
            cell = "".join(json.loads(notebook)["cells"][index]["source"])
            assert required in cell, (source, index)
            expected = additional_oracle(method, data) if args.additional else oracle(method, data)
            source_license, terms, notice = "CC-BY-4.0", "https://creativecommons.org/licenses/by/4.0/", license_text
            if receipt["repository"] == "pythoninchemistry/sim_and_scat":
                revision = "103bf61297d58378eaa23496163ececb89e019f4"
                path = ROOT / "data/raw/track-b-failure-campaign/licenses/pythoninchemistry/sim_and_scat"
                notice_bytes = (path / revision / "LICENSE").read_bytes()
                if (receipt["source_commit"] != revision or
                        sha(notice_bytes) != "6bbda9d2e8e339e9ef31556f437fbc95ef2d1ed3679618f63f0142f95c9b3705"):
                    raise ValueError("The pinned source license failed verification")
                source_license = "MIT"
                terms = f"https://raw.githubusercontent.com/pythoninchemistry/sim_and_scat/{revision}/LICENSE"
                notice = notice_bytes.decode()
            input_bytes = encoded(data)
            task = {
                "id": f"task_zenodo_{source}_{method}", "data_path": DATA, "oracle": expected,
                "instruction": instruction + "\n\nRead benchmark/datasets/input.json and save "
                "the result as a JSON array in pred_results/result.json.\n",
                "preview": "The input gives the numerical parameters of the notebook example.\n",
                "files": {DATA: input_bytes, "computation.json": encoded({"method": method}),
                          "gold_program.py": (FACTORY / "mechanics_examples_reference.py").read_text(),
                          "eval_script.py": (FACTORY / "evaluator.py").read_text(),
                          "gold_results/result.json": encoded(expected)},
                "provenance": {
                    "source_notebook_id": source, "source_url": receipt["pinned_url"],
                    "source_cell": index, "notebook_sha256": receipt["sha256"],
                    "source_cell_sha256": sha(cell.encode()), "source_code_notices": {"LICENSE": notice},
                    "source_code_terms": source_license, "source_code_terms_url": terms,
                    "input": {"license": source_license, "terms_url": terms,
                              "sha256": sha(input_bytes), "url": receipt["pinned_url"],
                              "evidence_type": "SYNTHETIC_NOTEBOOK_EXAMPLE_PARAMETERS"},
                    "task_fingerprint": sha(encoded({"method": method, "parameters": data})),
                },
            }
            evidence = check_task(task, worker)
            print(task["id"], evidence["status"], flush=True)
            if evidence["status"] == "REFERENCE_AND_EVALUATOR_VALIDATED":
                accepted.append(stage_task(task, work, evidence))
            else:
                unresolved.append({"task_id": task["id"], **evidence})
        delivery = work / "delivery"
        delivery.mkdir()
        write_file(work / "solver", "README.md", "# Historical scientific notebook solver inputs\n")
        write_file(work / "solver", "ATTRIBUTION.json",
                   encoded({row["task_id"]: row["dataset"] for row in accepted}))
        pack(work / "solver", delivery / "sio-solver-inputs.zip", accepted, blinded=True)
        pack(work / "curator", delivery / "curator-tasks.zip", accepted)
        write_file(delivery, "verification-report.json", encoded({
            "tasks": accepted, "unresolved": unresolved, "verified_tasks": len(accepted),
            "by_source": dict(Counter(row["source_notebook_id"] for row in accepted))}))
        delivery.rename(out)


if __name__ == "__main__":
    main()
