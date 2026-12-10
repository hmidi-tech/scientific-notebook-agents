"""Build independently verified additions for the strict diversity union."""

import argparse
import json
import math
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from zipfile import ZipFile

from scripts.build_zenodo_task_handoff import (
    ARCHIVE, FACTORY, ROOT, check_bytes, check_task, encoded, pack, sha, stage_task, write_file,
)

DATA_PATH = "benchmark/datasets/model.json"
CELLS = [[0, 1, 0, 1], [-1, 0.5, 0.25, 1.5], [0.2, 0.6, -0.5, 0]]
RECIPES = {
    "rectified_stereo_triangulation": (
        22676, 5, "dlt_reconstruct",
        {"focal": 800, "baseline": 0.2, "cx": 320, "cy": 240,
         "observations": [[400,280,360], [300,200,280], [320,240,240]]},
        "Recover metric 3D points from a calibrated rectified stereo pair. Both cameras share focal "
        "length and principal point. The right camera center is baseline meters along the positive "
        "left-camera X axis and the camera axes are parallel. Each observation is [left_x,left_y,right_x] "
        "in pixels. Return point (zero-based), x, y, and z in the left-camera axes, in observation order.",
        [{"point": 0, "x": .4, "y": .2, "z": 4.0},
         {"point": 1, "x": -.2, "y": -.4, "z": 8.0}, {"point": 2, "x": 0.0, "y": 0.0, "z": 2.0}],
    ),
    "two_sided_cusum_reset": (
        22638, 5, "detect_cusum",
        {"signal": [0,3,3,0,-3,-4,2,3,4,0], "center": 0, "drift": 1, "threshold": 4},
        "Run a two-sided CUSUM on observations relative to center. Starting from zero, add residual "
        "minus drift to the upward accumulator and negative residual minus drift to the downward "
        "one, flooring each at zero. When either reaches or exceeds threshold, log index (zero-based) "
        "and direction (up or down, up if tied), then reset both. Return only alarm rows in time order.",
        [{"index": 2, "direction": "up"}, {"index": 5, "direction": "down"}, {"index": 8, "direction": "up"}],
    ),
    "composite_parallel_axis_inertia": (
        22606, 23, "Icmll",
        {"segments": [{"mass": 2, "center": 1, "inertia": .25},
                      {"mass": 3, "center": 3, "inertia": .5}], "pivot": 0},
        "Treat the segments as a rigid assembly with collinear centers. The given inertia of each "
        "segment is about its own centroid, around an axis perpendicular to the line of centers. "
        "Return one row with center, centroidal_inertia, and pivot_inertia about parallel axes.",
        [{"center": 2.2, "centroidal_inertia": 5.55, "pivot_inertia": 29.75}],
    ),
    "quadratic_drag_apex": (
        22628, 27, "rho*cd*A*v",
        {"mass": 1, "drag": 1, "gravity": 4, "speeds": [0,2,4]},
        "For each upward launch speed, compute time to apex and vertical height gained under "
        "acceleration -gravity-(drag/mass)*v^2 during ascent. Return speed, apex_time, and "
        "height_gain in the supplied speed order, using SI units.",
        [{"speed": v, "apex_time": math.atan2(v, 2)/2, "height_gain": math.log1p(v*v/4)/2}
         for v in (0,2,4)],
    ),
    "free_spring_normal_modes": (
        22618, 24, "k = 30",
        {"mass1": 2, "mass2": 3, "spring": 30},
        "Two free masses are coupled solely by one linear spring. Compute the two normal-mode "
        "angular frequencies and the relative-mode displacement amplitudes. Normalize the "
        "relative mode so mass1's amplitude minus mass2's is one and its center-of-mass amplitude "
        "is zero. Return translation_omega, relative_omega, relative_amplitude1, relative_amplitude2.",
        [{"translation_omega": 0.0, "relative_omega": 5.0,
          "relative_amplitude1": 0.6, "relative_amplitude2": -0.4}],
    ),
    "finite_volume_face_flux": (
        20524, 36, "Qx = np.cos(Y)",
        {"cells": CELLS},
        "For each rectangular cell [left,right,bottom,top], compute exact net outward flux of the "
        "vector field (cos(y)-cos(x), sin(y)-sin(x)) by integrating over its faces. Return cell "
        "(zero-based), net_flux and mean_divergence (flux divided by area), in cell order.",
        [{"cell": i, "net_flux": a+b, "mean_divergence": (a+b)/((right-left)*(top-bottom))}
         for i, (left,right,bottom,top) in enumerate(CELLS)
         for a,b in [((math.cos(left)-math.cos(right))*(top-bottom),
                      (math.sin(top)-math.sin(bottom))*(right-left))]],
    ),
}


def acquired_source(notebook_id, receipts):
    directory, row = receipts[notebook_id]
    data = (directory / f"{notebook_id}.ipynb").read_bytes()
    if sha(data) != row["sha256"]:
        raise ValueError("Acquired notebook checksum mismatch")
    return data, row["pinned_url"], row["archived_repository_license"], row["notebook_path"]


def tasks(reference, evaluator, recipes=RECIPES):
    receipts = {}
    for path in (ROOT / ".local").glob("diverse-sources-*/acquisition-receipt.json"):
        receipts.update({r["notebook_id"]: (path.parent,r) for r in json.loads(path.read_text())
                         if r["status"] == "ACQUIRED_FOR_REVIEW" and r["repository"] == "demotu/BMC"})
    with ZipFile(ARCHIVE) as archive:
        inventory = {r["notebook_id"]:r for r in json.loads(archive.read("manifest.json"))["notebooks"]}
        for method, (identifier, index, required, params, question, expected) in recipes.items():
            if identifier in inventory:
                row = inventory[identifier]
                data = check_bytes(archive, row["path"], row["sha256"])
                path = row["source_path"]
                repo, revision = row["source_repository"], row["source_revision"]
                url = f"https://github.com/{repo}/blob/{revision}/{path}"
                cell = next(c["source"] for c in json.loads(data)["cells"] if c["id"] == f"archived-{index}")
                prefix = f"code-licenses/{repo}/{revision}/"
                notices = {Path(name).name: archive.read(name).decode() for name in archive.namelist()
                           if name.startswith(prefix)}
                if not notices:
                    raise ValueError("Missing pinned source license")
            else:
                data, url, terms, path = acquired_source(identifier, receipts)
                if terms != "cc-by-4.0":
                    raise ValueError("Acquired source terms require separate review")
                cell = "".join(json.loads(data)["cells"][index]["source"])
                license_path = ROOT / "experiments/track_b_notebook_22652/LICENSE-BMC.txt"
                notices = {"LICENSE-BMC.txt": license_path.read_text()}
            if required not in cell:
                raise ValueError(f"Task source cell changed: {method}")
            blob = encoded(params)
            digest = sha(blob)
            yield {
                "id": f"task_zenodo_{identifier}_{method}", "data_path": DATA_PATH, "oracle": expected,
                "instruction": question + "\n\nThe numerical cases are SYNTHETIC. Read model.json "
                "and write the exact requested keys in a JSON array to pred_results/result.json.\n",
                "preview": "model.json contains the stated synthetic measurement or model inputs.\n",
                "files": {DATA_PATH: blob, "computation.json": encoded({"method": method}),
                          "gold_program.py": reference, "eval_script.py": evaluator,
                          "gold_results/result.json": encoded(expected)},
                "provenance": {
                    "source_notebook_id": identifier, "source_url": url, "source_path": path,
                    "notebook_sha256": sha(data), "source_cell_sha256": {str(index): sha(cell.encode())},
                    "source_code_notices": notices,
                    "input": {"license": "SYNTHETIC", "evidence_type": "SYNTHETIC_MODEL_CASE", "sha256": digest},
                    "task_fingerprint": sha(encoded({"method": method, "data": digest})),
                },
            }


def validate_models(out, reference_file, recipes):
    reference = (FACTORY / reference_file).read_text()
    evaluator = (FACTORY / "evaluator.py").read_text()
    worker = (FACTORY / "verification_worker.py").read_text()
    candidates = list(tasks(reference, evaluator, recipes))
    with tempfile.TemporaryDirectory(dir=out.parent) as temp, ThreadPoolExecutor(max_workers=4) as pool:
        work = Path(temp)
        accepted, rejected = [], []
        receipts = pool.map(lambda task: check_task(task, worker), candidates)
        for task, receipt in zip(candidates, receipts, strict=True):
            print(task["id"], receipt["status"], flush=True)
            if receipt["status"] == "REFERENCE_AND_EVALUATOR_VALIDATED":
                accepted.append(stage_task(task, work, receipt))
            else:
                rejected.append({"task_id": task["id"], **receipt})
        output = work / "delivery"
        output.mkdir()
        pack(work / "curator", output / "curator-tasks.zip", accepted)
        write_file(output, "verification-report.json", encoded({
            "tasks": accepted, "unresolved": rejected, "verified_tasks": len(accepted),
        }))
        output.rename(out)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    out = parser.parse_args().output.resolve()
    if ROOT not in out.parents or out.exists():
        parser.error("Use a new directory inside the project")
    validate_models(out, "distinct_mechanics_reference.py", RECIPES)


if __name__ == "__main__":
    main()
