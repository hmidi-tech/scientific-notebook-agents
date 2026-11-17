"""Freeze submitted artifacts before the private evaluation process is started."""

import hashlib
import json
import shutil
from pathlib import Path

from ..safety import SafetyError, contained, project_output
from .isolation import FORBIDDEN, validate_solver_workspace


def artifact_hashes(root: Path, *, max_bytes: int = 10_000_000) -> dict[str, str]:
    """Reject links/special files and cap total submitted artifact volume."""
    if root.is_symlink() or not root.is_dir():
        raise SafetyError("Expected a regular artifact directory")
    result, total = {}, 0
    for path in sorted(root.rglob("*")):
        relative = str(path.relative_to(root))
        path = contained(root, relative)
        if any(p.startswith(".") or p in FORBIDDEN for p in Path(relative).parts):
            raise SafetyError("Restricted or hidden submitted artifact")
        if path.is_dir():
            continue
        if not path.is_file():
            raise SafetyError("Only regular submitted files are allowed")
        total += path.stat().st_size
        if total > max_bytes or len(result) >= 1000:
            raise SafetyError("Submitted artifact size/count limit exceeded")
        result[relative] = hashlib.sha256(path.read_bytes()).hexdigest()
    if not result:
        raise SafetyError("No predicted artifact was submitted")
    return result


def freeze_submission(solution: Path, predictions: Path, destination: Path) -> dict:
    """Copy then hash; the solver must be stopped before freezing is requested.

    The receipt verifies subsequent mutation; it is not evidence of agent authorship
    or proof against a privileged concurrent host process.
    """
    solution = contained(solution.parent, solution.name)
    if solution.name != "solution.py" or not solution.is_file():
        raise SafetyError("Expected one regular solution.py")
    if solution.stat().st_size > 1_000_000:
        raise SafetyError("Solution exceeds 1 MB review limit")
    destination = project_output(destination)
    for source in (solution, predictions.resolve()):
        if (
            destination == source
            or destination.is_relative_to(source)
            or source.is_relative_to(destination)
        ):
            raise SafetyError("Freeze destination must be separate from submitted inputs")
    source_hashes = artifact_hashes(predictions)
    destination.mkdir(parents=True, exist_ok=False)
    shutil.copyfile(solution, destination / "solution.py")
    shutil.copytree(predictions, destination / "pred_results", symlinks=True)
    frozen = artifact_hashes(destination / "pred_results")
    if frozen != source_hashes:
        raise SafetyError("Predictions changed while freezing")
    receipt = {
        "schema_version": 1,
        "solution_sha256": hashlib.sha256((destination / "solution.py").read_bytes()).hexdigest(),
        "prediction_hashes_sha256": frozen,
        "solution_authoring_status": "NOT_RUN",
    }
    (destination / "submission.json").write_text(json.dumps(receipt, indent=2) + "\n")
    return receipt


def verify_submission(root: Path) -> dict:
    receipt_path = contained(root, "submission.json")
    receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
    if not isinstance(receipt, dict):
        raise SafetyError("Malformed submission receipt")
    solution = contained(root, "solution.py")
    if (
        receipt.get("schema_version") != 1
        or hashlib.sha256(solution.read_bytes()).hexdigest() != receipt.get("solution_sha256")
        or artifact_hashes(root / "pred_results") != receipt.get("prediction_hashes_sha256")
    ):
        raise SafetyError("SUBMISSION_CHANGED: sealed solution or predictions differ")
    return receipt


def solver_container_plan(public: Path, *, image: str, image_review_sha256: str) -> dict:
    """Plan a fresh solver environment; never start a CLI or inject credentials.

    The image-review hash identifies a human-reviewed inventory establishing that
    the separately prepared solver image has no gold/reference/evaluator content.
    It is an attestation, not something the planner can establish automatically.
    """
    import re

    validate_solver_workspace(public)
    if not re.fullmatch(r"[a-z0-9./_-]+@sha256:[a-f0-9]{64}", image):
        raise ValueError("Solver image must be pinned by repository digest")
    if "d3-gym" in image or not re.fullmatch(r"[a-f0-9]{64}", image_review_sha256):
        raise SafetyError("Separate reviewed gold-free solver image required")
    if any(c in str(public.resolve()) for c in (",", "\n", "\r")):
        raise SafetyError("Path cannot be represented safely in a Docker mount")
    return {
        "implementation_status": "IMPLEMENTED",
        "execution_status": "NOT_RUN",
        "image": image,
        "image_review_sha256": image_review_sha256,
        "public_input_hashes": {
            p: hashlib.sha256((public / p).read_bytes()).hexdigest()
            for p in validate_solver_workspace(public)
        },
        "create_argv": [
            "docker",
            "create",
            "--pull=never",
            "--network=none",
            "--read-only",
            "--user=65534:65534",
            "--cap-drop=ALL",
            "--security-opt=no-new-privileges",
            "--cpus=1",
            "--memory=2g",
            "--memory-swap=2g",
            "--pids-limit=128",
            "--no-healthcheck",
            "--tmpfs=/tmp:rw,nosuid,noexec,size=64m",
            "--tmpfs=/workspace:rw,nosuid,size=64m,mode=1777",
            "--workdir=/workspace",
            "--mount",
            f"type=bind,src={public.resolve()},dst=/inputs,readonly",
            "--entrypoint=python3",
            image,
        ],
        "blockers": [
            "Reviewed gold-free image not supplied",
            "Agent/model approval required",
            "Model transport and authentication outside tool sandbox not implemented",
            "Solver launch command and output capture require image-specific review",
        ],
    }
