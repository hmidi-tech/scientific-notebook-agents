"""Offline checks for the curator-only notebook 22652 candidate."""

import copy
import json

import pytest

from scientific_notebook_agents.d3.manifest import TaskManifest
from scripts.prepare_zenodo_22652_d3 import (
    PILOT,
    PREDICTION,
    TASK,
    prepare_candidate,
    verify_prediction,
)


@pytest.fixture
def protocol():
    return json.loads((PILOT / "protocol.json").read_bytes())


def test_real_parameter_candidate_and_private_reference_layout(tmp_path):
    output = tmp_path / "curator"
    receipt = prepare_candidate(output)
    candidate = output / "matched_tasks" / TASK
    manifest = TaskManifest.load(candidate / "manifest.json")
    assert set(manifest.public_paths()) == {
        "task_instruction.txt",
        "datasets/kinematics.json",
        "kinematics_preview.txt",
    }
    assert manifest.restricted == {"reference_code": ["gold_program.py"], "gold": [], "eval": []}
    assert {p.relative_to(candidate).as_posix() for p in candidate.rglob("*") if p.is_file()} == {
        *manifest.public_paths(),
        "gold_program.py",
        "manifest.json",
    }
    private = output / "offline_reference"
    predicted = (private / PREDICTION).read_bytes()
    staged = private / "benchmark/eval_programs/gold_results" / PREDICTION.name
    assert predicted == staged.read_bytes()
    assert receipt["verification"]["analytical"]["compared_values"] == 15
    assert receipt["verification"]["archived"]["passed"] is True
    assert receipt["d3_creation_status"] == receipt["notebook_replay_status"] == "NOT_RUN"
    assert json.loads((output / "offline_verification.json").read_bytes()) == receipt
    with pytest.raises(FileExistsError):
        prepare_candidate(output)
    assert (private / PREDICTION).read_bytes() == predicted


def test_synthetic_near_tolerance_and_wrong_kinematics(tmp_path, protocol):
    path = tmp_path / "SYNTHETIC_control.json"
    rows = copy.deepcopy(protocol["reference"])
    rows[0]["time_s"] += protocol["atol"] / 2
    path.write_text(json.dumps(rows), encoding="utf-8")
    assert verify_prediction(path, protocol)["passed"] is True

    rows[0]["velocity"][0] *= -1
    path.write_text(json.dumps(rows), encoding="utf-8")
    rejection = verify_prediction(path, protocol)
    assert rejection["passed"] is False
    assert rejection["analytical"]["compared_values"] == 15


@pytest.mark.parametrize(
    "defect", ["missing row", "float index", "swapped frames", "wrong shape", "nonfinite"]
)
def test_synthetic_malformed_output_is_rejected(tmp_path, protocol, defect):
    path = tmp_path / "SYNTHETIC_invalid.json"
    rows = copy.deepcopy(protocol["reference"])
    if defect == "missing row":
        rows.pop()
    elif defect == "float index":
        rows[0]["frame"] = 0.0
    elif defect == "swapped frames":
        rows.reverse()
    elif defect == "wrong shape":
        rows[0]["position"].append(0.0)
    else:
        rows[0]["time_s"] = float("nan")
    path.write_text(json.dumps(rows), encoding="utf-8")
    with pytest.raises(ValueError):
        verify_prediction(path, protocol)


def test_synthetic_duplicate_json_key_and_missing_file_are_rejected(tmp_path, protocol):
    path = tmp_path / "SYNTHETIC_duplicate.json"
    with pytest.raises(FileNotFoundError):
        verify_prediction(path, protocol)
    data = json.dumps(protocol["reference"]).replace('"frame": 0', '"frame": 0, "frame": 0')
    path.write_text(data, encoding="utf-8")
    with pytest.raises(ValueError, match="Duplicate"):
        verify_prediction(path, protocol)
