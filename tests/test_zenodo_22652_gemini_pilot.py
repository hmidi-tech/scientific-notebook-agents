"""Offline SYNTHETIC regression tests for the Zenodo 22652 direct Gemini pilot."""

import hashlib
import json
import stat
import subprocess

import pytest

from scientific_notebook_agents.agents.process import BackendError
from scripts import zenodo_22652_gemini_pilot as pilot

SYNTHETIC_PLAN = {
    "method": "per_scalar_absolute_relative_tolerance",
    "atol": 1e-12,
    "rtol": 1e-12,
    "steps": [
        "SYNTHETIC load gold and predicted JSON",
        "SYNTHETIC validate schema and ordering",
        "SYNTHETIC check per-scalar tolerance",
    ],
}

SYNTHETIC_EVALUATOR = """
from pathlib import Path

def eval():
    pred = Path("pred_results/kinematics.json")
    gold = Path("benchmark/eval_programs/gold_results/kinematics.json")
    if not pred.is_file() or not gold.is_file():
        return False, "SYNTHETIC missing file"
    return pred.read_bytes() == gold.read_bytes(), "SYNTHETIC exact match"
""".strip()


def _stream_json(text: str, *, extra_events: list[dict] | None = None) -> bytes:
    events = [
        {"type": "system", "subtype": "init", "model": pilot.MODEL},
        *(extra_events or []),
        {
            "type": "result",
            "status": "SUCCESS",
            "isError": False,
            "exitCode": 0,
            "turns": 1,
            "durationMs": 1250,
            "sessionId": "SYNTHETIC-session",
            "response": text,
            "usage": {
                "input_tokens": 120,
                "output_tokens": 45,
                "thinking_tokens": 10,
                "cache_read_tokens": 0,
                "total_tokens": 175,
            },
        },
    ]
    return ("\n".join(json.dumps(item) for item in events) + "\n").encode("utf-8")


def _require_archives():
    required = (
        pilot.followup.CODEX_RUN / "stage1_receipt.json",
        pilot.followup.ARCHIVE / "stage2_rehearsal.json",
        pilot.followup.PILOT / "protocol.json",
        pilot.PROJECT / "external/D3-Gym-codex/.git",
    )
    if any(not path.exists() for path in required):
        pytest.skip("Requires local Stage 1/2 archives, pilot protocol, and pinned D3-Gym")


@pytest.fixture
def prepared_pilot(tmp_path, monkeypatch):
    _require_archives()
    fake_agy = tmp_path / "SYNTHETIC-agy"
    fake_agy.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    fake_agy.chmod(0o700)
    monkeypatch.setattr(pilot, "AGY_BINARY", fake_agy)
    monkeypatch.setattr(pilot, "AGY_SHA256", hashlib.sha256(fake_agy.read_bytes()).hexdigest())

    def fake_diag(args, *, cwd, timeout=15):
        if args == ["--version"]:
            return subprocess.CompletedProcess(args, 0, stdout=f"{pilot.AGY_VERSION}\n", stderr="")
        if args == ["models"]:
            return subprocess.CompletedProcess(
                args, 0, stdout=f"{pilot.MODEL}  Gemini 4 Hydrogen (High)\n", stderr=""
            )
        if args[-2:] == ["mcp", "list"]:
            if "--settings" in args:
                settings_file = args[args.index("--settings") + 1]
                data = json.loads(open(settings_file, encoding="utf-8").read())
                if "SYNTHETIC_unknown_setting" in data:
                    return subprocess.CompletedProcess(
                        args,
                        1,
                        stdout="",
                        stderr='Error: --settings: unknown setting "SYNTHETIC_unknown_setting"',
                    )
            return subprocess.CompletedProcess(
                args, 0, stdout="No MCP servers configured.\n", stderr=""
            )
        if args == ["plugin", "list"]:
            return subprocess.CompletedProcess(args, 0, stdout="No plugins installed.\n", stderr="")
        raise AssertionError(f"Unexpected agy call: {args}")

    monkeypatch.setattr(pilot, "_run_agy_diag", fake_diag)
    monkeypatch.setattr(
        pilot.evaluator,
        "inspect_evaluator_environment",
        lambda _probe: {
            "docker": ["/usr/bin/docker"],
            "image": {
                "id": "sha256:1aaa65a85fda306ffb8b910824d4e93bdce61e212c7e87168123ea3073b41a1a",
                "reference": pilot.evaluator.IMAGE_REFERENCE,
                "platform": "linux/amd64",
                "repo_digests": [],
            },
            "seccomp": "name=seccomp,profile=builtin",
        },
    )

    run_dir = tmp_path / "SYNTHETIC-gemini-pilot"
    pilot.prepare(run_dir)
    return run_dir


def test_prepare_and_verify_isolate_roles_and_preserve_treatment_label(prepared_pilot):
    plan = json.loads((prepared_pilot / "preflight.json").read_bytes())
    assert plan["treatment_label"] == "agy_cli_google_ai_pro / DIRECT_GEMINI_CURATOR_PILOT"
    assert plan["transport"] == "agy_cli_google_ai_pro"
    assert plan["model"] == "gemini-4-hydrogen-high"
    assert plan["real_stage3_status"] == "NOT_RUN"
    assert plan["real_stage4_status"] == "NOT_RUN"
    assert plan["evaluator_execution_status"] == "NOT_RUN"
    assert stat.S_IMODE((prepared_pilot / "transport/settings.json").stat().st_mode) == 0o600
    for role in pilot.ROLES:
        role_cwd = prepared_pilot / "transport" / role
        assert stat.S_IMODE(role_cwd.stat().st_mode) == 0o700
        assert not any(role_cwd.iterdir())
        assert (prepared_pilot / "commands" / f"{role}.sh").is_file()

    verified = pilot.verify(prepared_pilot)
    assert verified["live_model_calls"] == 0
    assert verified["agy_isolation"]["status"] == "OFFLINE_VERIFIED"
    assert verified["agy_isolation"]["settings_schema_enforced"] is True
    assert verified["docker_environment"]["seccomp"] == "name=seccomp,profile=builtin"


def test_parse_agy_output_rejects_malformed_and_tool_events():
    with pytest.raises(ValueError, match="empty"):
        pilot.parse_agy_output(b"")
    with pytest.raises(ValueError, match="terminal result"):
        pilot.parse_agy_output(b'{"type": "system"}\n')
    with pytest.raises(BackendError, match="UNEXPECTED_TOOL"):
        pilot.parse_agy_output(
            _stream_json(
                '{"valid": true}',
                extra_events=[{"type": "tool_call", "toolName": "read_file"}],
            )
        )
    with pytest.raises(ValueError, match="multi-turn"):
        pilot.parse_agy_output(
            json.dumps(
                {
                    "status": "SUCCESS",
                    "num_turns": 2,
                    "response": "SYNTHETIC",
                }
            ).encode()
        )


def test_malformed_and_rejected_judge_block_planner(prepared_pilot):
    (prepared_pilot / "calls/judge/events.jsonl").write_bytes(
        _stream_json('{"valid": false, "reason": "SYNTHETIC rejection", "confidence": 0.9}')
    )
    receipt = pilot.record_judge(prepared_pilot)
    assert receipt["stage3_status"] == "REJECTED"
    assert receipt["verdict"]["valid"] is False
    with pytest.raises(ValueError, match="ACCEPTED Stage 3"):
        pilot.record_planner(prepared_pilot)

    (prepared_pilot / "calls/judge/receipt.json").unlink()
    (prepared_pilot / "calls/judge/completion.txt").unlink()
    (prepared_pilot / "calls/judge/events.jsonl").write_bytes(
        _stream_json('{"valid": "yes", "reason": "", "confidence": 2.0}')
    )
    bad = pilot.record_judge(prepared_pilot)
    assert bad["stage3_status"] == "INVALID_RESPONSE"
    assert bad["verdict"]["valid"] is False
    with pytest.raises(ValueError, match="ACCEPTED Stage 3"):
        pilot.record_planner(prepared_pilot)


def test_bad_planner_schema_and_hash_tampering_stop_coder(prepared_pilot):
    (prepared_pilot / "calls/judge/events.jsonl").write_bytes(
        _stream_json('{"valid": true, "reason": "SYNTHETIC accept", "confidence": 0.95}')
    )
    assert pilot.record_judge(prepared_pilot)["stage3_status"] == "ACCEPTED"

    bad_plan = {**SYNTHETIC_PLAN, "atol": 1e-3}
    (prepared_pilot / "calls/planner/events.jsonl").write_bytes(_stream_json(json.dumps(bad_plan)))
    planner_receipt = pilot.record_planner(prepared_pilot)
    assert planner_receipt["planner_status"] == "INVALID_RESPONSE"
    assert not (prepared_pilot / "prompts/coder.txt").exists()
    with pytest.raises(ValueError, match="ACCEPTED Stage 4 Planner"):
        pilot.record_coder(prepared_pilot)

    (prepared_pilot / "transport/settings.json").write_text('{"tampered": true}\n')
    with pytest.raises(ValueError, match="settings.json"):
        pilot.checked_preflight(prepared_pilot)


def test_unsafe_coder_output_is_rejected_and_missing_receipts_fail(prepared_pilot):
    (prepared_pilot / "calls/judge/events.jsonl").write_bytes(
        _stream_json('{"valid": true, "reason": "SYNTHETIC accept", "confidence": 0.95}')
    )
    pilot.record_judge(prepared_pilot)
    (prepared_pilot / "calls/planner/events.jsonl").write_bytes(
        _stream_json(json.dumps(SYNTHETIC_PLAN))
    )
    pilot.record_planner(prepared_pilot)

    unsafe_code = "import subprocess\ndef eval():\n    return True, 'SYNTHETIC unsafe'\n"
    (prepared_pilot / "calls/coder/events.jsonl").write_bytes(_stream_json(unsafe_code))
    coder_receipt = pilot.record_coder(prepared_pilot)
    assert coder_receipt["coder_status"] == "STATIC_REJECTED"
    assert (prepared_pilot / "calls/coder/completion.txt").read_text() == unsafe_code
    with pytest.raises(ValueError, match="statically checked Coder"):
        pilot.validate_pilot_evaluator(prepared_pilot)


def test_missing_receipts_and_failed_docker_controls_are_reported_honestly(
    prepared_pilot, monkeypatch
):
    with pytest.raises(FileNotFoundError):
        pilot.record_judge(prepared_pilot)

    (prepared_pilot / "calls/judge/events.jsonl").write_bytes(
        _stream_json('{"valid": true, "reason": "SYNTHETIC accept", "confidence": 0.95}')
    )
    pilot.record_judge(prepared_pilot)
    (prepared_pilot / "calls/planner/events.jsonl").write_bytes(
        _stream_json(json.dumps(SYNTHETIC_PLAN))
    )
    pilot.record_planner(prepared_pilot)
    (prepared_pilot / "calls/coder/events.jsonl").write_bytes(_stream_json(SYNTHETIC_EVALUATOR))
    coder_receipt = pilot.record_coder(prepared_pilot)
    assert coder_receipt["coder_status"] == "STATIC_INTERFACE_CHECKED"

    def fake_validate(_eval_path, *, output, **_kwargs):
        output.mkdir(mode=0o700, parents=True, exist_ok=True)
        report = {
            "validation_status": "REAL_FAILURE",
            "actual_docker_start_attempts": 12,
            "mandatory_positive_passed": 2,
            "mandatory_negative_passed": 2,
        }
        pilot.followup.write_json(output / "evaluator_validation.json", report)
        return report

    monkeypatch.setattr(pilot.evaluator, "validate_evaluator", fake_validate)
    receipt = pilot.validate_pilot_evaluator(prepared_pilot)
    assert receipt["treatment_label"] == "agy_cli_google_ai_pro / DIRECT_GEMINI_CURATOR_PILOT"
    assert receipt["evaluator_execution_status"] == "REAL_FAILURE"
    assert receipt["mandatory_negative_passed"] == 2
    assert receipt["actual_docker_start_attempts"] == 12
