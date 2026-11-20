import json

import pytest

from scientific_notebook_agents.d3.isolation import export_solver_inputs, validate_solver_workspace
from scientific_notebook_agents.d3.manifest import TaskManifest
from scientific_notebook_agents.safety import PROJECT_ROOT, SafetyError, contained, project_output


def mutate(task, key, value):
    path = task / "manifest.json"
    raw = json.loads(path.read_text())
    raw[key] = value
    path.write_text(json.dumps(raw))


def test_manifest_and_export(task, tmp_path):
    manifest = TaskManifest.load(task / "manifest.json")
    assert manifest.evidence_type == "SYNTHETIC"
    destination = tmp_path / "solver"
    hashes = export_solver_inputs(task / "manifest.json", destination)
    assert set(hashes) == {"task_instruction.txt", "datasets/numbers.csv", "numbers_preview.txt"}
    assert not (destination / "private").exists()
    assert not (destination / "manifest.json").exists()
    assert set(validate_solver_workspace(destination)) == set(hashes)
    with pytest.raises(SafetyError, match="overwrite"):
        export_solver_inputs(task / "manifest.json", destination)


@pytest.mark.parametrize(
    "path", ["../secret", "/etc/passwd", "datasets/../../private/a", "a\\b", ""]
)
def test_traversal(task, path):
    with pytest.raises(SafetyError):
        contained(task, path)


def test_reject_symlink(task, tmp_path):
    (task / "datasets/linked.csv").symlink_to(task / "private/expected.json")
    mutate(task, "datasets", ["datasets/linked.csv"])
    with pytest.raises(SafetyError, match="Symlinks"):
        export_solver_inputs(task / "manifest.json", tmp_path / "solver")


def test_reject_hardlink(task):
    (task / "datasets/hard.csv").hardlink_to(task / "private/expected.json")
    with pytest.raises(SafetyError, match="Hardlinked"):
        contained(task, "datasets/hard.csv")


@pytest.mark.parametrize(
    "key,value",
    [
        ("task_id", "../../oops"),
        ("schema_version", 3),
        ("run_status", "DONE"),
        ("datasets", "datasets/numbers.csv"),
        ("previews", ["private/expected.json"]),
        ("licenses", {"repository_code": "MIT"}),
        ("error_category", 4),
        ("environment", {"kind": "docker", "image": "arbitrary:latest"}),
    ],
)
def test_invalid_manifest(task, key, value):
    mutate(task, key, value)
    with pytest.raises((ValueError, OSError)):
        TaskManifest.load(task / "manifest.json")


def test_license_gate(task, tmp_path):
    mutate(task, "licenses", {"repository_code": "VERIFIED", "datasets": "UNKNOWN"})
    with pytest.raises(SafetyError, match="License"):
        export_solver_inputs(task / "manifest.json", tmp_path / "solver")


@pytest.mark.parametrize("name", ["gold_program.py", "eval_script.py", ".env", "extra.txt"])
def test_dirty_solver_workspace(task, tmp_path, name):
    destination = tmp_path / "solver"
    export_solver_inputs(task / "manifest.json", destination)
    (destination / name).write_text("forbidden fixture")
    with pytest.raises(SafetyError):
        validate_solver_workspace(destination)


def test_no_external_outputs(tmp_path):
    with pytest.raises(SafetyError):
        project_output(PROJECT_ROOT.parent / "escape.json")
    with pytest.raises(SafetyError):
        project_output(PROJECT_ROOT / ".git/output")
    assert project_output(tmp_path / "result.json").is_relative_to(PROJECT_ROOT)


@pytest.mark.parametrize(
    "key,value",
    [
        ("schema_version", True),
        ("evidence_type", []),
        ("run_status", {}),
        ("environment", {"kind": []}),
        ("environment", {"kind": "docker", "image": 123}),
        ("licenses", {"repository_code": [], "datasets": "SYNTHETIC"}),
        ("source_repo", None),
        ("restricted", {"reference_code": [], "gold": {}, "eval": []}),
    ],
)
def test_malformed_json_types_are_validation_errors(task, key, value):
    mutate(task, key, value)
    with pytest.raises(ValueError):
        TaskManifest.load(task / "manifest.json")


def test_reject_noncanonical_alias_for_a_restricted_file(task, tmp_path):
    # SYNTHETIC: two spellings address the same content in the task directory.
    (task / "datasets/private.csv").write_text("SYNTHETIC private file")
    mutate(task, "restricted", {"reference_code": [], "eval": [], "gold": ["datasets/private.csv"]})
    mutate(task, "datasets", ["datasets//private.csv"])
    destination = tmp_path / "solver"
    with pytest.raises(SafetyError, match="canonical"):
        export_solver_inputs(task / "manifest.json", destination)
    assert not destination.exists()


def test_changed_reviewed_input_leaves_no_solver_directory(task, tmp_path):
    destination = tmp_path / "solver"
    hashes = export_solver_inputs(task / "manifest.json", tmp_path / "first")
    (task / "datasets/numbers.csv").write_text("SYNTHETIC change after review")
    with pytest.raises(SafetyError, match="changed since review"):
        export_solver_inputs(task / "manifest.json", destination, expected_hashes=hashes)
    assert not destination.exists()
    assert not list(tmp_path.glob(".solver-export-*"))
