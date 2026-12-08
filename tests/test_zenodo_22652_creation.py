"""SYNTHETIC approval and disclosure controls for the real creation launcher."""

import hashlib
import json
import os
import stat
import sys

import pytest

from scripts import run_zenodo_22652_creation as creation
from scripts import zenodo_22652_codex_transport as cli

SYNTHETIC_PLAN = {
    "method": "per_scalar_absolute_relative_tolerance",
    "atol": 1e-12,
    "rtol": 1e-12,
    "steps": [
        "SYNTHETIC parse prediction JSON",
        "SYNTHETIC validate schema and ordering",
        "SYNTHETIC compare scalars within tolerance",
    ],
}

SYNTHETIC_EVALUATOR = """
from pathlib import Path

def eval():
    pred = Path("pred_results/kinematics.json")
    gold = Path("benchmark/eval_programs/gold_results/kinematics.json")
    if not pred.is_file() or not gold.is_file():
        return False, "SYNTHETIC missing input"
    return pred.read_bytes() == gold.read_bytes(), "SYNTHETIC exact match"
"""


def _configure_synthetic_creation_runtime(tmp_path, monkeypatch):
    binary = tmp_path / "SYNTHETIC-codex"
    binary.write_text(
        f"#!{sys.executable}\n"
        f"""import json, sys
from pathlib import Path

if sys.argv[1:] == ['login', 'status']:
    print('Logged in using ChatGPT', file=sys.stderr)
    sys.exit(0)

assert '--ephemeral' in sys.argv and '--strict-config' in sys.argv
assert sys.argv[sys.argv.index('--model') + 1] == 'gpt-6.2-sol'
assert sys.argv[-1] == '-'
prompt = sys.stdin.buffer.read().decode('utf-8')
out_file = Path(sys.argv[sys.argv.index('--output-last-message') + 1])
role = Path.cwd().name
if role == 'judge':
    completion = json.dumps({{"valid": True, "reason": "SYNTHETIC ok", "confidence": 0.9}})
elif role == 'planner':
    completion = {json.dumps(json.dumps(SYNTHETIC_PLAN))}
elif role == 'coder':
    assert 'per_scalar_absolute_relative_tolerance' in prompt
    completion = {json.dumps(SYNTHETIC_EVALUATOR.strip())}
else:
    raise AssertionError(f'Unexpected role: {{role}}')
out_file.write_text(completion, encoding='utf-8')
print(json.dumps({{'type': 'thread.started', 'thread_id': 'SYNTHETIC-thread'}}))
print(json.dumps({{'type': 'turn.started'}}))
item = {{'type': 'agent_message', 'text': completion}}
print(json.dumps({{'type': 'item.completed', 'item': item}}))
print(json.dumps({{'type': 'turn.completed', 'usage': {{'input_tokens': 10, 'output_tokens': 5}}}}))
""",
        encoding="utf-8",
    )
    binary.chmod(0o700)

    catalog = tmp_path / "SYNTHETIC-models.json"
    catalog.write_text(
        json.dumps(
            {
                "client_version": cli.VERSION,
                "models": [
                    {
                        "slug": cli.MODEL,
                        "visibility": "list",
                        "shell_type": "unified_exec",
                        "tool_mode": "code_mode_only",
                        "apply_patch_tool_type": "freeform",
                        "experimental_supported_tools": ["SYNTHETIC hosted tool"],
                        "supported_reasoning_levels": [{"effort": "high"}],
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    source_login = tmp_path / "SYNTHETIC-login"
    source_login.mkdir(mode=0o700)
    auth = source_login / "auth.json"
    auth.write_text(json.dumps({"auth_mode": "chatgpt"}), encoding="utf-8")
    auth.chmod(0o600)

    monkeypatch.setattr(cli, "CODEX", binary)
    monkeypatch.setattr(cli, "CODEX_SHA256", hashlib.sha256(binary.read_bytes()).hexdigest())
    monkeypatch.setattr(cli, "OFFLINE", ())
    monkeypatch.setattr(cli, "SOURCE_CATALOG", catalog)
    monkeypatch.setattr(creation, "SOURCE_LOGIN", source_login)
    monkeypatch.setattr(cli, "verify_offline", lambda _ws: {"status": "OFFLINE_VERIFIED"})
    monkeypatch.setattr(
        creation.evaluator,
        "inspect_evaluator_environment",
        lambda _probe: {
            "docker": ["/usr/bin/docker"],
            "image": {
                "id": "sha256:" + "1" * 64,
                "reference": creation.evaluator.IMAGE_REFERENCE,
                "platform": "linux/amd64",
                "repo_digests": [],
            },
            "seccomp": "name=seccomp,profile=builtin",
        },
    )
    monkeypatch.setattr(
        creation.evaluator,
        "validate_evaluator",
        lambda _generated, **kwargs: (
            kwargs["output"].mkdir(mode=0o700, parents=True, exist_ok=True),
            creation.followup.write_json(
                kwargs["output"] / "evaluator_validation.json",
                {"validation_status": "PASS", "actual_docker_start_attempts": 12},
            ),
            {"validation_status": "PASS", "actual_docker_start_attempts": 12},
        )[-1],
    )


def _require_real_archives():
    required = (
        creation.followup.CODEX_RUN / "stage1_receipt.json",
        creation.followup.ARCHIVE / "stage2_rehearsal.json",
        creation.followup.PILOT / "protocol.json",
        creation.followup.ROOT / "external/D3-Gym-codex/.git",
    )
    if any(not path.exists() for path in required):
        pytest.skip("Requires local Stage 1/2 archives, pilot protocol, and pinned D3-Gym")


def _write_synthetic_approval(run_dir):
    preflight_sha = hashlib.sha256((run_dir / creation.PLAN_FILE).read_bytes()).hexdigest()
    creation.followup.write_json(
        run_dir / creation.APPROVAL_FILE,
        {
            "preflight_sha256": preflight_sha,
            "roles": list(creation.ROLES),
            "disclose_reviewed_curator_gold": True,
            "execute_isolated_evaluator": True,
            "approval_reference": "SYNTHETIC-unit-test-authorization",
        },
    )


def test_missing_authorization_stops_before_transport(tmp_path):
    with pytest.raises(ValueError, match="Explicit approval"):
        creation.run_approved(tmp_path)


@pytest.mark.parametrize("field,bad", [("atol", 0), ("rtol", 1), ("steps", []), ("method", "MAE")])
def test_planner_cannot_change_the_scientific_contract(field, bad):
    valid = {
        "method": "per_scalar_absolute_relative_tolerance",
        "atol": 1e-12,
        "rtol": 1e-12,
        "steps": ["SYNTHETIC parse", "SYNTHETIC check schema", "SYNTHETIC compare values"],
    }
    assert creation.checked_plan(json.dumps(valid)) == valid
    valid[field] = bad
    with pytest.raises(ValueError):
        creation.checked_plan(json.dumps(valid))


def test_coder_may_only_insert_the_accepted_planner_result():
    source = b"reviewed before\n" + creation.PLAN_SLOT + b"\nreviewed after\n"
    assert creation.fill_coder_template(source, "SYNTHETIC Plan\n") == (
        b"reviewed before\nSYNTHETIC Plan\nreviewed after\n"
    )
    with pytest.raises(ValueError, match="slot"):
        creation.fill_coder_template(source + creation.PLAN_SLOT, "SYNTHETIC")


def test_changed_pinned_prompt_and_premature_coder_never_dispatch(tmp_path, monkeypatch):
    def unexpected(*_args):
        pytest.fail("An unapproved prompt reached the transport")

    monkeypatch.setattr(creation.transport, "complete", unexpected)
    expected = {"judge": b"SYNTHETIC original", "coder": creation.PLAN_SLOT}
    complete = creation.make_completion(tmp_path, expected)
    changed = [{"role": "user", "content": "SYNTHETIC changed"}]
    with pytest.raises(ValueError, match="differs from approved bytes"):
        complete("judge", changed, 100)
    with pytest.raises(ValueError, match="requires a validated Planner"):
        complete("coder", changed, 100)


def test_prepared_run_without_calls_dir_executes_real_workflow_entry_point(tmp_path, monkeypatch):
    _require_real_archives()
    _configure_synthetic_creation_runtime(tmp_path, monkeypatch)

    run_dir = tmp_path / "SYNTHETIC-creation-02"
    plan = creation.prepare(run_dir)
    assert not (run_dir / "calls").exists()
    creation.verify(run_dir)
    _write_synthetic_approval(run_dir)

    previous_umask = os.umask(0o077)
    try:
        state = creation.run_approved(run_dir)
    finally:
        os.umask(previous_umask)

    assert state["real_stage3_status"] == "ACCEPTED"
    assert state["real_stage4_status"] == "GENERATED"
    assert state["evaluator_execution_status"] == "PASS"
    assert state["cli_invocations_attempted"] == 3
    assert state["invocation_markers"] == ["coder.json", "judge.json", "planner.json"]
    assert stat.S_IMODE((run_dir / "calls").stat().st_mode) == 0o700
    for role in creation.ROLES:
        assert (run_dir / "calls" / role / "receipt.json").is_file()
        assert stat.S_IMODE((run_dir / "calls" / role).stat().st_mode) == 0o700

    judge_prompt = (run_dir / "calls/judge/prompt.txt").read_bytes()
    planner_prompt = (run_dir / "calls/planner/prompt.txt").read_bytes()
    coder_prompt = (run_dir / "calls/coder/prompt.txt").read_bytes()
    assert judge_prompt == (run_dir / plan["prompts"]["judge"]["path"]).read_bytes()
    assert planner_prompt == (run_dir / plan["prompts"]["planner"]["path"]).read_bytes()
    assert coder_prompt == creation.fill_coder_template(
        (run_dir / plan["prompts"]["coder"]["path"]).read_bytes(),
        json.dumps(SYNTHETIC_PLAN),
    )
    for prompt_bytes in (judge_prompt, planner_prompt, coder_prompt):
        text = prompt_bytes.decode("utf-8")
        for forbidden in (
            "gold_program.py",
            "manifest.json",
            "CODEX_MASTER_PROMPT",
            "AGENTS.md",
            "SYNTHETIC_controls",
        ):
            assert forbidden not in text
    assert "benchmark/eval_programs/gold_results" not in judge_prompt.decode("utf-8")

    with pytest.raises(ValueError, match="already been consumed"):
        creation.run_approved(run_dir)
    (run_dir / "transport/codex-home/auth.json").write_bytes(
        (creation.SOURCE_LOGIN / "auth.json").read_bytes()
    )
    (run_dir / "transport/codex-home/auth.json").chmod(0o600)
    with pytest.raises(FileExistsError):
        cli.complete("judge", b"SYNTHETIC replay", run_dir / "transport", run_dir / "calls/replay")


def test_failed_run_and_creation_01_cannot_be_reused(tmp_path, monkeypatch):
    _require_real_archives()
    _configure_synthetic_creation_runtime(tmp_path, monkeypatch)

    failed_dir = tmp_path / "SYNTHETIC-failed-creation"
    creation.prepare(failed_dir)
    creation.verify(failed_dir)
    _write_synthetic_approval(failed_dir)

    readonly_calls = failed_dir / "calls"
    readonly_calls.mkdir(mode=0o500)
    previous_umask = os.umask(0o077)
    try:
        state = creation.run_approved(failed_dir)
    finally:
        os.umask(previous_umask)
        readonly_calls.chmod(0o700)

    assert state["real_stage3_status"] == "FAILED"
    assert state["real_stage4_status"] == "NOT_RUN"
    assert state["evaluator_execution_status"] == "NOT_RUN"
    assert (failed_dir / "attempt_started.json").is_file()
    assert (failed_dir / "transport/attempts/judge.json").is_file()

    with pytest.raises(ValueError, match="already been consumed"):
        creation.run_approved(failed_dir)
    (failed_dir / "transport/codex-home/auth.json").write_bytes(
        (creation.SOURCE_LOGIN / "auth.json").read_bytes()
    )
    (failed_dir / "transport/codex-home/auth.json").chmod(0o600)
    with pytest.raises(FileExistsError):
        cli.complete(
            "judge",
            b"SYNTHETIC replay",
            failed_dir / "transport",
            failed_dir / "calls/judge_replay",
        )

    creation_01 = creation.followup.ROOT / "experiments/runs/zenodo_22652_creation_01"
    if creation_01.is_dir():
        with pytest.raises(ValueError):
            creation.run_approved(creation_01)
