"""Build the two independently checked mechanics tasks from notebook 22652."""

import argparse
import json
import math
import tempfile
from pathlib import Path

from scripts.build_zenodo_task_handoff import FACTORY, ROOT, check_task, encoded, pack, sha, stage_task, write_file

PILOT = ROOT / "experiments/track_b_notebook_22652"
DATA = "benchmark/datasets/motion.json"
MOTIONS = {
    "velocity": {"duration": 13, "omega0": math.pi / 10, "alpha": 0,
                 "center_v0": [0.7, 0.5], "center_a": [0, 0], "cell": 17},
    "acceleration": {"duration": 20, "omega0": math.pi / 100, "alpha": math.pi / 150,
                     "center_v0": [0, 0], "center_a": [0.01, 0.05], "cell": 19},
}


def expected_results(spec):
    results = []
    for frame in spec["frames"]:
        t = frame * (spec["duration"] / (spec["frame_count"] - 1))
        theta = spec["omega0"] * t + 0.5 * spec["alpha"] * t * t
        omega = spec["omega0"] + t * spec["alpha"]
        u = spec["a"] * math.cos(spec["marker_angle"])
        v = spec["b"] * math.sin(spec["marker_angle"])
        x = u * math.cos(theta) - v * math.sin(theta)
        y = u * math.sin(theta) + v * math.cos(theta)
        vx, vy = spec["center_v0"]
        ax, ay = spec["center_a"]
        row = {"frame": frame, "time_s": t, "x": x + vx * t + 0.5 * ax * t * t,
               "y": y + vy * t + 0.5 * ay * t * t}
        if spec["quantity"] == "velocity":
            row.update(vx=vx + ax * t - omega * y, vy=vy + ay * t + omega * x)
        else:
            row.update(ax=ax - spec["alpha"] * y - omega * omega * x,
                       ay=ay + spec["alpha"] * x - omega * omega * y)
        results.append(row)
    return results


def build_task(quantity, motion, notebook, protocol):
    spec = {"a": 2, "b": 6, "marker_angle": 2 * math.pi * 75 / 99, "frame_count": 40,
            "frames": [0, 13, 39], "quantity": quantity,
            **{key: value for key, value in motion.items() if key != "cell"}}
    data = encoded(spec)
    rows = expected_results(spec)
    if quantity == "velocity":
        for row, prior in zip(rows, protocol["reference"], strict=True):
            actual = [row["x"], row["y"], row["vx"], row["vy"]]
            if not all(math.isclose(a, b, abs_tol=1e-12) for a, b in
                       zip(actual, prior["position"] + prior["velocity"], strict=True)):
                raise ValueError("Calculation differs from the prior notebook replay")
    derivative = "vx and vy in m/s" if quantity == "velocity" else "ax and ay in m/s²"
    return {
        "id": f"task_zenodo_22652_rigid_body_marker_{quantity}",
        "data_path": DATA,
        "instruction": (
            f"Compute the position and {quantity} of a marker on a moving planar rigid body.\n\n"
            "Read motion.json. The marker starts at (a*cos(marker_angle), b*sin(marker_angle)) "
            "relative to the center, with initial orientation zero. The body rotates positively "
            "counterclockwise. omega0 is its initial angular velocity and alpha is its constant "
            "angular acceleration. The center starts at the origin and translates with initial "
            "velocity center_v0 and constant acceleration center_a. Evaluate the requested frame "
            "indices on an evenly spaced time grid from zero through duration, inclusive.\n\n"
            f"Write pred_results/result.json as an array ordered by frame. Each object must contain "
            f"integer frame, time_s in seconds, x and y in meters, and {derivative}.\n"
        ),
        "preview": "motion.json gives the ellipse, frame grid, and translation and rotation parameters.\n",
        "files": {DATA: data, "gold_program.py": (FACTORY / "rigid_body_reference.py").read_text(),
                  "eval_script.py": (FACTORY / "evaluator.py").read_text(),
                  "gold_results/result.json": encoded(rows)},
        "oracle": rows,
        "provenance": {
            "source_notebook_id": 22652, "source_url": protocol["source_url"],
            "source_cell": motion["cell"], "notebook_sha256": protocol["notebook_sha256"],
            "repaired_notebook_sha256": sha(notebook),
            "source_code_terms": "CC-BY-4.0",
            "input": {"license": "CC-BY-4.0", "terms_url": protocol["license_url"],
                      "sha256": sha(data), "representation": "Parameters from the notebook"},
            "task_fingerprint": sha(b"rigid-body-marker-v1\0" + data),
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    if ROOT not in output.parents or output.exists():
        parser.error("Use a new output directory within the project")
    protocol = json.loads((PILOT / "protocol.json").read_text())
    notebook = (PILOT / "KinematicsOfRigidBody.repaired.ipynb").read_bytes()
    worker = (FACTORY / "verification_worker.py").read_text()
    with tempfile.TemporaryDirectory(dir=output.parent) as temp:
        work = Path(temp)
        accepted = []
        for quantity, motion in MOTIONS.items():
            task = build_task(quantity, motion, notebook, protocol)
            evidence = check_task(task, worker)
            if evidence["status"] != "REFERENCE_AND_EVALUATOR_VALIDATED":
                raise RuntimeError(f"{task['id']}: {evidence}")
            accepted.append(stage_task(task, work, evidence))
            print(task["id"], evidence["status"], flush=True)
        deliver = work / "delivery"
        deliver.mkdir()
        write_file(work / "solver", "README.md", "# Rigid-body mechanics solver inputs\n")
        write_file(work / "solver", "ATTRIBUTION.json",
                   encoded({row["task_id"]: row["dataset"] for row in accepted}))
        pack(work / "solver", deliver / "sio-solver-inputs.zip", accepted, blinded=True)
        pack(work / "curator", deliver / "curator-tasks.zip", accepted)
        write_file(deliver, "verification-report.json", encoded({
            "verified_tasks": len(accepted), "tasks": accepted, "unresolved": [],
            "notebook_task_counts": {22652: {"previous": 0, "new": len(accepted), "total": len(accepted)}},
        }))
        deliver.rename(output)


if __name__ == "__main__":
    main()
