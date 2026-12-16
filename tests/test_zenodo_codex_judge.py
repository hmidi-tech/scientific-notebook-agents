"""SYNTHETIC offline security checks for the ChatGPT Codex Judge transport."""

import json
from types import SimpleNamespace

import pytest

from scripts import zenodo106_creation as handoff
from scripts import zenodo_codex_judge as codex
from scripts import zenodo_factory_creation as creation


def test_synthetic_preflight_creates_runs_directory_in_clean_checkout(tmp_path, monkeypatch):
    project = tmp_path / "SYNTHETIC-clean-checkout"
    project.mkdir()
    monkeypatch.setattr(codex, "_configuration", lambda root, catalog: (root, root))
    monkeypatch.setattr(codex, "cli_path", lambda: tmp_path / "SYNTHETIC-codex")
    monkeypatch.setattr(codex, "verify_isolation", lambda *args: None)
    codex.preflight(project)
    assert (project / "experiments/runs").is_dir()


def test_plain_codex_stdout_requires_one_strict_json_verdict():
    valid = '{"valid": true, "reason": "SYNTHETIC evidence", "confidence": 0.8}'
    assert codex.parse_codex_decision(valid)[1] == "PASS"
    for answer in (
        valid + valid,
        "prefix " + valid,
        "```json\n" + valid + "\n```",
        '{"valid": true, "valid": false, "reason": "SYNTHETIC", "confidence": 1}',
        '{"valid": true, "reason": "SYNTHETIC", "confidence": 2}',
        "\n".join(
            [
                json.dumps({"type": "thread.started"}),
                json.dumps(
                    {"type": "item.completed", "item": {"type": "agent_message", "text": valid}}
                ),
            ]
        ),
    ):
        assert codex.parse_codex_decision(answer)[1] == "INVALID_RESPONSE"


def test_synthetic_codex_decisions_distinguish_verdicts_from_transport_failures():
    for valid, expected in ((True, "PASS"), (False, "REJECT")):
        raw = json.dumps({"valid": valid, "reason": "SYNTHETIC evidence", "confidence": 0.75})
        safe, verdict, usage, diagnostic = codex.parse_codex_decision(raw)
        assert verdict == expected and safe["valid"] is valid
        assert usage == {} and diagnostic is None
    safe, verdict, usage, diagnostic = codex.parse_codex_decision("SYNTHETIC malformed verdict")
    assert verdict == "INVALID_RESPONSE" and safe["valid"] is False
    assert usage == {} and diagnostic == "VERDICT_JSON_INVALID"
    safe, verdict, usage, diagnostic = codex.parse_codex_decision(
        "SYNTHETIC" * (codex.MAX_RESPONSE_BYTES + 1)
    )
    assert verdict == "INVALID_RESPONSE" and usage == {}
    assert diagnostic == "RESPONSE_SIZE_INVALID"


def test_synthetic_judge_failure_category_uses_sanitized_verdict(tmp_path):
    output = tmp_path / "step3_validated"
    output.mkdir()
    (tmp_path / "driver.log").write_text("SYNTHETIC INVALID_MODEL_RESPONSE unrelated log")
    provenance = output / "validation-provenance.json"
    for verdict, expected in (
        ("REJECT", "SCIENTIFIC_REJECTION"),
        ("INVALID_RESPONSE", "INVALID_MODEL_RESPONSE"),
        ("PROVIDER_FAILURE", "PROVIDER_FAILURE"),
    ):
        provenance.write_text(json.dumps({"verdict": verdict}))
        assert (
            creation.failure_category(
                "judge", ValueError("Judge did not accept the reference"), tmp_path
            )
            == expected
        )


def test_synthetic_codex_timeout_keeps_outer_cleanup_window(tmp_path):
    args = SimpleNamespace(
        backend="claude_cli",
        model="qwen3.7-plus",
        workflow=tmp_path,
        judge_mode="closed",
        judge_model=codex.MODEL,
        judge_provider=codex.PROVIDER,
        model_timeout=240,
    )
    state = {
        "task_id": "task_zenodo_SYNTHETIC",
        "reference": {"directory": str(tmp_path)},
        "judge": {"input_sha256": "SYNTHETIC-fingerprint"},
    }
    command = creation.stage_command("judge", tmp_path, tmp_path, args, state)
    assert command[command.index("--codex-timeout") + 1] == "210"
    assert codex.CodexJudgeEngine(codex.MODEL, tmp_path, tmp_path, timeout=210).timeout == 210


def test_configuration_removes_tools_and_denies_project_access(tmp_path):
    source = tmp_path / "SYNTHETIC-catalog.json"
    source.write_text(
        json.dumps(
            {
                "client_version": codex.VERSION,
                "models": [
                    {
                        "slug": codex.MODEL,
                        "shell_type": "unified_exec",
                        "experimental_supported_tools": ["shell"],
                        "supports_search_tool": True,
                    }
                ],
            }
        )
    )
    root = tmp_path / "SYNTHETIC-private"
    root.mkdir()
    home, work = codex._configuration(root, source)
    config = (home / "config.toml").read_text()
    model = json.loads((root / "model-catalog.json").read_text())["models"][0]
    assert model["shell_type"] == "disabled"
    assert model["experimental_supported_tools"] == []
    assert model["supports_search_tool"] is False
    assert "shell_tool = false" in config and "unified_exec = false" in config
    assert '":root" = "deny"' in config and "enabled = false" in config
    assert str(work) in config and str(tmp_path / "AGENTS.md") not in config
    assert "mcp_servers = {}" in config


def test_isolation_probe_fails_closed_when_filesystem_boundary_fails(tmp_path, monkeypatch):
    calls = []

    def fake_run(argv, **_kwargs):
        calls.append(argv)
        if "--version" in argv:
            return SimpleNamespace(returncode=0, stdout=f"codex-cli {codex.VERSION}\n")
        if "features" in argv:
            return SimpleNamespace(
                returncode=0,
                stdout="\n".join(
                    [
                        *(f"{name} stable false" for name in codex.DISABLED),
                        *(f"{name} stable true" for name in codex.ENABLED),
                    ]
                ),
            )
        if "prompt-input" in argv:
            return SimpleNamespace(
                returncode=0,
                stdout=json.dumps(
                    [
                        {"type": "message", "role": "developer", "content": [{"text": codex.BASE}]},
                        {"type": "message", "role": "developer", "content": [{"text": codex.NOTE}]},
                        {
                            "type": "message",
                            "role": "user",
                            "content": [{"text": "SYNTHETIC_JUDGE_PROBE"}],
                        },
                    ]
                ),
            )
        return SimpleNamespace(returncode=1, stdout="", stderr="SYNTHETIC denied")

    monkeypatch.setattr(codex, "_run", fake_run)
    with pytest.raises(RuntimeError, match="filesystem sandbox"):
        codex.verify_isolation(tmp_path / "codex", tmp_path, tmp_path, tmp_path)
    assert any("sandbox" in call for call in calls)
    assert all("exec" not in call for call in calls)


def test_isolation_probe_rejects_any_exposed_tool(tmp_path, monkeypatch):
    def fake_run(argv, **_kwargs):
        if "--version" in argv:
            return SimpleNamespace(returncode=0, stdout=f"codex-cli {codex.VERSION}\n")
        if "features" in argv:
            return SimpleNamespace(
                returncode=0,
                stdout="\n".join(
                    [
                        *(f"{name} stable false" for name in codex.DISABLED),
                        *(f"{name} stable true" for name in codex.ENABLED),
                    ]
                ),
            )
        return SimpleNamespace(
            returncode=0,
            stdout=json.dumps(
                [
                    {
                        "type": "message",
                        "role": "developer",
                        "content": [{"text": codex.BASE + codex.NOTE}],
                    },
                    {"type": "additional_tools", "tools": [{"name": "functions.shell"}]},
                ]
            ),
        )

    monkeypatch.setattr(codex, "_run", fake_run)
    with pytest.raises(RuntimeError, match="not isolated"):
        codex.verify_isolation(tmp_path / "codex", tmp_path, tmp_path, tmp_path)


def test_synthetic_engine_passes_stdin_and_persists_only_decision(tmp_path, monkeypatch):
    project = tmp_path / "project"
    (project / "experiments/runs").mkdir(parents=True)
    private = tmp_path / ".codex"
    private.mkdir()
    (private / "models_cache.json").write_text(
        json.dumps({"client_version": codex.VERSION, "models": [{"slug": codex.MODEL}]})
    )
    auth = private / "auth.json"
    auth.write_text('{"auth_mode":"chatgpt","SYNTHETIC_secret":"never log"}')
    auth.chmod(0o600)
    fake_cli = tmp_path / "codex"
    fake_cli.write_text("SYNTHETIC")
    monkeypatch.setattr(codex.Path, "home", classmethod(lambda cls: tmp_path))
    monkeypatch.setattr(codex, "cli_path", lambda: fake_cli)
    monkeypatch.setattr(codex, "verify_isolation", lambda *_: None)
    observed = {}
    calls = []

    def fake_run(argv, **kwargs):
        calls.append(argv)
        observed.update(argv=argv, **kwargs)
        if "sandbox" in argv:
            return SimpleNamespace(returncode=0, stdout="SYNTHETIC_SECRET_DENIED\n", stderr="")
        if "login" in argv:
            return SimpleNamespace(returncode=0, stdout="Logged in using ChatGPT", stderr="")
        answer = (
            '{"valid": true, "reason": "SYNTHETIC generated code print(123)", "confidence": 0.9}'
        )
        return SimpleNamespace(returncode=0, stdout=answer + "\n", stderr="")

    monkeypatch.setattr(codex, "_run", fake_run)
    trace = project / "experiments/runs/SYNTHETIC-trace"
    engine = codex.CodexJudgeEngine(codex.MODEL, trace, project)
    safe, ptok, ctok, _ = engine.respond(
        [
            {"content": "SYNTHETIC system"},
            {"content": [{"type": "text", "text": "SYNTHETIC task and output"}]},
        ]
    )
    assert observed["input_text"].endswith("SYNTHETIC task and output")
    assert "--ephemeral" in observed["argv"] and "--output-schema" in observed["argv"]
    assert "--json" not in observed["argv"]
    assert "--sandbox" not in observed["argv"]
    assert observed["argv"][-1] == "-" and ptok is None and ctok is None
    assert any("sandbox" in call and "auth.json" in " ".join(call) for call in calls)
    assert "SYNTHETIC generated code" not in safe
    assert "SYNTHETIC generated code" not in (trace / "call-01.json").read_text()
    assert "never log" not in (trace / "call-01.json").read_text()
    assert not any(p.name.endswith("stdout") for p in trace.iterdir())
    assert not list((project / "experiments/runs").glob(".zenodo-codex-judge-*"))


def test_real_cli_diagnostic_does_not_make_model_call():
    # This deliberately tests only version discovery; live execution remains gated.
    assert codex.VERSION == "0.155.1"
    assert codex.MODEL == "gpt-6-sol"


def test_codex_condition_keeps_docker_reference_stage(tmp_path, monkeypatch):
    observed = {}

    def fake_reference(*args, **kwargs):
        observed.update(task_id=args[0], **kwargs)
        return {"status": "REFERENCE_VALIDATED"}

    monkeypatch.setattr(creation.factory.batch, "execute_reference", fake_reference)
    config = {"task_id": "task_zenodo_1"}
    state = {"filter": {"directory": str(tmp_path / "SYNTHETIC-filter")}}
    args = SimpleNamespace(judge_provider=codex.PROVIDER, execution_seconds=40)
    assert (
        creation.run_stage(
            "reference",
            tmp_path / "SYNTHETIC-reference",
            tmp_path,
            config,
            tmp_path,
            None,
            state,
            args,
        )
        == {}
    )
    assert observed["task_id"] == "task_zenodo_1"
    assert observed["execution_seconds"] == 40


def test_existing_queue_excludes_restricted_tasks():
    queue = handoff.accepted_queue()
    assert queue["eligible_total"] == 106
    assert queue["permission_pending_total"] == 6


def test_codex_calls_have_a_separate_cumulative_budget(tmp_path):
    assert creation.reserve(tmp_path, 1, 4, "task_zenodo_1", "filter")
    assert creation.reserve(tmp_path, 1, 4, "task_zenodo_1", "judge", codex.PROVIDER, 1)
    assert not creation.reserve(tmp_path, 1, 4, "task_zenodo_2", "judge", codex.PROVIDER, 1)
    assert creation.reserve(tmp_path, 1, 4, "task_zenodo_2", "evaluator")


def test_codex_subprocess_uses_chatgpt_home_without_api_credentials(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "SYNTHETIC-openai")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "SYNTHETIC-anthropic")
    monkeypatch.setenv("ALIBABA_CLOUD_API_KEY", "SYNTHETIC-alibaba")
    monkeypatch.setenv("CODEX_HOME", "SYNTHETIC-wrong-home")
    observed = {}

    def fake_run(argv, **kwargs):
        observed.update(kwargs)
        return SimpleNamespace(returncode=0, stdout="SYNTHETIC", stderr="")

    monkeypatch.setattr(codex.subprocess, "run", fake_run)
    codex._run(
        ["SYNTHETIC-codex"], cwd=tmp_path, home=tmp_path / "private", input_text="SYNTHETIC prompt"
    )
    assert observed["env"]["CODEX_HOME"] == str(tmp_path / "private")
    assert not any(
        key in observed["env"]
        for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "ALIBABA_CLOUD_API_KEY")
    )
    assert observed["input"] == "SYNTHETIC prompt"


def test_judge_driver_does_not_forward_api_keys_to_codex(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "SYNTHETIC-openai")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "SYNTHETIC-anthropic")
    observed = {}

    class Process:
        def wait(self, timeout):
            return 0

    def fake_start(*_args, **kwargs):
        observed.update(kwargs["env"])
        return Process()

    monkeypatch.setattr(creation.subprocess, "Popen", fake_start)
    creation.bounded_cli(
        ["SYNTHETIC-command"], tmp_path, tmp_path, 1, closed_provider=codex.PROVIDER
    )
    assert "OPENAI_API_KEY" not in observed
    assert "ANTHROPIC_API_KEY" not in observed


def test_runner_preflight_blocks_before_any_model_stage(tmp_path, monkeypatch):
    import sys

    runs = tmp_path / "SYNTHETIC-runs"
    task_id = "task_zenodo_18910_co2_od600"
    prepared = runs / "zenodo106_inputs_qwen"
    task = prepared / "matched_tasks" / task_id
    payload = {
        "task_instruction.txt": b"SYNTHETIC instruction\n",
        "gold_program.py": b"# SYNTHETIC reference fixture\n",
        "benchmark/datasets/input.csv": b"value\n1\n",
    }
    files = {}
    for name, data in payload.items():
        path = task / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        files[name] = {"bytes": len(data), "sha256": handoff.factory.batch.sha(data)}
    queue = {
        "inventory_sha256": "SYNTHETIC-inventory",
        "queue_sha256": "SYNTHETIC-queue",
        "tasks": [{"task_id": task_id, "files": files}],
    }
    (prepared / "manifest.json").write_text(
        json.dumps({**queue, "model_key": "qwen"}), encoding="utf-8"
    )
    monkeypatch.setattr(handoff, "RUNS", runs)
    monkeypatch.setattr(handoff, "accepted_queue", lambda: queue)
    monkeypatch.setattr(
        handoff.codex_judge,
        "preflight",
        lambda *_: (_ for _ in ()).throw(RuntimeError("SYNTHETIC isolation fail")),
    )
    monkeypatch.setattr(creation, "create_task", lambda *_: pytest.fail("model stage started"))
    output = runs / "SYNTHETIC-codex-preflight-test-output"
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "zenodo106_creation.py",
            "run",
            "--model-key",
            "qwen",
            "--model",
            "qwen3.7-plus",
            "--judge-mode",
            "closed",
            "--judge-provider",
            codex.PROVIDER,
            "--judge-model",
            codex.MODEL,
            "--closed-data-authorized",
            "--judge-inference-budget",
            "1",
            "--closed-cache",
            str(runs / "SYNTHETIC-cache"),
            "--reference-baseline",
            str(runs / "SYNTHETIC-baseline"),
            "--workflow",
            str(tmp_path),
            "--task",
            task_id,
            "--output",
            str(output),
            "--inference-budget",
            "3",
            "--execute",
        ],
    )
    with pytest.raises(RuntimeError, match="isolation fail"):
        handoff.main()
    assert not output.exists()
