"""SYNTHETIC offline checks for the three Judge conditions."""

import json
import os
import sys
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace
from urllib.error import HTTPError

import pytest

from scripts import zenodo106_creation as handoff
from scripts import zenodo_factory_creation as creation
from scripts import zenodo_judge_condition as conditions
from scripts.zenodo_judge_verdict import extract_final_verdict

WORKFLOW = Path(
    os.environ.get(
        "D3_WORKFLOW", Path(__file__).resolve().parents[1] / "external/D3-Gym-creation/workflow"
    )
)


def test_original_prompt_is_pinned_and_relaxed_has_strict_schema():
    if not (WORKFLOW / "judge_results.py").is_file():
        pytest.skip("Pinned D3-Gym checkout is optional for this offline test")
    original = creation.original_judge_prompt(WORKFLOW)
    assert creation.factory.batch.sha(original.encode()) == (
        "6d31cf13048b2ec425288561d52858c2b2e45926b3f7c96432c855b2273bbd12"
    )
    assert conditions.RELAXED_VERSION == "zenodo-relaxed-v1"
    assert "previews are excerpts" in conditions.RELAXED_SYSTEM.lower()
    assert '"valid": true|false' in conditions.RELAXED_SYSTEM
    assert original != conditions.RELAXED_SYSTEM
    with pytest.raises(ValueError, match="exactly one verdict"):
        extract_final_verdict(
            '{"valid": false, "reason": "SYNTHETIC", "confidence": 0.5}\n'
            '{"valid": true, "reason": "SYNTHETIC", "confidence": 1}'
        )
    good = '{"valid": true, "reason": "SYNTHETIC", "confidence": 1}'
    assert conditions.parse_relaxed_verdict(good) == (True, "SYNTHETIC", 1)
    assert conditions.parse_relaxed_verdict("SYNTHETIC prose\n" + good)[0] is False
    assert conditions.parse_relaxed_verdict("```json\n" + good + "\n```")[0] is False


def test_original_stage_routing_is_unchanged_and_relaxed_is_local(tmp_path):
    state = {
        "task_id": "task_zenodo_1",
        "reference": {"directory": str(tmp_path / "SYNTHETIC-reference")},
        "judge": {
            "directory": str(tmp_path / "SYNTHETIC-judge"),
            "input_sha256": "SYNTHETIC-reference-hash",
        },
    }
    args = SimpleNamespace(
        backend="claude_cli",
        model="qwen-SYNTHETIC",
        workflow=WORKFLOW,
        judge_mode="original",
        judge_model=None,
    )
    original = creation.stage_command("judge", tmp_path, tmp_path, args, state)
    assert original[1] == "run_d3_creation_workflow.py"
    assert original[original.index("--judge-engine") + 1] == "claude_cli:qwen-SYNTHETIC"
    args.judge_mode = "relaxed"
    relaxed = creation.stage_command("judge", tmp_path, tmp_path, args, state)
    assert relaxed[1].endswith("scripts/zenodo_judge_condition.py")
    assert relaxed[relaxed.index("--mode") + 1] == "relaxed"
    args.judge_mode = "closed"
    args.judge_model = "gpt-SYNTHETIC"
    args.judge_provider = "openai"
    closed = creation.stage_command("judge", tmp_path, tmp_path, args, state)
    evaluator = creation.stage_command("evaluator", tmp_path, tmp_path, args, state)
    assert closed[closed.index("--model") + 1] == "gpt-SYNTHETIC"
    assert closed[closed.index("--reference-sha256") + 1] == "SYNTHETIC-reference-hash"
    assert evaluator[evaluator.index("--eval-engine") + 1] == "claude_cli:qwen-SYNTHETIC"


def test_closed_endpoint_ignores_inherited_alibaba_base_url(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "SYNTHETIC-key")
    monkeypatch.setenv("OPENAI_BASE_URL", "https://SYNTHETIC-alibaba.invalid/v1")
    captured = {}

    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def read(self, _limit):
            return json.dumps(
                {
                    "model": "gpt-SYNTHETIC",
                    "id": "SYNTHETIC-id",
                    "choices": [
                        {
                            "message": {
                                "content": (
                                    '{"valid": true, "reason": "SYNTHETIC generated code: '
                                    'print(123)", "confidence": 1}'
                                )
                            }
                        }
                    ],
                    "usage": {"prompt_tokens": 3, "completion_tokens": 4},
                }
            ).encode()

    class Opener:
        def open(self, request, timeout):
            captured["url"] = request.full_url
            captured["headers"] = request.headers
            captured["body"] = json.loads(request.data)
            return Response()

    monkeypatch.setattr(conditions, "build_opener", lambda *_: Opener())
    engine = conditions.ClosedEngine("openai", "gpt-SYNTHETIC", tmp_path)
    result = engine.respond(
        [{"content": "SYNTHETIC system"}, {"content": [{"type": "text", "text": "SYNTHETIC user"}]}]
    )
    assert captured["url"] == conditions.ENDPOINTS["openai"]
    assert "SYNTHETIC-alibaba" not in str(captured)
    assert captured["body"]["model"] == "gpt-SYNTHETIC"
    assert result[1:3] == (3, 4)
    assert json.loads(result[0])["valid"] is True
    assert "print(123)" not in result[0]
    assert not (tmp_path / "call-01.stdout").exists()
    assert "print(123)" not in (tmp_path / "call-01.json").read_text()


def test_closed_response_rejects_multiple_objects_without_retaining_content():
    verdict, status = conditions.closed_verdict(
        '{"valid": false, "reason": "SYNTHETIC code", "confidence": 0.5}'
        '{"valid": true, "reason": "SYNTHETIC prompt", "confidence": 1}'
    )
    assert status == "INVALID_RESPONSE"
    assert verdict["valid"] is False
    assert "SYNTHETIC" not in json.dumps(verdict)


def test_closed_http_error_body_is_not_retained(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "SYNTHETIC-key")

    class Opener:
        def open(self, request, timeout):
            raise HTTPError(
                request.full_url, 429, "SYNTHETIC error", {}, BytesIO(b"SYNTHETIC generated prompt")
            )

    monkeypatch.setattr(conditions, "build_opener", lambda *_: Opener())
    engine = conditions.ClosedEngine("openai", "gpt-SYNTHETIC", tmp_path)
    with pytest.raises(RuntimeError, match="HTTP 429"):
        engine.respond(
            [
                {"content": "SYNTHETIC system"},
                {"content": [{"type": "text", "text": "SYNTHETIC user"}]},
            ]
        )
    assert not (tmp_path / "call-01.stdout").exists()
    assert "generated prompt" not in (tmp_path / "call-01.json").read_text()


def test_closed_upstream_log_is_reduced_to_validation_provenance(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "SYNTHETIC-key")
    output = tmp_path / "closed"
    trace = tmp_path / "trace"
    task_id = "task_zenodo_1"

    def fake_main():
        (output / "logs").mkdir(parents=True)
        trace.mkdir()
        (trace / "call-01.json").write_text(
            json.dumps({"timestamp": "2026-12-07T00:00:00+00:00", "verdict": "REJECT"})
        )
        (output / "logs" / f"{task_id}_judge.json").write_text(
            json.dumps(
                {
                    "task": task_id,
                    "valid": False,
                    "reason": "SYNTHETIC generated code print(123)",
                    "confidence": 0.8,
                    "raw_response": "SYNTHETIC generated prompt",
                }
            )
        )

    monkeypatch.setitem(
        sys.modules,
        "judge_results",
        SimpleNamespace(main=fake_main, JUDGE_SYSTEM="SYNTHETIC original prompt"),
    )
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "zenodo_judge_condition.py",
            "--mode",
            "closed",
            "--workflow",
            str(tmp_path),
            "--input-dir",
            str(tmp_path),
            "--output-dir",
            str(output),
            "--model",
            "gpt-SYNTHETIC",
            "--provider",
            "openai",
            "--trace-dir",
            str(trace),
            "--task-id",
            task_id,
            "--reference-sha256",
            "SYNTHETIC-reference",
        ],
    )
    conditions.main()
    saved = (output / "logs" / f"{task_id}_judge.json").read_text()
    provenance = json.loads((output / "validation-provenance.json").read_text())
    assert "SYNTHETIC generated" not in saved
    assert "raw_response" not in saved
    assert provenance["verdict"] == "REJECT"
    assert provenance["reference_sha256"] == "SYNTHETIC-reference"
    assert provenance["manual_review_status"] == "NOT_REVIEWED"


def test_condition_change_rejects_existing_state_without_edit(tmp_path, monkeypatch):
    task = tmp_path / "task_zenodo_1"
    task.mkdir()
    config = {"task_id": "task_zenodo_1"}
    old = {
        "task_id": "task_zenodo_1",
        "backend": "claude_cli",
        "model": "qwen-SYNTHETIC",
        "candidate_sha256": creation.factory.recipe_key(config),
        "judge_condition": {"mode": "relaxed", "model": "qwen-SYNTHETIC"},
    }
    path = task / "creation-state.json"
    path.write_text(json.dumps(old))
    before = path.read_bytes()
    monkeypatch.setattr(creation, "verified_task", lambda *_: (config, None, tmp_path))
    args = SimpleNamespace(
        backend="claude_cli",
        model="qwen-SYNTHETIC",
        judge_mode="closed",
        judge_model="gpt-SYNTHETIC",
        judge_condition={"mode": "closed", "model": "gpt-SYNTHETIC"},
        execute_models=False,
        prepared_inputs=None,
    )
    with pytest.raises(ValueError, match="Judge condition changed"):
        creation.run_creation(tmp_path, tmp_path, task, config["task_id"], args)
    assert path.read_bytes() == before


def test_closed_cache_requires_same_task_input_and_sanitized_positive_verdict(
    tmp_path, monkeypatch
):
    monkeypatch.setattr(creation.factory, "ROOT", tmp_path)
    task_id = "task_zenodo_1"
    source = tmp_path / "experiments/runs/source"
    (source / "logs").mkdir(parents=True)
    (source / task_id).mkdir()
    receipt = {
        "task": task_id,
        "valid": True,
        "confidence": 1.0,
        "reason": "Closed validation decision",
    }
    (source / "logs" / f"{task_id}_judge.json").write_text(json.dumps(receipt))
    (source / "validation-provenance.json").write_text(
        json.dumps(
            {
                "version": "closed-validation-v1",
                "task_id": task_id,
                "judge_model": "gpt-SYNTHETIC",
                "reference_sha256": "SYNTHETIC-a",
                "judge_provider": "openai",
                "prompt_sha256": "SYNTHETIC-prompt",
                "verdict": "PASS",
                "manual_review_status": "NOT_REVIEWED",
            }
        )
    )
    cache = tmp_path / "cache.json"
    condition = {
        "model": "gpt-SYNTHETIC",
        "provider": "openai",
        "prompt_sha256": "SYNTHETIC-prompt",
    }
    cache.write_text(
        json.dumps(
            {
                "version": "closed-validation-v1",
                "task_id": task_id,
                "input_sha256": "SYNTHETIC-a",
                "condition": condition,
                "valid": True,
                "source": str(source),
                "tree_sha256": creation.tree_fingerprint(source),
            }
        )
    )
    with pytest.raises(ValueError, match="identity"):
        creation.cached_judge(cache, tmp_path / "out", task_id, "SYNTHETIC-b", condition)
    with pytest.raises(ValueError, match="identity"):
        creation.cached_judge(cache, tmp_path / "out", "task_zenodo_2", "SYNTHETIC-a", condition)
    copied = creation.cached_judge(cache, tmp_path / "out", task_id, "SYNTHETIC-a", condition)
    assert copied["cache_reused"] == str(cache)
    assert (tmp_path / "out/step3_validated/logs" / f"{task_id}_judge.json").is_file()
    legacy = json.loads(cache.read_text())
    legacy.pop("version")
    cache.write_text(json.dumps(legacy))
    with pytest.raises(ValueError, match="identity"):
        creation.cached_judge(cache, tmp_path / "out", task_id, "SYNTHETIC-a", condition)
    legacy["version"] = "closed-validation-v1"
    cache.write_text(json.dumps(legacy))
    receipt["valid"] = False
    (source / "logs" / f"{task_id}_judge.json").write_text(json.dumps(receipt))
    with pytest.raises(ValueError, match="artifact changed"):
        creation.cached_judge(cache, tmp_path / "out", task_id, "SYNTHETIC-a", condition)


def test_separate_provider_call_budget_and_permission_queue(tmp_path):
    assert creation.reserve(tmp_path, 1, 4, "task_zenodo_1", "filter")
    assert creation.reserve(tmp_path, 1, 4, "task_zenodo_1", "judge", "openai", 1)
    assert not creation.reserve(tmp_path, 1, 4, "task_zenodo_2", "judge", "openai", 1)
    assert creation.reserve(tmp_path, 1, 4, "task_zenodo_2", "evaluator")
    queue = handoff.accepted_queue()
    assert queue["eligible_total"] == 106
    assert queue["permission_pending_total"] == 6


def test_closed_driver_environment_drops_other_provider_credentials(tmp_path, monkeypatch):
    monkeypatch.setenv("ALIBABA_CLOUD_API_KEY", "SYNTHETIC-alibaba")
    monkeypatch.setenv("DASHSCOPE_API_KEY", "SYNTHETIC-dashscope")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "SYNTHETIC-anthropic")
    monkeypatch.setenv("OPENAI_BASE_URL", "https://SYNTHETIC.invalid")
    monkeypatch.setenv("OPENAI_API_KEY", "SYNTHETIC-openai")
    observed = {}

    class Process:
        def wait(self, timeout):
            return 0

    def start(*_args, **kwargs):
        observed.update(kwargs["env"])
        return Process()

    monkeypatch.setattr(creation.subprocess, "Popen", start)
    creation.bounded_cli(["SYNTHETIC-command"], tmp_path, tmp_path, 1, closed_provider="openai")
    assert observed["OPENAI_API_KEY"] == "SYNTHETIC-openai"
    for key in (
        "ALIBABA_CLOUD_API_KEY",
        "DASHSCOPE_API_KEY",
        "ANTHROPIC_API_KEY",
        "OPENAI_BASE_URL",
    ):
        assert key not in observed
