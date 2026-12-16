"""SYNTHETIC offline checks for the new-task portable creation pilot."""

import json
import sys
from zipfile import ZipFile

import pytest

from scripts import d3_new_task_pilot as pilot


def test_new_task_has_verified_package_and_is_absent_from_archive(tmp_path, monkeypatch):
    empty = tmp_path / "SYNTHETIC-empty-archive.zip"
    with ZipFile(empty, "w"):
        pass
    monkeypatch.setattr(pilot.archive, "archive_identity", lambda _: "SYNTHETIC-sha256")
    monkeypatch.setattr(pilot, "RUNS", tmp_path / "runs")
    config, source, digest = pilot.source_identity(empty)
    assert config["task_id"] == pilot.TASK_ID
    assert source.is_dir()
    assert digest == "SYNTHETIC-sha256"


def test_prepare_is_separate_and_reuses_verified_input(tmp_path, monkeypatch):
    config, _, source = pilot.factory.verified_export(pilot.PACKAGE, pilot.TASK_ID)
    output = tmp_path / "SYNTHETIC-new-run"
    monkeypatch.setattr(pilot, "identity", lambda *_: {"status": "SYNTHETIC"})
    inputs = pilot.prepare(config, "SYNTHETIC-sha256", source, tmp_path, output)
    assert pilot.prepare(config, "SYNTHETIC-sha256", source, tmp_path, output) == inputs
    pilot.factory.batch.checked_payload(config, inputs / "matched_tasks" / pilot.TASK_ID)
    assert json.loads((output / "run-identity.json").read_text()) == {"status": "SYNTHETIC"}
    assert pilot.verify(output, config)["stages"] == {
        stage: "NOT_RUN" for stage in pilot.creation.STAGES
    }


def test_live_gate_blocks_before_preparation_or_inference(tmp_path, monkeypatch):
    config, _, source = pilot.factory.verified_export(pilot.PACKAGE, pilot.TASK_ID)
    monkeypatch.setattr(pilot, "source_identity", lambda _: (config, source, "SYNTHETIC"))
    monkeypatch.setattr(pilot, "validate_paths", lambda workflow, output: (tmp_path, output))
    monkeypatch.setattr(pilot, "prepare", lambda *_: pytest.fail("prepared without authorization"))
    monkeypatch.setattr(
        pilot, "offline_preflight", lambda *_: pytest.fail("preflight ran before authorization")
    )
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "d3_new_task_pilot.py",
            "run",
            "--execute",
            "--output",
            str(tmp_path / "SYNTHETIC-output"),
        ],
    )
    with pytest.raises(ValueError, match="explicit external inference authorization"):
        pilot.main()


def test_synthetic_verifier_requires_matching_evaluator_artifacts(tmp_path, monkeypatch):
    config, _, _ = pilot.factory.verified_export(pilot.PACKAGE, pilot.TASK_ID)
    output = tmp_path / "SYNTHETIC-run"
    task = output / pilot.TASK_ID
    judge = task / "SYNTHETIC-judge" / "step3_validated"
    verdict = judge / "logs" / f"{pilot.TASK_ID}_judge.json"
    verdict.parent.mkdir(parents=True)
    verdict.write_text(
        json.dumps(
            {
                "task": pilot.TASK_ID,
                "valid": True,
                "reason": "SYNTHETIC decision",
                "confidence": 1.0,
            }
        )
    )
    (judge / "validation-provenance.json").write_text(
        json.dumps(
            {
                "verdict": "PASS",
                "judge_provider": pilot.codex.PROVIDER,
                "judge_model": pilot.codex.MODEL,
            }
        )
    )
    evaluator = task / "SYNTHETIC-evaluator"
    raw = evaluator / "raw_generated/eval_script.py"
    final = evaluator / "step4_final" / pilot.TASK_ID / "eval_script.py"
    for path in (raw, final):
        path.parent.mkdir(parents=True)
        path.write_text("# SYNTHETIC evaluator\n")
    digest = pilot.factory.batch.sha(raw.read_bytes())
    state = {
        "task_id": pilot.TASK_ID,
        "candidate_sha256": pilot.factory.recipe_key(config),
        "filter": {"state": "PASS"},
        "reference": {"state": "PASS", "directory": str(task / "SYNTHETIC-reference")},
        "judge": {
            "state": "PASS",
            "directory": str(judge.parent),
            "verdict_sha256": pilot.factory.batch.sha(verdict.read_bytes()),
        },
        "evaluator": {
            "state": "PASS",
            "directory": str(evaluator),
            "raw_evaluator": str(raw),
            "raw_evaluator_sha256": digest,
            "judge_verdict_sha256": pilot.factory.batch.sha(verdict.read_bytes()),
        },
    }
    (task / "creation-state.json").write_text(json.dumps(state))
    monkeypatch.setattr(pilot.archive, "verify_reference", lambda *_: None)
    assert pilot.verify(output, config)["evaluator_files"] == "VERIFIED"
    final.write_text("# SYNTHETIC tampered\n")
    with pytest.raises(ValueError, match="evaluator artifact differs"):
        pilot.verify(output, config)
