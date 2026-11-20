"""Replay the baseline, numeric recovery, and repair of notebook 22652."""

import argparse
import ast
import hashlib
import json
import math
import subprocess
import uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPAIRED = HERE / "KinematicsOfRigidBody.repaired.ipynb"
BASELINE_IMAGE = "sna-track-b-22652:baseline"
REPAIRED_IMAGE = "sna-track-b-22652:repaired"
REPAIRED_SHA256 = "ff663ded366cfe9317b0a1cd5bfd78656615655c52f68b389dc8a2aef12b10be"
OPTIONS = (
    "--pull=never",
    "--platform=linux/arm64",
    "--network=none",
    "--read-only",
    "--cap-drop=ALL",
    "--security-opt=no-new-privileges",
    "--pids-limit=96",
    "--memory=768m",
    "--cpus=1",
    "--user=65534:65534",
    "--tmpfs=/tmp:rw,noexec,nosuid,nodev,mode=1777,size=64m",
    "--env=HOME=/tmp",
    "--env=MPLCONFIGDIR=/tmp/matplotlib",
    "--env=JUPYTER_RUNTIME_DIR=/tmp/jupyter",
    "--env=OPENBLAS_NUM_THREADS=1",
)


def checked_notebook(path, expected_hash):
    content = path.read_bytes()
    if hashlib.sha256(content).hexdigest() != expected_hash:
        raise ValueError(f"Notebook SHA-256 does not match: {path}")
    return json.loads(content)


def extract_numeric_source(notebook, protocol):
    text = "".join(notebook["cells"][protocol["target_cells"][0]]["source"])
    module = ast.parse(text)
    initial = module.body[:3]
    animate = next(
        node for node in module.body if isinstance(node, ast.FunctionDef) and node.name == "run"
    )
    assignments = {
        node.targets[0].id: node
        for node in animate.body
        if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name)
    }
    extracted = (
        "import numpy as np\n"
        + "\n".join(ast.get_source_segment(text, node) for node in initial)
        + "\n\ndef recover_frame(i):\n"
        + "\n".join(
            "    " + ast.get_source_segment(text, assignments[name])
            for name in protocol["selected_statements"]
        )
        + "\n    return {'frame': i, 'time_s': float(t[i]), "
        "'position': BRotTr[:2, element].tolist(), 'velocity': Vp[:, 0].tolist()}\n"
    )
    if hashlib.sha256(extracted.encode()).hexdigest() != protocol["recovery_source_sha256"]:
        raise ValueError("Extracted numeric source differs from the recorded pilot")
    return extracted


def compare(observed, reference, atol, rtol):
    errors = []
    if len(observed) != len(reference):
        raise ValueError("Unexpected frame count")
    for actual, expected in zip(observed, reference):
        if set(actual) != set(expected) or actual["frame"] != expected["frame"]:
            raise ValueError("Unexpected result schema or frame order")
        for key in ("position", "velocity"):
            if not isinstance(actual[key], list) or len(actual[key]) != 2:
                raise ValueError(f"Unexpected {key} shape")
        values = [actual["time_s"], *actual["position"], *actual["velocity"]]
        targets = [expected["time_s"], *expected["position"], *expected["velocity"]]
        for value, target in zip(values, targets):
            if type(value) not in (int, float) or not math.isfinite(value):
                raise ValueError("Unexpected numeric value")
            errors.append((abs(value - target), atol + rtol * abs(target)))
    return {
        "passed": bool(errors) and all(error <= limit for error, limit in errors),
        "compared_values": len(errors),
        "max_absolute_error": max((error for error, _ in errors), default=None),
    }


def reference_frame(index):
    time_s = 13 * index / 39
    angle = math.pi * time_s / 10
    body_angle = 2 * math.pi * 75 / 99
    body_x, body_y = 2 * math.cos(body_angle), 6 * math.sin(body_angle)
    rotated_x = body_x * math.cos(angle) - body_y * math.sin(angle)
    rotated_y = body_x * math.sin(angle) + body_y * math.cos(angle)
    return {
        "frame": index,
        "time_s": time_s,
        "position": [0.7 * time_s + rotated_x, 0.5 * time_s + rotated_y],
        "velocity": [0.7 - (math.pi / 10) * rotated_y, 0.5 + (math.pi / 10) * rotated_x],
    }


def docker(*args, payload=None, timeout=20):
    result = subprocess.run(
        ["docker", *args], input=payload, capture_output=True, text=True, timeout=timeout
    )
    if result.returncode:
        raise RuntimeError(f"Docker {args[0]} failed: {result.stderr.strip()}")
    return result.stdout


def run_case(image, payload):
    label = uuid.uuid4().hex
    worker = (HERE / "worker.py").read_text(encoding="utf-8")
    container = docker(
        "create", "--interactive", "--label", f"sna.track-b.run={label}",
        *OPTIONS, image, "python", "-I", "-B", "-c", worker,
    ).strip()
    configuration = json.loads(docker("container", "inspect", container))[0]
    if configuration["Config"]["Labels"]["sna.track-b.run"] != label:
        raise RuntimeError("Docker container did not retain the experiment label")
    try:
        host = configuration["HostConfig"]
        if host["NetworkMode"] != "none" or not host["ReadonlyRootfs"] or configuration["Mounts"]:
            raise RuntimeError("Docker did not enforce the requested isolation")
        return json.loads(
            docker(
                "start", "--attach", "--interactive", container,
                payload=json.dumps(payload), timeout=110,
            )
        )
    finally:
        docker("container", "rm", "--force", container)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("original_notebook", type=Path, help="Pinned upstream notebook")
    args = parser.parse_args()
    protocol = json.loads((HERE / "protocol.json").read_text(encoding="utf-8"))
    original = checked_notebook(args.original_notebook, protocol["notebook_sha256"])
    repaired = checked_notebook(REPAIRED, REPAIRED_SHA256)
    reference, atol, rtol = protocol["reference"], protocol["atol"], protocol["rtol"]
    if not compare([reference_frame(frame) for frame in protocol["frames"]], reference, atol, rtol)[
        "passed"
    ]:
        raise ValueError("The analytical reference differs from the frozen reference")
    baseline = run_case(
        BASELINE_IMAGE, {"mode": "notebook", "notebook": original, "probe_indices": []}
    )
    numeric_payload = {
        "mode": "numeric", "source": extract_numeric_source(original, protocol),
        "frames": protocol["frames"],
    }
    reruns = [run_case(BASELINE_IMAGE, numeric_payload) for _ in range(protocol["repeat_count"])]
    numeric_checks = [compare(run["values"], reference, atol, rtol) for run in reruns]
    wrong = json.loads(json.dumps(reference))
    wrong[0]["position"][0] += 0.01
    negative = compare(wrong, reference, atol, rtol)
    repair = run_case(
        REPAIRED_IMAGE, {"mode": "notebook", "notebook": repaired, "probe_indices": [17, 19]}
    )
    historical_error = {"error_type": "ModuleNotFoundError", "message": "No module named 'ipympl'"}
    animations = [
        {"code_cell_index": index, "result": "FRAME_CHECK 40 0 39"} for index in (17, 19)
    ]
    passed = (
        baseline["errors"] == [historical_error]
        and all(check["passed"] for check in numeric_checks)
        and not negative["passed"]
        and reruns[0]["values"] == reruns[1]["values"]
        and repair["status"] == "EXECUTED"
        and repair["original_code_cells_executed"] == len(protocol["code_cell_indices"])
        and repair["frame_checks"] == animations
    )
    print(json.dumps({
        "evidence_type": "TESTED_REAL",
        "notebook_id": 22652,
        "baseline": baseline,
        "numeric_checks": numeric_checks,
        "negative_control": {"evidence_type": "SYNTHETIC", **negative},
        "repaired_notebook": repair,
        "browser_playback": "NOT_RUN",
        "passed": passed,
    }, indent=2))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
