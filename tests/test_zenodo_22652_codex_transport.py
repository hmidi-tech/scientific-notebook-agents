"""SYNTHETIC regressions for the prepared ChatGPT Codex transport."""

import hashlib
import json
import stat
import sys
from pathlib import Path

import pytest

from scripts import zenodo_22652_codex_transport as cli

requires_prlimit = pytest.mark.skipif(
    not Path("/usr/bin/prlimit").is_file(),
    reason="The production transport requires Linux prlimit",
)


@pytest.fixture
def synthetic(tmp_path, monkeypatch):
    binary = tmp_path / "SYNTHETIC-codex"
    binary.write_text(
        f"#!{sys.executable}\n"
        """import json, os, sys
from pathlib import Path
if sys.argv[1:] == ['--version']:
    print('codex-cli 0.171.0')
elif sys.argv[1:] == ['login', 'status']:
    print('Logged in using ChatGPT', file=sys.stderr)
else:
    assert '--ephemeral' in sys.argv and '--strict-config' in sys.argv
    assert sys.argv[-1] == '-' and sys.argv[sys.argv.index('--model')+1] == 'gpt-6.2-sol'
    assert not any('API_KEY' in key or 'TOKEN' in key for key in os.environ)
    assert not list(Path.cwd().iterdir())
    prompt = sys.stdin.buffer.read()
    assert prompt.startswith(b'SYNTHETIC ')
    if b'nonzero' in prompt:
        print('SYNTHETIC authentication error', file=sys.stderr)
        sys.exit(9)
    print(json.dumps({'type':'thread.started', 'thread_id':'SYNTHETIC-thread'}))
    print(json.dumps({'type':'turn.started'}))
    if b'tool' in prompt:
        print(json.dumps({'type':'item.started', 'item':{'type':'command_execution'}}))
    completion = 'SYNTHETIC completion'
    Path(sys.argv[sys.argv.index('--output-last-message')+1]).write_text(completion)
    print(json.dumps({'type':'item.completed', 'item':{'type':'agent_message', 'text':completion}}))
    if b'overflow' in prompt:
        print('x' * 2000000)
    print(json.dumps({'type':'turn.completed', 'usage':{'input_tokens':4, 'output_tokens':2}}))
"""
    )
    binary.chmod(0o700)
    monkeypatch.setattr(cli, "CODEX", binary)
    monkeypatch.setattr(cli, "CODEX_SHA256", hashlib.sha256(binary.read_bytes()).hexdigest())
    monkeypatch.setattr(cli, "OFFLINE", ())
    catalog = tmp_path / "SYNTHETIC-models.json"
    catalog.write_text(
        json.dumps(
            {
                "client_version": "0.171.0",
                "models": [
                    {
                        "slug": "gpt-6.2-sol",
                        "visibility": "list",
                        "shell_type": "unified_exec",
                        "tool_mode": "code_mode_only",
                        "apply_patch_tool_type": "freeform",
                        "experimental_supported_tools": ["SYNTHETIC hosted tool"],
                        "supported_reasoning_levels": [{"effort": "high"}],
                    }
                ],
            }
        )
    )
    monkeypatch.setattr(cli, "SOURCE_CATALOG", catalog, raising=False)
    work = tmp_path / "SYNTHETIC-transport"
    cli.prepare(work)
    (work / "codex-home" / "auth.json").write_text("SYNTHETIC")
    (work / "codex-home" / "auth.json").chmod(0o600)
    monkeypatch.setenv("OPENAI_API_KEY", "SYNTHETIC-credential")
    return work


def test_catalog_pins_model_and_removes_executable_tool_capabilities(synthetic):
    catalog = json.loads((synthetic / "model-catalog.json").read_bytes())
    (model,) = catalog["models"]
    assert model["slug"] == "gpt-6.2-sol"
    assert model["shell_type"] == "disabled"
    assert "tool_mode" not in model and "apply_patch_tool_type" not in model
    assert model["experimental_supported_tools"] == []
    assert model["supports_search_tool"] is False
    cli.verify_chatgpt_login(synthetic)


def test_verify_offline_rejects_executable_tools_and_accepts_stripped_context(
    synthetic, monkeypatch
):
    features = "\n".join(f"{name} stable false" for name in cli.DISABLED)
    base_context = [
        {"type": "message", "role": "developer", "content": [{"text": cli.BASE_INSTRUCTIONS}]},
        {"type": "message", "role": "developer", "content": [{"text": cli.NOTE}]},
        {"type": "message", "role": "user", "content": [{"text": "<environment_context>"}]},
        {"type": "message", "role": "user", "content": [{"text": cli.PROBE}]},
    ]
    current_context = list(base_context)

    def fake_diagnostic(args, _workspace, **_kwargs):
        if args == ["--version"]:
            return f"codex-cli {cli.VERSION}\n"
        if args == ["features", "list"]:
            return features
        if args[:2] == ["debug", "prompt-input"]:
            return json.dumps(current_context)
        raise AssertionError(f"Unexpected diagnostic: {args}")

    monkeypatch.setattr(cli, "_diagnostic", fake_diagnostic)
    monkeypatch.setattr(cli, "_probe_sandbox", lambda _ws: None)

    current_context.insert(
        0,
        {
            "type": "additional_tools",
            "tools": [
                {
                    "type": "namespace",
                    "name": "functions",
                    "tools": [{"type": "function", "name": "request_user_input"}],
                }
            ],
        },
    )
    verified = cli.verify_offline(synthetic)
    assert verified["status"] == "OFFLINE_VERIFIED"
    assert verified["exposed_tools"] == ["request_user_input"]

    current_context.insert(
        0, {"type": "additional_tools", "tools": [{"name": "exec_command", "tools": []}]}
    )
    with pytest.raises(ValueError, match="executable or hosted tools"):
        cli.verify_offline(synthetic)

    current_context = [
        *base_context[:2],
        {"type": "message", "role": "developer", "content": [{"text": "<skills_instructions>"}]},
        *base_context[2:],
    ]
    with pytest.raises(ValueError, match="Unexpected instructions"):
        cli.verify_offline(synthetic)


@requires_prlimit
def test_transport_records_exact_prompt_raw_completion_and_usage(synthetic, tmp_path):
    output = tmp_path / "SYNTHETIC-judge-output"
    prompt = "SYNTHETIC disclosure with π\n".encode()
    result = cli.complete("judge", prompt, synthetic, output)
    assert result == "SYNTHETIC completion"
    assert (output / "prompt.txt").read_bytes() == prompt
    assert (output / "completion.txt").read_bytes() == result.encode()
    receipt = json.loads((output / "receipt.json").read_bytes())
    assert receipt["usage"] == {"input_tokens": 4, "output_tokens": 2}
    assert receipt["cli_exit_code"] == 0
    assert receipt["prompt_sha256"] == hashlib.sha256(prompt).hexdigest()
    assert receipt["completion_sha256"] == hashlib.sha256(result.encode()).hexdigest()
    assert receipt["cli_invocations_attempted"] == 1
    assert receipt["cost_usd"] is None
    assert receipt["authentication"] == "ChatGPT"
    with pytest.raises(FileExistsError):
        cli.complete("judge", prompt, synthetic, tmp_path / "SYNTHETIC-retry")
    assert not (tmp_path / "SYNTHETIC-retry").exists()


@requires_prlimit
@pytest.mark.parametrize(
    ("failure", "category", "exit_code"),
    [
        ("nonzero", "NONZERO_EXIT", 9),
        ("tool", "UNEXPECTED_TOOL", 0),
        ("overflow", "OUTPUT_LIMIT", None),
    ],
)
def test_transport_fails_closed_and_preserves_attempt(
    synthetic, tmp_path, failure, category, exit_code
):
    output = tmp_path / "SYNTHETIC-failed"
    with pytest.raises(cli.BackendError, match=category):
        cli.complete("planner", f"SYNTHETIC {failure}".encode(), synthetic, output)
    receipt = json.loads((output / "receipt.json").read_bytes())
    assert receipt["outcome"] == "ERROR"
    assert receipt["error_category"] == category
    if exit_code is not None:
        assert receipt["cli_exit_code"] == exit_code
    assert receipt["cli_invocations_attempted"] == 1
    with pytest.raises(FileExistsError):
        cli.complete("planner", b"SYNTHETIC retry", synthetic, tmp_path / "SYNTHETIC-retry")


def test_transport_rejects_changed_config_and_nonempty_model_cwd(synthetic, tmp_path):
    output = tmp_path / "SYNTHETIC-no-call"
    extra = synthetic / "judge" / "extra.txt"
    extra.write_text("SYNTHETIC unreviewed file")
    with pytest.raises(ValueError, match="empty"):
        cli.complete("judge", b"SYNTHETIC", synthetic, output)
    extra.unlink()
    config = synthetic / "codex-home" / "config.toml"
    config.write_text(config.read_text() + '\nchanged = "SYNTHETIC"\n')
    with pytest.raises(ValueError, match="configuration"):
        cli.complete("planner", b"SYNTHETIC", synthetic, output)
    assert not output.exists()


@requires_prlimit
def test_transport_creates_missing_parent_directory_with_private_mode(synthetic, tmp_path):
    calls_dir = tmp_path / "calls"
    output = calls_dir / "judge"
    assert not calls_dir.exists()

    prompt = b"SYNTHETIC judge prompt\n"
    result = cli.complete("judge", prompt, synthetic, output)

    assert result == "SYNTHETIC completion"
    assert calls_dir.is_dir()
    assert stat.S_IMODE(calls_dir.stat().st_mode) == 0o700
    assert stat.S_IMODE(output.stat().st_mode) == 0o700
    receipt = json.loads((output / "receipt.json").read_bytes())
    assert receipt["outcome"] == "COMPLETION_RECORDED"
    assert receipt["cli_exit_code"] == 0


def test_transport_directory_creation_errors_fail_safely(synthetic, tmp_path, monkeypatch):
    real_popen = cli.subprocess.Popen

    def unexpected_popen(args, *rest, **kwargs):
        if args and args[0] == "/usr/bin/prlimit":
            raise AssertionError("Subprocess must not start when directory setup fails")
        return real_popen(args, *rest, **kwargs)

    monkeypatch.setattr(cli.subprocess, "Popen", unexpected_popen)

    blocked_parent = tmp_path / "SYNTHETIC-file-parent"
    blocked_parent.write_text("SYNTHETIC regular file", encoding="utf-8")
    with pytest.raises(FileExistsError):
        cli.complete("judge", b"SYNTHETIC", synthetic, blocked_parent / "judge")
    assert not (synthetic / "attempts" / "judge.json").exists()

    readonly_parent = tmp_path / "SYNTHETIC-readonly-calls"
    readonly_parent.mkdir(mode=0o500)
    try:
        with pytest.raises(PermissionError):
            cli.complete("planner", b"SYNTHETIC", synthetic, readonly_parent / "planner")
        assert (synthetic / "attempts" / "planner.json").is_file()
        assert not (readonly_parent / "planner").exists()
        with pytest.raises(FileExistsError):
            cli.complete("planner", b"SYNTHETIC retry", synthetic, tmp_path / "SYNTHETIC-retry")
    finally:
        readonly_parent.chmod(0o700)
