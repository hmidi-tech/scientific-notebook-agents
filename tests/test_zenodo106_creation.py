"""SYNTHETIC offline checks for the accepted-task creation handoff."""

import json
import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from scripts import zenodo106_creation as handoff
from scripts import zenodo_factory_creation as creation


def test_authoritative_queue_has_106_unique_eligible_tasks():
    queue = handoff.accepted_queue()
    assert queue["accepted_total"] == 112
    assert queue["eligible_total"] == 106
    assert queue["permission_pending_total"] == 6
    assert len({task["task_id"] for task in queue["tasks"]}) == 106
    assert all(task["files"] for task in queue["tasks"])


def test_synthetic_reference_baseline_requires_match_when_available(tmp_path, monkeypatch):
    task_id = "task_zenodo_SYNTHETIC"
    current = tmp_path / "SYNTHETIC-current"
    baseline = tmp_path / "SYNTHETIC-baseline"
    assert (
        creation.reference_baseline_status(baseline, task_id, "SYNTHETIC-candidate", current)
        == "MISSING"
    )
    assert (
        creation.reference_baseline_status(
            baseline, task_id, "SYNTHETIC-candidate", current, allow_missing=True
        )
        == "NOT_AVAILABLE"
    )
    record = baseline / task_id / "creation-state.json"
    record.parent.mkdir(parents=True)
    record.write_text(
        json.dumps(
            {
                "task_id": task_id,
                "candidate_sha256": "SYNTHETIC-candidate",
                "reference": {"state": "PASS", "directory": str(tmp_path / "SYNTHETIC-prior")},
            }
        )
    )
    monkeypatch.setattr(
        creation,
        "judge_input_fingerprint",
        lambda path, _task: (
            "SYNTHETIC-same" if path != tmp_path / "SYNTHETIC-other" else "SYNTHETIC-other"
        ),
    )
    assert (
        creation.reference_baseline_status(
            baseline, task_id, "SYNTHETIC-candidate", current, allow_missing=True
        )
        == "MATCHED"
    )
    assert (
        creation.reference_baseline_status(
            baseline, task_id, "SYNTHETIC-wrong", current, allow_missing=True
        )
        == "MISMATCH"
    )
    assert (
        creation.reference_baseline_status(
            baseline,
            task_id,
            "SYNTHETIC-candidate",
            tmp_path / "SYNTHETIC-other",
            allow_missing=True,
        )
        == "MISMATCH"
    )


def test_synthetic_missing_baseline_is_recorded_without_repeating_passed_stages(
    tmp_path, monkeypatch
):
    task_id = "task_zenodo_SYNTHETIC"
    task = tmp_path / task_id
    task.mkdir()
    config = {"task_id": task_id}
    condition = {"mode": "closed", "model": "SYNTHETIC"}
    state = {
        "filter": {"state": "PASS", "directory": "SYNTHETIC-filter"},
        "reference": {"state": "PASS", "directory": "SYNTHETIC-reference"},
        "judge": {"state": "NOT_RUN"},
        "evaluator": {"state": "NOT_RUN"},
        "candidate_sha256": creation.factory.recipe_key(config),
        "backend": "claude_cli",
        "model": "SYNTHETIC",
        "judge_condition": condition,
    }
    (task / "creation-state.json").write_text(json.dumps(state))
    monkeypatch.setattr(creation, "verified_task", lambda *_: (config, None, Path("SYNTHETIC")))
    monkeypatch.setattr(creation, "judge_input_fingerprint", lambda *_: "SYNTHETIC-reference-hash")
    monkeypatch.setattr(creation, "reserve", lambda *_: True)
    stages = []
    monkeypatch.setattr(creation, "run_stage", lambda stage, *_: stages.append(stage) or {})
    args = SimpleNamespace(
        backend="claude_cli",
        model="SYNTHETIC",
        execute_models=True,
        creation_only=True,
        retry_failed=False,
        reviewed_evaluators=None,
        prepared_inputs=None,
        judge_condition=condition,
        judge_mode="closed",
        judge_provider="codex_cli_chatgpt",
        judge_inference_budget=2,
        inference_budget=4,
        closed_cache=None,
        reference_baseline=tmp_path / "SYNTHETIC-missing-baseline",
        allow_missing_reference_baseline=True,
    )
    result = creation.run_creation(tmp_path, tmp_path, task, task_id, args)
    assert stages == ["judge", "evaluator"]
    assert result["reference_comparison"] == {
        "status": "NOT_AVAILABLE",
        "reference_sha256": "SYNTHETIC-reference-hash",
    }


def test_prepared_copy_is_hash_checked_and_model_specific(tmp_path, monkeypatch):
    monkeypatch.setattr(handoff, "RUNS", tmp_path)
    item = handoff.accepted_queue()["tasks"][0]
    queue = {"tasks": [item], "status": "SYNTHETIC_SUBSET"}
    target = tmp_path / "zenodo106_inputs_qwen"
    handoff.prepare(target, "qwen", queue)
    handoff.prepare(target, "qwen", queue)
    assert not (target / "verification").exists()
    with pytest.raises(ValueError, match="manifest differs"):
        handoff.prepare(target, "glm", queue)
    instruction = target / "matched_tasks" / item["task_id"] / "task_instruction.txt"
    instruction.write_text("SYNTHETIC tamper")
    with pytest.raises(ValueError, match="Candidate file differs"):
        handoff.verify_prepared(target, {**queue, "model_key": "qwen"})


def test_batch_selection_and_report_do_not_claim_model_calls(tmp_path):
    manifest = {
        "model_key": "qwen",
        "tasks": [
            {"task_id": "task_zenodo_1", "domain": "SYNTHETIC biology"},
            {"task_id": "task_zenodo_2", "domain": "SYNTHETIC climate"},
        ],
    }
    assert len(handoff.select_tasks(manifest, ["task_zenodo_2"], 0, 20)) == 1
    with pytest.raises(ValueError, match="duplicate"):
        handoff.select_tasks(manifest, ["task_zenodo_2", "task_zenodo_2"], 0, 20)
    task_dir = tmp_path / "task_zenodo_1"
    task_dir.mkdir()
    (task_dir / "creation-state.json").write_text(
        json.dumps(
            {
                "task_id": "task_zenodo_1",
                "model": "SYNTHETIC",
                "filter": {"state": "PASS"},
                "reference": {"state": "PASS"},
                "judge": {
                    "state": "FAILED",
                    "failure_category": "SCIENTIFIC_REJECTION",
                    "reason": "ValueError",
                },
                "evaluator": {"state": "NOT_RUN"},
            }
        )
    )
    (tmp_path / "inference-budget.json").write_text(
        json.dumps(
            {
                "reserved": 2,
                "ceiling": 20,
                "reservations": [
                    {"task": "task_zenodo_1", "stage": "filter", "maximum_calls": 1},
                    {"task": "task_zenodo_1", "stage": "judge", "maximum_calls": 1},
                ],
            }
        )
    )
    result = handoff.creation_report(manifest, tmp_path)
    assert result["total_eligible"] == 2
    assert result["scientific_rejections"] == 1
    assert result["stage4_pass"] == 0
    assert result["tasks"][0]["model_calls"]["exact"] is None
    assert result["tasks"][0]["model_calls"]["reserved_maximum"] == 2


def test_creation_only_skips_controls_on_existing_success(tmp_path, monkeypatch):
    task = tmp_path / "task_zenodo_1"
    task.mkdir()
    config = {"task_id": "task_zenodo_1"}
    identity = creation.factory.recipe_key(config)
    state = {name: {"state": "PASS", "directory": "SYNTHETIC"} for name in creation.STAGES}
    state.update(candidate_sha256=identity, backend="claude_cli", model="SYNTHETIC")
    (task / "creation-state.json").write_text(json.dumps(state))
    monkeypatch.setattr(creation, "verified_task", lambda *_: (config, None, Path("SYNTHETIC")))
    monkeypatch.setattr(creation, "controls_for", lambda *_: pytest.fail("Controls ran"))
    monkeypatch.setattr(creation, "run_stage", lambda *_: pytest.fail("Passed stage repeated"))
    args = SimpleNamespace(
        backend="claude_cli",
        model="SYNTHETIC",
        execute_models=True,
        creation_only=True,
        retry_failed=False,
        reviewed_evaluators=None,
        prepared_inputs=None,
    )
    result = creation.run_creation(tmp_path, tmp_path, task, config["task_id"], args)
    assert all(result[name]["state"] == "PASS" for name in creation.STAGES)
    assert "controls" not in result


def test_explicit_retry_preserves_failed_attempt_and_skips_passed_stage(tmp_path, monkeypatch):
    task = tmp_path / "task_zenodo_1"
    task.mkdir()
    config = {"task_id": "task_zenodo_1"}
    identity = creation.factory.recipe_key(config)
    state = {
        "filter": {"state": "PASS", "directory": "SYNTHETIC_FILTER"},
        "reference": {"state": "PASS", "directory": "SYNTHETIC_REFERENCE"},
        "judge": {
            "state": "FAILED",
            "directory": "SYNTHETIC_FIRST_JUDGE",
            "reason": "ValueError",
            "failure_category": "INVALID_MODEL_RESPONSE",
        },
        "evaluator": {"state": "NOT_RUN"},
        "candidate_sha256": identity,
        "backend": "claude_cli",
        "model": "SYNTHETIC",
    }
    (task / "creation-state.json").write_text(json.dumps(state))
    monkeypatch.setattr(creation, "verified_task", lambda *_: (config, None, Path("SYNTHETIC")))
    monkeypatch.setattr(creation, "reserve", lambda *_: True)
    seen = []
    monkeypatch.setattr(creation, "run_stage", lambda stage, *_: seen.append(stage) or {})
    args = SimpleNamespace(
        backend="claude_cli",
        model="SYNTHETIC",
        execute_models=True,
        creation_only=True,
        retry_failed=True,
        reviewed_evaluators=None,
        prepared_inputs=None,
        inference_budget=4,
    )
    result = creation.run_creation(tmp_path, tmp_path, task, config["task_id"], args)
    assert seen == ["judge", "evaluator"]
    assert result["attempt_history"]["judge"][0]["directory"] == "SYNTHETIC_FIRST_JUDGE"
    assert result["judge"]["state"] == "PASS"
    assert result["evaluator"]["state"] == "PASS"


def test_claude_trace_retains_raw_stdout_and_enforces_call_limit(tmp_path):
    trace = tmp_path / "SYNTHETIC-trace"
    wrapper = Path(creation.__file__).with_name("zenodo_claude_trace.py")
    environment = {
        **os.environ,
        "ZENODO_REAL_CLAUDE": sys.executable,
        "ZENODO_CLAUDE_TRACE": str(trace),
        "ZENODO_CLAUDE_CALL_LIMIT": "1",
    }
    command = [
        sys.executable,
        str(wrapper),
        "-c",
        "import sys; sys.stdout.buffer.write(sys.stdin.buffer.read())",
    ]
    first = subprocess.run(
        command, input=b"SYNTHETIC raw response", capture_output=True, env=environment, check=False
    )
    assert first.returncode == 0
    assert first.stdout == b"SYNTHETIC raw response"
    assert (trace / "call-01.stdout").read_bytes() == first.stdout
    assert json.loads((trace / "call-01.json").read_text())["exit_code"] == 0
    second = subprocess.run(
        command, input=b"SYNTHETIC second", capture_output=True, env=environment, check=False
    )
    assert second.returncode == 75
    assert len(list(trace.glob("call-*.started"))) == 1
