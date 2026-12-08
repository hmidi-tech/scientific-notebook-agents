"""Read-only historical evidence audit and SYNTHETIC tamper controls."""

import hashlib
import json
import shutil

import pytest

from scripts import run_zenodo_22652_followup as followup

RUN = followup.ROOT / "experiments/runs/zenodo_22652_stage1_codex_01"
SHA = "107e50525bff554a0ffa586b354020fda46c949dc1b21bcbbd6ad65e4f3375af"


@pytest.fixture
def recorded():
    if not (RUN / "stage1_receipt.json").is_file() or not followup.ARCHIVE.is_dir():
        pytest.skip("Requires the private real Stage 1 and Stage 2 archives")
    return RUN


def test_real_archive_materializes_verified_handoff(recorded, tmp_path):
    destination = tmp_path / "verified-reference"
    result = followup.build_handoff(recorded, SHA, destination)
    assert result["evidence_type"] == "REUSED_VERIFIED_REFERENCE"
    assert result["stage1_transport"] == "codex_cli_chatgpt"
    assert result["stage1_receipt_sha256"] == SHA
    assert result["stage1_run"].endswith(recorded.name)
    accepted = destination / result["task"]
    assert (accepted / "dataset_previews/kinematics.json.preview.txt").is_file()
    for target in followup.STAGE2_FILES:
        data = (accepted / target).read_bytes()
        assert len(data) == 605
        assert hashlib.sha256(data).hexdigest() == followup.REFERENCE_SHA256


@pytest.mark.parametrize("corruption", ["candidate", "preview", "raw", "events", "missing"])
def test_synthetic_artifact_tampering_stops_handoff(recorded, tmp_path, corruption):
    source = tmp_path / "SYNTHETIC-codex-source"
    shutil.copytree(recorded, source)
    destination = tmp_path / "SYNTHETIC-must-not-exist"
    if corruption == "missing":
        (source / "stage1_receipt.json").unlink()
    else:
        rel = {
            "candidate": "step1_filtered/task_zenodo_22652/gold_program.py",
            "preview": f"step1_filtered/{followup.TASK}/{followup.GENERATED_PREVIEW}",
            "raw": "capture/final.txt",
            "events": "capture/events.jsonl",
        }[corruption]
        with (source / rel).open("ab") as stream:
            stream.write(b"\nSYNTHETIC tampering\n")
    with pytest.raises(ValueError):
        followup.build_handoff(source, SHA, destination)
    assert not destination.exists()


@pytest.mark.parametrize(
    ("field", "bad"),
    [
        ("evidence_type", "TESTED_SYNTHETIC"),
        ("transport", "other"),
        ("transport", "direct_programmatic_api"),
        ("authentication", "API_KEY"),
        ("verdict", {"valid": 0}),
    ],
)
def test_synthetic_modified_receipt_is_rejected(recorded, tmp_path, field, bad):
    source = tmp_path / "SYNTHETIC-receipt"
    source.mkdir()
    value = json.loads((recorded / "stage1_receipt.json").read_bytes())
    value[field] = bad
    raw = json.dumps(value).encode()
    (source / "stage1_receipt.json").write_bytes(raw)
    with pytest.raises(ValueError):
        followup.build_handoff(source, hashlib.sha256(raw).hexdigest(), tmp_path / "SYNTHETIC-out")


def test_synthetic_bad_receipt_hash_and_contradictory_verdict_are_rejected(recorded, tmp_path):
    with pytest.raises(ValueError):
        followup.build_handoff(recorded, "0" * 64, tmp_path / "SYNTHETIC-bad-hash")
    assert not (tmp_path / "SYNTHETIC-bad-hash").exists()

    source = tmp_path / "SYNTHETIC-bad-verdict"
    shutil.copytree(recorded, source)
    (source / "capture/final.txt").write_text(
        "#### dummy_data: 1\n#### has_mock: 0\n#### valid: 1\n#### response: SYNTHETIC",
        encoding="utf-8",
    )
    with pytest.raises(ValueError):
        followup.build_handoff(source, SHA, tmp_path / "SYNTHETIC-out")


@pytest.mark.parametrize("corruption", ["prediction", "unverified", "missing_receipt"])
def test_synthetic_modified_stage2_is_rejected(recorded, tmp_path, monkeypatch, corruption):
    archive = tmp_path / "SYNTHETIC-stage2"
    shutil.copytree(followup.ARCHIVE, archive)
    monkeypatch.setattr(followup, "ARCHIVE", archive)
    if corruption == "prediction":
        (archive / followup.PREDICTION).write_bytes(b"{}")
    elif corruption == "missing_receipt":
        (archive / followup.ARCHIVE_RECEIPT).unlink()
    else:
        path = archive / followup.ARCHIVE_RECEIPT
        value = json.loads(path.read_bytes())
        value["verification"]["archived"]["passed"] = False
        raw = json.dumps(value).encode()
        path.write_bytes(raw)
        monkeypatch.setattr(followup, "ARCHIVE_SHA256", hashlib.sha256(raw).hexdigest())
    with pytest.raises(ValueError):
        followup.build_handoff(recorded, SHA, tmp_path / "SYNTHETIC-out")
