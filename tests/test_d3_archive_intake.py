"""SYNTHETIC offline checks for the curator ZIP intake."""

import base64
import json
import os
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace
from zipfile import ZipFile

import pytest

from scripts import d3_archive_intake as intake
from scripts import zenodo_factory_creation as creation


def test_synthetic_archive_path_is_configurable(tmp_path, monkeypatch):
    archive = tmp_path / "SYNTHETIC-curator.zip"
    archive.write_bytes(b"SYNTHETIC archive identity fixture")
    monkeypatch.setattr(intake, "SHA256", intake.digest(archive.read_bytes()))
    assert intake.archive_identity(archive) == intake.SHA256


def test_synthetic_permission_rules():
    public = {
        "source_url": "https://example.org/SYNTHETIC",
        "source_code_terms": "PROJECT_AUTHORED_REFERENCE",
    }
    attribution = {
        "license": "NOAA_CDR_OPEN_DATA",
        "terms_url": "https://example.org/SYNTHETIC-terms",
    }
    assert intake._permission("task_noaa_SYNTHETIC", public, attribution) == (
        "ELIGIBLE_PUBLIC_TERMS"
    )
    assert intake._permission("task_noaa_SYNTHETIC", public, None) == ("BLOCKED_MISSING_DATA_TERMS")
    assert intake._permission(
        "task_noaa_SYNTHETIC", public, {**attribution, "license": "RESTRICTED"}
    ) == ("BLOCKED_DATA_RIGHTS")
    assert (
        intake._permission(
            "task_noaa_SYNTHETIC",
            {**public, "source_code_notices": {"LICENSE": "SYNTHETIC"}},
            attribution,
        )
        == "BLOCKED_CODE_NOTICE_REVIEW"
    )
    assert intake._permission(
        "task_noaa_SYNTHETIC",
        {**public, "training_permission_status": "PENDING_INSTITUTIONAL_PERMISSION"},
        attribution,
    ) == ("BLOCKED_INSTITUTIONAL_PERMISSION")


def test_synthetic_live_gate_precedes_preparation():
    index = {"eligible": [{"task_id": "task_noaa_synthetic"}]}
    args = SimpleNamespace(execute=True, external_inference_authorized=False)
    with pytest.raises(ValueError, match="external inference authorization"):
        intake.run(index, 0, args)


def test_synthetic_single_task_run_selection():
    index = {
        "eligible": [{"task_id": "task_noaa_synthetic_one"}, {"task_id": "task_noaa_synthetic_two"}]
    }
    assert intake.run_selection(index, 0, "task_noaa_synthetic_one") == [index["eligible"][0]]
    assert len(intake.run_selection(index, 0)) == 2
    with pytest.raises(ValueError, match="not eligible in the selected batch"):
        intake.run_selection(index, 0, "task_noaa_synthetic_other")


def test_synthetic_parallel_budget_reservations_are_atomic(tmp_path):
    with ThreadPoolExecutor(max_workers=8) as pool:
        outcomes = list(
            pool.map(
                lambda n: creation.reserve(tmp_path, 1, 5, f"task_noaa_synthetic_{n}", "filter"),
                range(20),
            )
        )
    ledger = json.loads((tmp_path / "inference-budget.json").read_text())
    assert sum(outcomes) == ledger["reserved"] == len(ledger["reservations"]) == 5
    assert len({row["task"] for row in ledger["reservations"]}) == 5


def test_synthetic_two_workers_reuse_passed_task_without_new_calls(tmp_path, monkeypatch):
    task_id = "task_noaa_synthetic_reuse"
    root = tmp_path / "SYNTHETIC-run"
    task = root / task_id
    task.mkdir(parents=True)
    prepared = tmp_path / "SYNTHETIC-prepared"
    (prepared / "matched_tasks" / task_id).mkdir(parents=True)
    filter_dir = task / "filter-SYNTHETIC"
    reference_dir = task / "reference-SYNTHETIC"
    judge_dir = task / "judge-SYNTHETIC"
    eval_dir = task / "evaluator-SYNTHETIC"
    for directory in (filter_dir, reference_dir, judge_dir, eval_dir):
        directory.mkdir()
    verdict = judge_dir / "step3_validated/logs" / f"{task_id}_judge.json"
    verdict.parent.mkdir(parents=True)
    verdict.write_text('{"SYNTHETIC":true}')
    raw = eval_dir / "raw_generated/eval_script.py"
    final = eval_dir / "step4_final" / task_id / "eval_script.py"
    for path in (raw, final):
        path.parent.mkdir(parents=True)
        path.write_text("# SYNTHETIC evaluator\n")
    digest = creation.factory.batch.sha
    state = {
        "task_id": task_id,
        "backend": "claude_cli",
        "model": "qwen3.7-plus",
        "candidate_sha256": "SYNTHETIC-candidate",
        "judge_condition": {"mode": "closed", "model": "gpt-6-sol"},
        "filter": {
            "state": "PASS",
            "directory": str(filter_dir),
            "verdict_sha256": "SYNTHETIC-verdict",
        },
        "reference": {"state": "PASS", "directory": str(reference_dir)},
        "judge": {
            "state": "PASS",
            "directory": str(judge_dir),
            "input_sha256": "SYNTHETIC-input",
            "verdict_sha256": digest(verdict.read_bytes()),
        },
        "evaluator": {
            "state": "PASS",
            "directory": str(eval_dir),
            "raw_evaluator": str(raw),
            "raw_evaluator_sha256": digest(raw.read_bytes()),
            "judge_verdict_sha256": digest(verdict.read_bytes()),
        },
    }
    record = task / "creation-state.json"
    record.write_text(json.dumps(state))
    monkeypatch.setattr(creation.factory, "recipe_key", lambda _config: "SYNTHETIC-candidate")
    monkeypatch.setattr(creation.factory.batch, "checked_payload", lambda *_: None)
    monkeypatch.setattr(creation.factory.batch, "verify_filtered", lambda *_: "SYNTHETIC-verdict")
    monkeypatch.setattr(intake, "verify_reference", lambda *_: None)
    monkeypatch.setattr(creation, "judge_input_fingerprint", lambda *_: "SYNTHETIC-input")
    monkeypatch.setattr(
        creation, "run_stage", lambda *_: pytest.fail("Passed stage was executed again")
    )
    args = SimpleNamespace(
        archive_intake=True,
        intake_configs={task_id: {"task_id": task_id}},
        prepared_inputs=prepared,
        backend="claude_cli",
        model="qwen3.7-plus",
        judge_condition=state["judge_condition"],
        execute_models=True,
        retry_failed=False,
        creation_only=True,
        reference_baseline=None,
    )
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(
            pool.map(lambda _: creation.create_task(prepared, root, task_id, args), range(2))
        )
    assert results == [state, state]
    assert json.loads(record.read_text()) == state
    assert not (root / "inference-budget.json").exists()
    final.write_text("# SYNTHETIC tampered evaluator\n")
    with pytest.raises(ValueError, match="Passed evaluator artifact changed"):
        creation.create_task(prepared, root, task_id, args)
    assert json.loads(record.read_text()) == state


def test_synthetic_parallel_evaluator_logs_are_isolated(tmp_path):
    workflow = tmp_path / "SYNTHETIC-workflow"
    workflow.mkdir()
    (workflow / "run_d3_creation_workflow.py").write_text(
        "from pathlib import Path\n"
        "Path('planner_coder_logs').mkdir()\n"
        "Path('planner_coder_logs/evaluation_plans_same_second.json').write_text('SYNTHETIC')\n"
    )
    (workflow / "generate_eval_scripts.py").write_text("# SYNTHETIC\n")
    (workflow / "engine").mkdir()
    (workflow / "utils").mkdir()
    targets = [tmp_path / f"SYNTHETIC-attempt-{n}" for n in range(4)]
    for target in targets:
        target.mkdir()

    def launch(target):
        workdir = creation.isolated_evaluator_workflow(workflow, target)
        return subprocess.run(
            [sys.executable, "run_d3_creation_workflow.py"],
            cwd=workdir,
            capture_output=True,
            check=False,
        )

    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(launch, targets))
    assert all(result.returncode == 0 for result in results)
    assert all(
        (target / "workflow/planner_coder_logs/evaluation_plans_same_second.json").read_text()
        == "SYNTHETIC"
        for target in targets
    )
    assert not (workflow / "planner_coder_logs").exists()


def test_synthetic_four_claude_trace_sessions_keep_outputs_separate(tmp_path):
    real = tmp_path / "SYNTHETIC-claude"
    real.write_text("#!/bin/sh\ncat\n")
    real.chmod(0o700)
    shim = creation.factory.ROOT / "scripts/zenodo_claude_trace.py"

    def call(number):
        trace = tmp_path / f"SYNTHETIC-trace-{number}"
        environment = {
            **os.environ,
            "ZENODO_REAL_CLAUDE": str(real),
            "ZENODO_CLAUDE_TRACE": str(trace),
            "ZENODO_CLAUDE_CALL_LIMIT": "1",
        }
        result = subprocess.run(
            [sys.executable, str(shim)],
            input=f"SYNTHETIC-{number}\n".encode(),
            env=environment,
            capture_output=True,
            check=False,
        )
        return trace, result

    with ThreadPoolExecutor(max_workers=4) as pool:
        outcomes = list(pool.map(call, range(4)))
    for number, (trace, result) in enumerate(outcomes):
        expected = f"SYNTHETIC-{number}\n".encode()
        assert result.returncode == 0 and result.stdout == expected
        assert (trace / "call-01.stdout").read_bytes() == expected
        assert json.loads((trace / "call-01.json").read_text())["exit_code"] == 0
        assert len(list(trace.glob("call-*.json"))) == 1


def test_synthetic_completed_interrupted_evaluator_is_frozen_without_a_call(tmp_path):
    task_id = "task_noaa_synthetic_interrupted"
    target = tmp_path / "evaluator-SYNTHETIC"
    generated = target / "step4_final" / task_id / "eval_script.py"
    generated.parent.mkdir(parents=True)
    generated.write_text("# SYNTHETIC complete evaluator\n")
    target.joinpath("driver.log").write_text(
        "[OK] Step 4: Generate Eval Scripts (3.0s)\n"
        "Pipeline complete in 3.0s\n"
        f"Final output: {target / 'step4_final'}\n"
    )
    trace = target / "raw_model_responses"
    trace.mkdir()
    for number in (1, 2):
        (trace / f"call-{number:02d}.started").write_text("SYNTHETIC")
        (trace / f"call-{number:02d}.json").write_text('{"exit_code":0}')
        (trace / f"call-{number:02d}.stdout").write_text("SYNTHETIC response")
    recovered = creation.completed_interrupted_evaluator(target, task_id)
    assert recovered["reconciled_after_interruption"] is True
    assert (target / "raw_generated/eval_script.py").read_bytes() == generated.read_bytes()
    (trace / "call-02.json").write_text('{"exit_code":1}')
    assert creation.completed_interrupted_evaluator(target, task_id) is None


def test_synthetic_archive_codex_judges_do_not_overlap(tmp_path, monkeypatch):
    (tmp_path / "experiments/runs").mkdir(parents=True)
    monkeypatch.setattr(creation.factory, "ROOT", tmp_path)
    monkeypatch.setattr(creation, "judge_input_fingerprint", lambda *_: "SYNTHETIC-hash")
    active = 0
    maximum = 0
    monitor = threading.Lock()
    condition = {"prompt_sha256": "SYNTHETIC-prompt"}
    args = SimpleNamespace(
        archive_intake=True,
        judge_provider="codex_cli_chatgpt",
        judge_mode="closed",
        judge_model="gpt-6-sol",
        backend="claude_cli",
        model="qwen3.7-plus",
        workflow=tmp_path,
        model_timeout=120,
        judge_condition=condition,
    )

    def synthetic_bounded_cli(
        _command, _workflow, target, _timeout, stage=None, closed_provider=None
    ):
        nonlocal active, maximum
        assert closed_provider == "codex_cli_chatgpt"
        with monitor:
            active += 1
            maximum = max(maximum, active)
        time.sleep(0.03)
        task_id = target.name
        folder = target / "step3_validated"
        (folder / "logs").mkdir(parents=True)
        (folder / task_id).mkdir()
        (folder / "logs" / f"{task_id}_judge.json").write_text(
            json.dumps(
                {
                    "task": task_id,
                    "valid": True,
                    "reason": "SYNTHETIC pass",
                    "confidence": 1.0,
                }
            )
        )
        (folder / "validation-provenance.json").write_text(
            json.dumps(
                {
                    "version": "closed-validation-v1",
                    "task_id": task_id,
                    "judge_model": "gpt-6-sol",
                    "judge_provider": "codex_cli_chatgpt",
                    "cli_version": "0.155.1",
                    "prompt_sha256": "SYNTHETIC-prompt",
                    "reference_sha256": "SYNTHETIC-hash",
                    "manual_review_status": "NOT_REVIEWED",
                    "timestamp": "SYNTHETIC-time",
                    "verdict": "PASS",
                }
            )
        )
        with monitor:
            active -= 1

    monkeypatch.setattr(creation, "bounded_cli", synthetic_bounded_cli)

    def run_one(number):
        task_id = f"task_noaa_synthetic_{number}"
        target = tmp_path / task_id
        target.mkdir()
        state = {
            "task_id": task_id,
            "reference": {"directory": str(tmp_path / "SYNTHETIC-reference")},
            "judge": {"state": "STARTED"},
        }
        return creation.run_stage(
            "judge", target, tmp_path, {"task_id": task_id}, tmp_path, None, state, args
        )

    with ThreadPoolExecutor(max_workers=4) as pool:
        outcomes = list(pool.map(run_one, range(4)))
    assert maximum == 1
    assert all(row["confidence"] == 1.0 for row in outcomes)


def test_synthetic_archive_paths_and_batch_resume(tmp_path, monkeypatch):
    zip_path = tmp_path / "SYNTHETIC.zip"
    task = "task_noaa_synthetic"
    content = {
        "gold_program.py": b"print('SYNTHETIC')\n",
        "task_instruction.txt": b"SYNTHETIC instruction\n",
        "benchmark/datasets/input.csv": b"x\n1\n",
        "computation.json": b"{}\n",
    }
    with ZipFile(zip_path, "w") as z:
        for name, data in content.items():
            z.writestr(f"matched_tasks/{task}/{name}", data)
    monkeypatch.setattr(intake, "INPUTS", tmp_path / "inputs")
    row = {
        "task_id": task,
        "status": "ELIGIBLE_PUBLIC_TERMS",
        "files": {n: {"bytes": len(data)} for n, data in content.items()},
    }
    index = {"version": "SYNTHETIC", "archive_sha256": "SYNTHETIC", "eligible": [row]}
    path = intake.prepare(index, 0, zip_path)
    assert intake.prepare(index, 0, zip_path) == path
    assert (path / "matched_tasks" / task / "computation.json").read_bytes() == b"{}\n"
    assert not (path / "matched_tasks" / task / "provenance.json").exists()
    with pytest.raises(ValueError, match="multiple of 20"):
        intake.selection(index, 1)
    with ZipFile(zip_path, "a") as z:
        z.writestr("../SYNTHETIC-escape", b"bad")
    with ZipFile(zip_path) as z:
        with pytest.raises(ValueError, match="Unsafe"):
            intake._members(z)


def test_synthetic_docker_reference_handoff_without_docker(tmp_path, monkeypatch):
    task = "task_noaa_synthetic"
    source = tmp_path / "source"
    source.mkdir()
    for name, data in {
        "gold_program.py": b"pass\n",
        "task_instruction.txt": b"SYNTHETIC\n",
        "benchmark/datasets/input.csv": b"x\n1\n",
    }.items():
        path = source / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    config = {
        "task_id": task,
        "files": {
            name: {"bytes": path.stat().st_size, "sha256": intake.digest(path.read_bytes())}
            for path in source.rglob("*")
            if path.is_file()
            for name in [path.relative_to(source).as_posix()]
        },
    }
    body = b'{"SYNTHETIC":true}\n'
    response = json.dumps(
        {
            "outputs": {"result.json": base64.b64encode(body).decode()},
            "sha256": {"result.json": intake.digest(body)},
        }
    ).encode()
    calls = []

    def mock_run(command, **_kwargs):
        calls.append(command)
        return SimpleNamespace(returncode=0, stdout=response)

    monkeypatch.setattr(intake.subprocess, "run", mock_run)
    monkeypatch.setattr(intake, "reference_image", lambda: intake.factory.batch.IMAGE)
    target = tmp_path / "reference"
    result = intake.execute_reference(config, source, target, 10)
    assert len(calls) == 2
    assert all("--network=none" in call and "--read-only" in call for call in calls)
    assert result["oracle_status"] == "NOT_AVAILABLE"
    assert (target / "step2_executed" / task / "pred_results/result.json").read_bytes() == body
    assert (
        target / "step2_executed" / task / "benchmark/eval_programs/gold_results/result.json"
    ).read_bytes() == body
    (target / "step2_executed" / task / "pred_results/result.json").write_bytes(
        b'{"SYNTHETIC":false}\n'
    )
    with pytest.raises(ValueError, match="Reference outputs differ"):
        intake.verify_reference(config, target)


def test_synthetic_pinned_docker_image_id_fallback(monkeypatch):
    pinned = intake.factory.batch.IMAGE
    image_id = "sha256:" + pinned.rsplit("sha256:", 1)[1]
    calls = []

    def mock_run(command, **_kwargs):
        calls.append(command[-1])
        if command[-1] == pinned:
            return SimpleNamespace(returncode=1, stderr="No such image", stdout="")
        details = [
            {"Id": image_id, "RepoDigests": [pinned], "Os": "linux", "Architecture": "amd64"}
        ]
        return SimpleNamespace(returncode=0, stderr="", stdout=json.dumps(details))

    monkeypatch.setattr(intake.subprocess, "run", mock_run)
    assert intake.reference_image() == image_id
    assert calls == [pinned, image_id]
    assert image_id in intake._docker_command("/SYNTHETIC/task", 10)


def test_synthetic_pinned_docker_image_rejects_wrong_identity(monkeypatch):
    pinned = intake.factory.batch.IMAGE

    def mock_run(command, **_kwargs):
        if command[-1] == pinned:
            return SimpleNamespace(returncode=1, stderr="No such image", stdout="")
        details = [
            {
                "Id": "sha256:" + "0" * 64,
                "RepoDigests": [pinned],
                "Os": "linux",
                "Architecture": "amd64",
            }
        ]
        return SimpleNamespace(returncode=0, stderr="", stdout=json.dumps(details))

    monkeypatch.setattr(intake.subprocess, "run", mock_run)
    with pytest.raises(ValueError, match="image ID does not match"):
        intake.reference_image()
