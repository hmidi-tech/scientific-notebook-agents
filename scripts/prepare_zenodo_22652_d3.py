#!/usr/bin/env python3
"""Prepare and check the curator-only Zenodo 22652 D3-Gym candidate offline."""

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "src")]

from experiments.track_b_notebook_22652 import verify  # noqa: E402
from scientific_notebook_agents.d3.isolation import validate_solver_workspace  # noqa: E402
from scientific_notebook_agents.d3.manifest import TaskManifest  # noqa: E402
from scientific_notebook_agents.safety import project_output  # noqa: E402

PILOT = ROOT / "experiments/track_b_notebook_22652"
INPUTS = PILOT / "d3_task/inputs"
REFERENCE = PILOT / "d3_task/curator/gold_program.py"
TASK = "task_zenodo_22652"
D3_PIN = "5c981359b0e1cde597e7f1142bb8ddc7ea0c3cdb"
DATASET = "datasets/kinematics.json"
PREVIEW = "kinematics_preview.txt"
PREDICTION = Path("pred_results/kinematics.json")
MAX_PREDICTION_BYTES = 8192


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def unique_object(pairs: list[tuple[str, object]]) -> dict:
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Duplicate JSON object key")
    return result


def verify_prediction(path: Path, protocol: dict) -> dict:
    """Compare a result with both the scalar oracle and the frozen pilot reference."""
    with path.open("rb") as stream:
        payload = stream.read(MAX_PREDICTION_BYTES + 1)
    if len(payload) > MAX_PREDICTION_BYTES:
        raise ValueError("Prediction exceeds the 8192-byte fixture limit")
    rows = json.loads(payload.decode("utf-8"), object_pairs_hook=unique_object)
    if not isinstance(rows, list) or any(
        not isinstance(row, dict) or type(row.get("frame")) is not int for row in rows
    ):
        raise ValueError("Expected an array of row objects with integer frame indices")
    atol, rtol = protocol["atol"], protocol["rtol"]
    frozen = protocol["reference"]
    oracle = [verify.reference_frame(frame) for frame in protocol["frames"]]
    if not verify.compare(oracle, frozen, atol, rtol)["passed"]:
        raise ValueError("Independent scalar oracle disagrees with the frozen pilot")
    try:
        analytical = verify.compare(rows, oracle, atol, rtol)
        archived = verify.compare(rows, frozen, atol, rtol)
    except OverflowError as exc:
        raise ValueError("Prediction contains a number outside the finite float range") from exc
    return {
        "passed": analytical["passed"] and archived["passed"],
        "analytical": analytical,
        "archived": archived,
    }


def write_json(path: Path, value: dict) -> None:
    with path.open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(value, indent=2, allow_nan=False) + "\n")


def prepare_candidate(destination: Path) -> dict:
    destination = project_output(destination)
    if not any(
        destination.is_relative_to(ROOT / parent) and destination != ROOT / parent
        for parent in (".local", "experiments/runs")
    ):
        raise ValueError("Choose a fresh output directory under .local/ or experiments/runs/")

    protocol_path = PILOT / "protocol.json"
    protocol = json.loads(protocol_path.read_bytes())
    source = protocol["database_row"]
    repaired = verify.checked_notebook(verify.REPAIRED, verify.REPAIRED_SHA256)
    verify.extract_numeric_source(repaired, protocol)
    license_hash = sha256(PILOT / "LICENSE-BMC.txt")
    if license_hash != protocol["license_sha256"]:
        raise ValueError("Pilot license hash differs from the reviewed record")
    if set(validate_solver_workspace(INPUTS)) != {DATASET, "task_instruction.txt"}:
        raise ValueError("Curated input inventory changed")

    destination.mkdir(mode=0o700, parents=True, exist_ok=False)
    candidate = destination / "matched_tasks" / TASK
    candidate.parent.mkdir()
    shutil.copytree(INPUTS, candidate)
    shutil.copyfile(REFERENCE, candidate / "gold_program.py")
    (candidate / PREVIEW).write_text(
        f"{DATASET}\n\n" + (candidate / DATASET).read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    task_manifest = {
        "schema_version": 1,
        "task_id": TASK,
        "source_repo": f"https://github.com/{source['repository']}",
        "evidence_type": "REAL",
        "instruction": "task_instruction.txt",
        "previews": [PREVIEW],
        "datasets": [DATASET],
        "environment": {"kind": "offline"},
        "restricted": {"reference_code": ["gold_program.py"], "gold": [], "eval": []},
        "licenses": {"repository_code": "VERIFIED", "datasets": "VERIFIED"},
        "run_status": "NOT_RUN",
        "error_category": None,
    }
    write_json(candidate / "manifest.json", task_manifest)
    TaskManifest.load(candidate / "manifest.json")

    private = destination / "offline_reference"
    shutil.copytree(INPUTS / "datasets", private / "datasets")
    shutil.copyfile(candidate / "gold_program.py", private / "gold_program.py")
    command = [sys.executable, "-I", "-B", "gold_program.py"]
    subprocess.run(
        command,
        cwd=private,
        env={"PATH": os.defpath, "LANG": "C.UTF-8"},
        stdin=subprocess.DEVNULL,
        timeout=10,
        check=True,
    )
    checked = verify_prediction(private / PREDICTION, protocol)
    if not checked["passed"]:
        raise ValueError("Curator reference failed the independent scientific check")
    gold = private / "benchmark/eval_programs/gold_results" / PREDICTION.name
    gold.parent.mkdir(parents=True)
    shutil.copyfile(private / PREDICTION, gold)
    if sha256(gold) != sha256(private / PREDICTION):
        raise ValueError("Stage 4 layout copy differs from the verified reference bytes")

    receipt = {
        "task_id": TASK,
        "evidence_type": "TESTED_REAL",
        "scope": "Authored reference on notebook-derived parameters against the archived pilot",
        "notebook_replay_status": "NOT_RUN",
        "d3_creation_status": "NOT_RUN",
        "real_solver_status": "NOT_RUN",
        "d3_gym_pin": D3_PIN,
        "provenance": {
            "notebook_id": source["id"],
            "zenodo_doi": protocol["database_acquisition"]["record_doi"],
            "source_url": protocol["source_url"],
            "source_commit": source["source_commit"],
            "original_notebook_sha256_from_pilot": protocol["notebook_sha256"],
            "repaired_notebook_sha256": verify.REPAIRED_SHA256,
            "archived_numeric_extraction_sha256": protocol["recovery_source_sha256"],
            "protocol_sha256": sha256(protocol_path),
            "observations_sha256": sha256(PILOT / "observations.json"),
            "scalar_oracle_sha256": sha256(PILOT / "verify.py"),
            "source_license": "CC-BY-4.0",
            "source_license_sha256": license_hash,
            "dataset_origin": "Inline notebook parameters, transcribed to JSON",
            "dataset_license": "CC-BY-4.0",
        },
        "command": command,
        "frames": protocol["frames"],
        "atol": protocol["atol"],
        "rtol": protocol["rtol"],
        "verification": checked,
        "files_sha256": {
            file.relative_to(destination).as_posix(): sha256(file)
            for file in sorted(destination.rglob("*"))
            if file.is_file()
        },
    }
    write_json(destination / "offline_verification.json", receipt)
    return receipt


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    operation = parser.add_mutually_exclusive_group(required=True)
    operation.add_argument("--output", type=Path, help="Fresh local curator output directory")
    operation.add_argument("--check-prediction", type=Path, help="Check a JSON result file offline")
    args = parser.parse_args()
    try:
        if args.output:
            receipt = prepare_candidate(args.output)
            print(f"Prepared {TASK}. D3-Gym creation and notebook replay remain NOT_RUN.")
            print(f"Verified {receipt['verification']['analytical']['compared_values']} values.")
            print(args.output / "offline_verification.json")
            return 0
        protocol = json.loads((PILOT / "protocol.json").read_bytes())
        result = verify_prediction(args.check_prediction, protocol)
        print(json.dumps(result, indent=2))
        return 0 if result["passed"] else 1
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    raise SystemExit(main())
