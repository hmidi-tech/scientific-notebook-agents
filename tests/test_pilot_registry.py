"""Authored SYNTHETIC packaging controls; never execute a real D3 evaluator."""

import copy
import hashlib
import json
import shutil

import pytest

from scientific_notebook_agents.d3.registry import (
    STAGES,
    export_registered_inputs,
    load_registry,
    readiness,
    validate_stages,
)
from scientific_notebook_agents.safety import PROJECT_ROOT, SafetyError

PILOT = PROJECT_ROOT / "benchmarks/pilot/tasks.json"


def digest(data):
    return hashlib.sha256(data).hexdigest()


@pytest.fixture
def pilot_copy(tmp_path):
    target = tmp_path / "pilot"
    shutil.copytree(PILOT.parent, target)
    return target / "tasks.json"


def change(path, mutation):
    raw = json.loads(path.read_text())
    mutation(raw)
    path.write_text(json.dumps(raw))


def test_real_registry_keeps_environment_evidence_separate_from_agent_scores():
    registry = load_registry(PILOT)
    result = readiness(registry)
    assert {t["task_id"] for t in registry["tasks"]} == {"task_95", "task_88", "task_290"}
    assert result["stage_pass_counts"]["METADATA_INSPECTED"] == 3
    assert result["stage_pass_counts"]["ENVIRONMENT_AVAILABLE"] == 1
    assert all(
        result["stage_pass_counts"][s] == 0 for s in STAGES[1:] if s != "ENVIRONMENT_AVAILABLE"
    )
    assert result["agent_success_rate"] is None
    assert result["execution_enabled"] is False


def test_metadata_cannot_export_real_inputs(tmp_path):
    with pytest.raises(SafetyError, match="BLOCKED_PUBLIC_BUNDLE"):
        export_registered_inputs(PILOT, "task_95", tmp_path / "absent.json", tmp_path / "solver")
    assert not (tmp_path / "solver").exists()


def test_duplicate_json_keys_are_rejected(pilot_copy):
    pilot_copy.write_text('{"schema_version": 1, "schema_version": 2}')
    with pytest.raises(ValueError, match="Duplicate JSON key"):
        load_registry(pilot_copy)


def test_private_payload_and_synthetic_rights_are_rejected(pilot_copy):
    change(pilot_copy, lambda r: r["tasks"][0]["evaluation"].update(source_code="PRIVATE"))
    with pytest.raises(ValueError, match="evaluation metadata"):
        load_registry(pilot_copy)
    change(pilot_copy, lambda r: r["tasks"][0]["evaluation"].pop("source_code"))
    change(pilot_copy, lambda r: r["tasks"][0]["licenses"].update(datasets="SYNTHETIC"))
    with pytest.raises(ValueError, match="synthetic rights"):
        load_registry(pilot_copy)


@pytest.mark.parametrize(
    "mutation",
    [
        lambda r: r["tasks"].append(copy.deepcopy(r["tasks"][0])),
        lambda r: r.update(schema_version=True),
        lambda r: r["tasks"][0].update(eval_script="PRIVATE PAYLOAD"),
        lambda r: r["tasks"][0]["upstream"].update(revision="main"),
        lambda r: r["tasks"][0]["upstream"].update(row_sha256=None),
        lambda r: r["tasks"][0]["outputs"][0].update(path="pred_results/../../private"),
        lambda r: r["tasks"][0]["public_bundle"]["data_files"][0].update(
            export_path="datasets/gold_results/expected.json"
        ),
        lambda r: r["tasks"][0]["environment"].update(image_tag="hananemoussa/d3-gym:task_96"),
    ],
)
def test_registry_invariants(pilot_copy, mutation):
    change(pilot_copy, mutation)
    with pytest.raises(ValueError):
        load_registry(pilot_copy)


def test_missing_tampered_and_linked_instruction(pilot_copy, tmp_path):
    instruction = pilot_copy.parent / "instructions/task_95.txt"
    original = instruction.read_bytes()
    instruction.write_bytes(original + b"\nChanged")
    with pytest.raises(SafetyError, match="Instruction bytes"):
        load_registry(pilot_copy)
    instruction.unlink()
    with pytest.raises(FileNotFoundError):
        load_registry(pilot_copy)
    target = tmp_path / "unexpected"
    target.write_bytes(original)
    instruction.symlink_to(target)
    with pytest.raises(SafetyError, match="Symlinks"):
        load_registry(pilot_copy)


def test_missing_card_and_card_symlink_are_rejected(pilot_copy, tmp_path):
    card = pilot_copy.parent / "cards/task_95.md"
    card.unlink()
    with pytest.raises(FileNotFoundError):
        load_registry(pilot_copy)
    card.write_text("# restored for the symlink test\n")
    card.unlink()
    target = tmp_path / "unexpected-card.md"
    target.write_text("# outside the pilot card directory\n")
    card.symlink_to(target)
    with pytest.raises(SafetyError, match="Symlinks"):
        load_registry(pilot_copy)


def test_stage_pass_requires_receipts_and_prerequisites():
    stages = load_registry(PILOT)["tasks"][0]["validation"]
    stages["AGENT_RUN_VALIDATED"].update(status="PASS", evidence=["SYNTHETIC control"])
    with pytest.raises(ValueError, match="prerequisite"):
        validate_stages(stages)
    stages["AGENT_RUN_VALIDATED"].update(status="NOT_RUN", evidence=[])
    stages["METADATA_INSPECTED"]["evidence"] = []
    with pytest.raises(ValueError, match="PASS requires recorded"):
        validate_stages(stages)


def test_registry_digest_does_not_make_image_available(pilot_copy):
    change(pilot_copy, lambda r: r["tasks"][0]["environment"].update(local_digest=None))
    change(
        pilot_copy,
        lambda r: r["tasks"][0]["validation"]["ENVIRONMENT_AVAILABLE"].update(
            status="PASS", evidence=["Only registry metadata"]
        ),
    )
    with pytest.raises(ValueError, match="local environment"):
        load_registry(pilot_copy)


def test_incomplete_inputs_cannot_be_marked_audited(pilot_copy):
    change(
        pilot_copy,
        lambda r: r["tasks"][0]["validation"]["PUBLIC_BUNDLE_AUDITED"].update(
            status="PASS", evidence=["Only metadata"]
        ),
    )
    with pytest.raises(ValueError, match="complete inputs"):
        load_registry(pilot_copy)


@pytest.mark.parametrize(
    "name,content",
    [
        ("atoms.pdb", b"REMARK SYNTHETIC packaging fixture\nATOM placeholder\n"),
        ("proteins.faa", b">SYNTHETIC protein\nACDE\n"),
        ("field.csv", b"SYNTHETIC_lat,SYNTHETIC_value\n1,2\n"),
    ],
)
def test_three_modalities_use_existing_exporter_and_reject_tampering(task, tmp_path, name, content):
    registry = load_registry(PILOT)
    item = registry["tasks"][0]
    registry.update(evidence_type="SYNTHETIC", tasks=[item])
    item.update(task_id="task_synthetic_mean")
    item["source"]["repo_url"] = "https://example.org/SYNTHETIC"
    item["environment"]["image_tag"] = "hananemoussa/d3-gym:task_synthetic_mean"
    manifest_path = task / "manifest.json"
    manifest = json.loads(manifest_path.read_text())
    manifest["source_repo"] = item["source"]["repo_url"]
    manifest["datasets"] = ["datasets/" + name]
    (task / "datasets/numbers.csv").unlink()
    (task / "datasets" / name).write_bytes(content)
    manifest_path.write_text(json.dumps(manifest))
    instruction = (task / "task_instruction.txt").read_bytes()
    registry_root = tmp_path / "curator"
    registry_root.mkdir()
    (registry_root / "instruction.txt").write_bytes(instruction)
    card_path = registry_root / item["card_path"]
    card_path.parent.mkdir(parents=True)
    card_path.write_text("# SYNTHETIC test card\n", encoding="utf-8")
    bundle = item["public_bundle"]
    bundle.update(
        instruction={
            "path": "instruction.txt",
            "sha256": digest(instruction),
            "size_bytes": len(instruction),
        },
        data_files=[
            {
                "source_path": "datasets/" + name,
                "export_path": "datasets/" + name,
                "sha256": digest(content),
                "size_bytes": len(content),
            }
        ],
        preview_files=[
            {
                "path": "numbers_preview.txt",
                "sha256": digest((task / "numbers_preview.txt").read_bytes()),
            }
        ],
        inventory_complete=True,
        path_mapping_status="VERIFIED",
        content_review_sha256=digest(b"SYNTHETIC authored review"),
    )
    item["licenses"]["datasets"] = "SYNTHETIC"
    item["validation"]["PUBLIC_BUNDLE_AUDITED"].update(
        status="PASS", evidence=["SYNTHETIC authored files and boundary controls"]
    )
    registry_path = registry_root / "tasks.json"
    registry_path.write_text(json.dumps(registry))
    exported = export_registered_inputs(
        registry_path,
        item["task_id"],
        manifest_path,
        tmp_path / "solver",
        receipt_path=tmp_path / "SYNTHETIC-export.json",
        validator_version="SYNTHETIC-v1",
    )
    receipt = json.loads((tmp_path / "SYNTHETIC-export.json").read_text())
    assert receipt["public_artifacts_sha256"] == exported
    assert receipt["evidence_type"] == "SYNTHETIC"
    assert receipt["validator_version"] == "SYNTHETIC-v1"
    assert set(exported) == {"task_instruction.txt", "numbers_preview.txt", "datasets/" + name}
    assert not (tmp_path / "solver/manifest.json").exists()
    assert not (tmp_path / "solver/private").exists()
    (task / "datasets" / name).write_bytes(content + b"tamper")
    with pytest.raises(SafetyError, match="artifact changed"):
        export_registered_inputs(registry_path, item["task_id"], manifest_path, tmp_path / "second")
    assert not (tmp_path / "second").exists()
