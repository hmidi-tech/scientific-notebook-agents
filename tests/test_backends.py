import json
import sys

import pytest

from scientific_notebook_agents.agents.backends import (
    CodexCliBackend,
    D3EngineAdapter,
    MockBackend,
    parse_analysis_response,
)
from scientific_notebook_agents.agents.process import BackendError, redact, run_bounded
from scientific_notebook_agents.d3.isolation import export_solver_inputs


def test_mock_and_engine_contract(tmp_path):
    backend = MockBackend()
    first = backend.generate("SYNTHETIC", cwd=tmp_path)
    assert first == backend.generate("SYNTHETIC", cwd=tmp_path)
    assert first.input_tokens is None and first.cost_usd is None
    text, input_tokens, output_tokens, stop = D3EngineAdapter(backend, tmp_path).respond(
        [{"role": "user", "content": [{"type": "text", "text": "SYNTHETIC"}]}], 0.1
    )
    assert json.loads(text)["valid"] is True
    assert (input_tokens, output_tokens, stop) == (None, None, None)


def test_multimodal_adapter_rejected(tmp_path):
    with pytest.raises(ValueError, match="Multimodal"):
        D3EngineAdapter(MockBackend(), tmp_path).respond(
            [{"role": "user", "content": [{"type": "image_url"}]}], 0.1
        )


@pytest.mark.parametrize(
    "raw",
    [
        "invalid",
        "{}",
        '{"mean":NaN,"n":4}',
        '{"mean":true,"n":4}',
        '{"mean":1.0,"n":false}',
        '{"mean":1.0,"n":0}',
        '{"mean":1.0,"n":1,"extra":0}',
    ],
)
def test_invalid_structured_response(raw):
    with pytest.raises(ValueError):
        parse_analysis_response(raw)


def test_structured_response():
    assert parse_analysis_response('{"mean":5.0,"n":4}') == {"mean": 5.0, "n": 4}


def test_transport_missing_cli(tmp_path):
    with pytest.raises(BackendError) as caught:
        run_bounded(["sna-deliberately-missing-cli"], cwd=tmp_path, timeout=1)
    assert caught.value.category == "MISSING_CLI"


@pytest.mark.parametrize(
    "code,category",
    [
        ("import sys; sys.exit(7)", "NONZERO_EXIT"),
        ("import os; os.write(1, bytes([255]))", "BAD_UTF8"),
        ("print('x' * 1024)", "OUTPUT_LIMIT"),
    ],
)
def test_transport_errors(tmp_path, code, category):
    with pytest.raises(BackendError) as caught:
        # These cases must finish before classification; startup speed is not under test.
        run_bounded([sys.executable, "-c", code], cwd=tmp_path, timeout=10, max_bytes=512)
    assert caught.value.category == category


def test_transport_timeout(tmp_path):
    with pytest.raises(BackendError) as caught:
        run_bounded(
            [sys.executable, "-c", "import time; time.sleep(60)"],
            cwd=tmp_path,
            timeout=1,
        )
    assert caught.value.category == "TIMEOUT"


def test_transport_nonzero_after_slow_startup(tmp_path):
    with pytest.raises(BackendError) as caught:
        run_bounded(
            [sys.executable, "-c", "import time,sys; time.sleep(0.3); sys.exit(7)"],
            cwd=tmp_path,
            timeout=10,
        )
    assert caught.value.category == "NONZERO_EXIT"
    assert "rc=7" in str(caught.value)


def test_process_redacts_both_streams_and_does_not_inherit_env(tmp_path, monkeypatch):
    monkeypatch.setenv("SNA_FIXTURE_SECRET", "unique-sensitive-fixture-value")
    code = (
        "import os,sys; print(os.getenv('SNA_FIXTURE_SECRET')); "
        "print('token=fake123'); print('unique-sensitive-fixture-value',file=sys.stderr)"
    )
    output = run_bounded(
        [sys.executable, "-c", code],
        cwd=tmp_path,
        timeout=2,
        secrets=("unique-sensitive-fixture-value",),
    )
    assert output.stdout.startswith("None\n")
    assert "fake123" not in output.stdout
    assert "unique-sensitive" not in output.stderr
    assert "[REDACTED]" in output.stderr


def test_error_redaction(tmp_path):
    with pytest.raises(BackendError) as caught:
        run_bounded(
            [sys.executable, "-c", "import sys; print('password=abc'); sys.exit(2)"],
            cwd=tmp_path,
            timeout=2,
        )
    assert "abc" not in str(caught.value)
    assert "[REDACTED]" in redact("Authorization: Bearer abc")


def test_real_backend_disabled(tmp_path):
    with pytest.raises(BackendError, match="BLOCKED_APPROVAL_ISOLATION"):
        CodexCliBackend().generate("never invoke a model", cwd=tmp_path)


def test_codex_plan_and_missing_cli(task, tmp_path, monkeypatch):
    workspace = tmp_path / "public"
    export_solver_inputs(task / "manifest.json", workspace)
    monkeypatch.setattr("shutil.which", lambda _: None)
    with pytest.raises(BackendError, match="MISSING_CLI"):
        CodexCliBackend().plan(workspace=workspace, model="explicit-fixture-model")
    monkeypatch.setattr("shutil.which", lambda _: "/usr/bin/codex-fixture-not-executed")
    argv = CodexCliBackend().plan(workspace=workspace, model="explicit-fixture-model")
    assert "--ephemeral" in argv and "--ignore-user-config" in argv
    assert "resume" not in argv and argv[-1] == "-"
