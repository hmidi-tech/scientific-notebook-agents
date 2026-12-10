"""Validate separate motion analyses from the archived BMC kinetics notebook."""

import argparse
import csv
import io
import json
import tempfile
from decimal import Decimal
from pathlib import Path
from zipfile import ZipFile

from scripts.build_zenodo_task_handoff import (
    FACTORY, ROOT, check_task, encoded, pack, sha, stage_task, write_file,
)

SOURCE = 22615
ARCHIVE = ROOT / "deliverables/zenodo-notebooks-complete.zip"
DATA_PATH = "benchmark/datasets/motion.csv"
CAMPAIGN = ROOT / "data/raw/track-b-failure-campaign/expansion-inputs"
RECIPES = {
    "pendulum_marker_lengths": (28, "m3 = data", (
        "Check rigidity from the complete marker trajectory. In order m1_m2, m1_m3, m2_m3, "
        "return pair, mean_m (average Euclidean separation), and span_m (maximum minus minimum separation)."
    )),
    "pendulum_lean": (34, "e1 = m2 - m1", (
        "For each retained sample, find the cosine of the angle between the m1-to-m2 vector and the "
        "downward vertical (negative Z axis). Return time_s and cosine."
    )),
    "pendulum_translational_energy": (30, "rcm = m2", (
        "For each retained sample, use marker 2 as the center of mass of a 1 kg pendulum. Estimate "
        "its velocity by the centered difference at one sample on each side, using dt from the "
        "first two timestamps. Return time_s, translational kinetic_j, and gravitational "
        "potential_j relative to Z=0. Use g=9.81 m/s²."
    )),
    "pendulum_pivot_force": (32, "Foz", (
        "For each retained sample, estimate the net contact force on a 1 kg pendulum by applying "
        "Newton's second law to marker 2. Compute acceleration with the second difference at "
        "two samples on either side, divided by (2*dt)^2, where dt is the first timestamp interval. "
        "Gravity acts downward at 9.81 m/s². Return time_s, fx_n, fy_n, and fz_n."
    )),
    "posture_ankle_midpoint": (52, "rcm - (rlA+rrA)/2", (
        "Compute how far the center of gravity is from the ankle midpoint in the horizontal X-Z plane, "
        "and how high the center of gravity is above that midpoint along the Y axis. "
        "Return time_s, horizontal_offset_m, and height_m."
    )),
    "posture_lateral_sway": (52, "e2 = rlA-rrA", (
        "Project the center of gravity onto the horizontal right-to-left ankle line using the X and Z "
        "coordinates. Report the unclipped coordinate as a fraction of segment length, with zero "
        "at the right ankle and one at the left. Return time_s and fraction."
    )),
}


def oracle(content, method):
    reader = csv.reader(io.StringIO(content.decode()))
    next(reader)
    rows = [tuple(map(Decimal, row)) for row in reader]
    if method == "pendulum_marker_lengths":
        result = []
        for left, right in ((1, 2), (1, 3), (2, 3)):
            lengths = [sum((r[3*left-2+d] - r[3*right-2+d])**2 for d in range(3)).sqrt()
                       for r in rows]
            result.append({"pair": f"m{left}_m{right}", "mean_m": float(sum(lengths)/len(lengths)),
                           "span_m": float(max(lengths) - min(lengths))})
        return result
    dt = rows[1][0] - rows[0][0]
    gravity = Decimal("9.81")
    result = []
    indices = range(2, len(rows)-2) if method.startswith("pendulum") else range(0, len(rows), 100)
    for i in indices:
        t, x, y, z, u, v, w, a, b, c = rows[i]
        row = {"time_s": float(t)}
        if method == "pendulum_lean":
            row["cosine"] = float((z-w) / ((u-x)**2 + (v-y)**2 + (w-z)**2).sqrt())
        elif method == "pendulum_translational_energy":
            squared_steps = sum((hi-lo)**2 for lo, hi in zip(rows[i-1][4:7], rows[i+1][4:7], strict=True))
            row.update(kinetic_j=float(squared_steps / (8*dt**2)), potential_j=float(gravity*w))
        elif method == "pendulum_pivot_force":
            fx, fy, fz = ((rows[i-2][j] + rows[i+2][j] - 2*rows[i][j]) / (4*dt**2)
                          for j in (4, 5, 6))
            row.update(fx_n=float(fx), fy_n=float(fy), fz_n=float(fz+gravity))
        elif method == "posture_ankle_midpoint":
            row.update(horizontal_offset_m=float(((2*x-u-a)**2 + (2*z-w-c)**2).sqrt()/2),
                       height_m=float(y-(v+b)/2))
        elif method == "posture_lateral_sway":
            row["fraction"] = float(((a-u)*(x-u) + (c-w)*(z-w)) / ((a-u)**2 + (c-w)**2))
        else:
            raise ValueError(f"Unknown kinetics method: {method}")
        result.append(row)
    return result


def build_task(method, recipe, source, notebook, receipts, notice):
    cell_index, required, question = recipe
    pendulum = method.startswith("pendulum")
    filename = "3dPendulum.txt" if pendulum else "postureData.txt"
    receipt = receipts[f"bmc/{filename}"]
    content = (CAMPAIGN / "bmc" / filename).read_bytes()
    digest = sha(content)
    if digest != receipt["sha256"] or digest != source["input_sha256"][f"data/bmc/{filename}"]:
        raise ValueError("Archived measurement hash mismatch")
    cells = {row["id"]: row["source"] for row in notebook["cells"]}
    if required not in cells[f"archived-{cell_index}"]:
        raise ValueError("Archived computation cell differs from the specification")
    points = (" Retain all rows except the first two and last two." if pendulum else
              " Retain rows at zero-based indices 0, 100, 200, and so on.")
    if method == "pendulum_marker_lengths":
        points = ""
    expected = oracle(content, method)
    code_terms = f"https://github.com/demotu/BMC/blob/{source['source_revision']}/LICENSE.txt"
    return {
        "id": f"task_zenodo_{SOURCE}_{method}", "data_path": DATA_PATH, "oracle": expected,
        "instruction": question + points + "\n\nRead motion.csv using its column headings. "
        "Rows are chronological and use meters and seconds. Write a JSON array in "
        "pred_results/result.json. Preserve the specified order and return exactly the requested keys.\n",
        "preview": "CSV columns: " + content.splitlines()[0].decode() + "\n",
        "files": {DATA_PATH: content, "computation.json": encoded({"method": method}),
                  "gold_program.py": (FACTORY / "kinetics_reference.py").read_text(),
                  "eval_script.py": (FACTORY / "evaluator.py").read_text(),
                  "gold_results/result.json": encoded(expected)},
        "provenance": {
            "source_notebook_id": SOURCE, "notebook_sha256": source["sha256"],
            "source_url": f"https://github.com/demotu/BMC/blob/{source['source_revision']}/{source['source_path']}",
            "source_path": source["source_path"], "source_cell": cell_index,
            "source_cell_sha256": sha(cells[f"archived-{cell_index}"].encode()),
            "source_code_terms": "CC-BY-4.0", "source_code_terms_url": code_terms,
            "source_code_notices": {"LICENSE.txt": notice},
            "input": {
                **receipt, "license": "CC-BY-4.0" if pendulum else "CC0-1.0",
                "terms_url": code_terms if pendulum else "https://pmc.ncbi.nlm.nih.gov/articles/PMC5534162/",
                "attribution": "Marcos Duarte and Renato Naville Watanabe" if pendulum else "Santos et al. (2017)",
            },
            "task_fingerprint": sha(encoded({"method": method, "input_sha256": digest})),
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    output = parser.parse_args().output.resolve()
    if ROOT not in output.parents or output.exists():
        parser.error("Use a new output directory within the project")
    with ZipFile(ARCHIVE) as archive:
        manifest = json.loads(archive.read("manifest.json"))["notebooks"]
        source = next(row for row in manifest if row["notebook_id"] == SOURCE)
        original = archive.read(source["path"])
        if sha(original) != source["sha256"]:
            raise ValueError("Notebook hash mismatch")
        notebook = json.loads(original)
        prefix = f"code-licenses/demotu/BMC/{source['source_revision']}/"
        notice = archive.read(prefix + "LICENSE.txt").decode()
    receipts = json.loads((CAMPAIGN / "inputs.json").read_text())
    worker = (FACTORY / "verification_worker.py").read_text()
    with tempfile.TemporaryDirectory(dir=output.parent) as temp:
        work = Path(temp)
        accepted, rejected = [], []
        for method, recipe in RECIPES.items():
            task = build_task(method, recipe, source, notebook, receipts, notice)
            evidence = check_task(task, worker)
            print(task["id"], evidence["status"], flush=True)
            if evidence["status"] == "REFERENCE_AND_EVALUATOR_VALIDATED":
                accepted.append(stage_task(task, work, evidence))
            else:
                rejected.append({"task_id": task["id"], **evidence})
        delivery = work / "delivery"
        delivery.mkdir()
        pack(work / "curator", delivery / "curator-tasks.zip", accepted)
        write_file(delivery, "verification-report.json", encoded({
            "verified_tasks": len(accepted), "tasks": accepted, "unresolved": rejected,
        }))
        delivery.rename(output)


if __name__ == "__main__":
    main()
