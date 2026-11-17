"""Dry-run commands following README, with additional resource limits."""

import re
import shutil
from pathlib import Path

from ..agents.process import BackendError, run_bounded


def docker_plan(image: str, solution: Path) -> dict:
    if not re.fullmatch(r"hananemoussa/d3-gym:task_[0-9]+", image):
        raise ValueError("Choose a single named upstream D3-Gym image")
    if solution.name != "solution.py" or not solution.is_file() or solution.is_symlink():
        raise ValueError("Expected one existing regular solution.py")
    flags = [
        "docker",
        "run",
        "--rm",
        "--pull=never",
        "--network=none",
        "--cpus=1",
        "--memory=2g",
        "--pids-limit=128",
        "--cap-drop=ALL",
        "--security-opt=no-new-privileges",
        "--user=65534:65534",
        "--read-only",
        "--tmpfs=/tmp:rw,noexec,nosuid,size=256m",
        "--tmpfs=/task/pred_results:rw,nosuid,size=256m,mode=1777",
    ]
    return {
        "status": "NOT_RUN",
        "mode": "DRY_RUN_ONLY",
        "image": image,
        "image_digest": None,
        "model": None,
        "run_id": None,
        "attempted": None,
        "executed": None,
        "evaluation_pass": None,
        "runtime_seconds": None,
        "inspect_argv": ["timeout", "60", *flags, image, "inspect"],
        "evaluate_argv": [
            "timeout",
            "120",
            *flags,
            "--mount",
            f"type=bind,src={solution.resolve()},dst=/task/solution.py,readonly",
            image,
            "run_and_eval",
        ],
        "limitations": [
            "No pull or execution is performed by this planner",
            "Nonroot/read-only compatibility must be checked per image",
            "Runtime limit may be insufficient for a real scientific task",
            "D3 image contains gold: never use it as the solver environment",
            "Predictions in tmpfs are ephemeral; design artifact capture before a real run",
        ],
    }


def docker_availability(image: str, cwd: Path) -> dict:
    executable = shutil.which("docker")
    if executable is None:
        return {"cli": "MISSING", "daemon": "UNKNOWN", "image": "UNKNOWN", "digest": None}
    result = {"cli": "AVAILABLE", "daemon": "UNKNOWN", "image": "UNKNOWN", "digest": None}
    try:
        run_bounded([executable, "info", "--format", "{{.ServerVersion}}"], cwd=cwd, timeout=5)
    except BackendError as exc:
        result["daemon"] = exc.category
        return result
    result["daemon"] = "AVAILABLE"
    try:
        output = run_bounded(
            [executable, "image", "inspect", "--format", "{{json .RepoDigests}}", image],
            cwd=cwd,
            timeout=5,
        )
    except BackendError as exc:
        result["image"] = exc.category
        return result
    result.update(image="AVAILABLE", digest=output.stdout.strip())
    return result
