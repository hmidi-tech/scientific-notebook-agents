"""SYNTHETIC HTTP contract tests with a mock server bound to IPv4 loopback."""

import hashlib
import json
import os
import socket
from http.server import BaseHTTPRequestHandler, HTTPServer
from threading import Thread

import pytest

from scientific_notebook_agents.d3.isolation import validate_solver_workspace
from scientific_notebook_agents.safety import SafetyError
from scripts.prepare_zenodo_22652_d3 import DATASET, PREVIEW, ROOT, TASK
from scripts.prepare_zenodo_22652_stage1 import (
    APPROVED_SHA256,
    CANDIDATE_FILES,
    DEFAULT_CANDIDATE,
    INSTRUCTION,
)
from scripts.run_zenodo_22652_pinned_stage1 import run_pinned_stage1_mock
from scripts.stage1_zenodo_22652_api import MAX_RESPONSE_BYTES, MOCK_MODEL, run_mock_stage1

ACCEPTED = "#### dummy_data: 0\n#### has_mock: 0\n#### valid: 1\n#### response: SYNTHETIC fixture"
SOCKET_CONNECT = socket.socket.connect


def synthetic_envelope(files):
    return json.dumps(
        {
            "messages": [
                {"role": "system", "content": INSTRUCTION},
                {"role": "user", "content": json.dumps({"files": files})},
            ],
            "tools": [],
        }
    ).encode()


@pytest.fixture
def reviewed_request():
    files = {name: f"SYNTHETIC fixture for {name}" for name in CANDIDATE_FILES}
    files[PREVIEW] = f"{DATASET}\n\n{files[DATASET]}"
    index = "".join(
        f"{hashlib.sha256(files[name].encode()).hexdigest()}  {name}\n" for name in files
    )
    envelope = synthetic_envelope(files)
    return {
        "envelope": envelope,
        "expected_request_sha256": hashlib.sha256(envelope).hexdigest(),
        "expected_candidate_sha256": hashlib.sha256(index.encode()).hexdigest(),
    }


def synthetic_completion(*, text=ACCEPTED, model=MOCK_MODEL, finish="stop", **message_fields):
    return {
        "id": "SYNTHETIC-response",
        "object": "chat.completion",
        "model": model,
        "choices": [
            {
                "index": 0,
                "finish_reason": finish,
                "message": {"role": "assistant", "content": text, **message_fields},
            }
        ],
    }


@pytest.fixture
def mock_api(monkeypatch):
    response = {"body": json.dumps(synthetic_completion()).encode(), "status": 200}
    requests = []

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            body = self.rfile.read(int(self.headers["Content-Length"]))
            requests.append((self.path, self.headers.get("Authorization"), body))
            self.send_response(response["status"])
            self.send_header("Content-Type", "application/json")
            if response["status"] == 307:
                self.send_header("Location", "/SYNTHETIC-redirect")
            self.end_headers()
            self.wfile.write(response["body"])

        def log_message(self, *_args):
            pass

    with HTTPServer(("127.0.0.1", 0), Handler) as server:

        def connect_to_mock(address, timeout, source_address):
            # Permit only this fixture's server while retaining the default socket guard.
            if address != server.server_address or source_address is not None:
                raise AssertionError("Only the SYNTHETIC loopback server is allowed")
            client = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            try:
                client.settimeout(timeout)
                SOCKET_CONNECT(client, address)
            except BaseException:
                client.close()
                raise
            return client

        monkeypatch.setattr(socket, "create_connection", connect_to_mock)
        worker = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True)
        worker.start()
        try:
            yield server.server_port, requests, response
        finally:
            server.shutdown()
            worker.join(timeout=1)


def test_mock_stage1_sends_frozen_messages_once_without_tools_or_credentials(
    reviewed_request, mock_api
):
    port, requests, response = mock_api
    result = run_mock_stage1(port=port, **reviewed_request)
    [(path, authorization, body)] = requests
    assert path == "/v1/chat/completions" and authorization is None
    assert json.loads(body) == {
        **json.loads(reviewed_request["envelope"]),
        "model": MOCK_MODEL,
        "stream": False,
        "n": 1,
        "temperature": 0,
        "max_tokens": 512,
    }
    assert result["evidence_type"] == "SYNTHETIC"
    assert result["mock_filter_status"] == "ACCEPTED" and result["verdict"]["valid"] == 1
    assert result["real_stage1_status"] == "NOT_RUN" and result["external_model_calls"] == 0
    assert result["wire_body_sha256"] == hashlib.sha256(body).hexdigest()
    assert result["raw_response_sha256"] == hashlib.sha256(response["body"]).hexdigest()
    assert result["input_tokens"] is result["output_tokens"] is result["reported_cost"] is None


def test_valid_mock_rejection_is_recorded(reviewed_request, mock_api):
    port, requests, response = mock_api
    text = ACCEPTED.replace("dummy_data: 0", "dummy_data: 1").replace("valid: 1", "valid: 0")
    completion = synthetic_completion(text=text)
    completion["usage"] = {"prompt_tokens": 20, "completion_tokens": 10}
    response["body"] = json.dumps(completion).encode()
    result = run_mock_stage1(port=port, **reviewed_request)
    assert result["mock_filter_status"] == "REJECTED" and result["verdict"]["valid"] == 0
    assert (result["input_tokens"], result["output_tokens"]) == (20, 10)
    assert len(requests) == 1


@pytest.mark.parametrize(
    ("completion", "error"),
    [
        (
            synthetic_completion(text=ACCEPTED.replace("has_mock: 0", "has_mock: 1")),
            "Contradictory",
        ),
        (synthetic_completion(text="SYNTHETIC malformed verdict"), "four filter lines"),
        (synthetic_completion(model="SYNTHETIC-wrong-model"), "model"),
        (synthetic_completion(finish="length"), "normally completed"),
        (synthetic_completion(tool_calls=[{"id": "SYNTHETIC-tool"}]), "assistant text"),
        (synthetic_completion(function_call={"name": "SYNTHETIC-function"}), "assistant text"),
        (synthetic_completion(refusal="SYNTHETIC refusal"), "assistant text"),
        ({**synthetic_completion(), "choices": []}, "one completion"),
    ],
)
def test_invalid_mock_response_fails_closed(reviewed_request, mock_api, completion, error):
    port, requests, response = mock_api
    response["body"] = json.dumps(completion).encode()
    with pytest.raises(ValueError, match=error):
        run_mock_stage1(port=port, **reviewed_request)
    assert len(requests) == 1


@pytest.mark.parametrize("status", [307, 429])
def test_http_error_is_never_redirected_or_retried(reviewed_request, mock_api, status):
    port, requests, response = mock_api
    response["status"] = status
    with pytest.raises(ValueError, match=f"HTTP {status}"):
        run_mock_stage1(port=port, **reviewed_request)
    assert len(requests) == 1


@pytest.mark.parametrize(
    ("raw", "error"),
    [(b'{"model":1,"model":2}', "Duplicate"), (b" " * (MAX_RESPONSE_BYTES + 1), "size limit")],
)
def test_malformed_or_oversized_wire_body_is_rejected(reviewed_request, mock_api, raw, error):
    port, requests, response = mock_api
    response["body"] = raw
    with pytest.raises(ValueError, match=error):
        run_mock_stage1(port=port, **reviewed_request)
    assert len(requests) == 1


@pytest.mark.parametrize("change", ["base_hash", "file_hash", "extra_file"])
def test_invalid_envelope_never_connects(reviewed_request, mock_api, change):
    port, requests, _ = mock_api
    if change == "base_hash":
        reviewed_request["envelope"] += b"\n"
    else:
        messages = json.loads(reviewed_request["envelope"])["messages"]
        files = json.loads(messages[1]["content"])["files"]
        name = "SYNTHETIC-extra" if change == "extra_file" else CANDIDATE_FILES[0]
        files[name] = "SYNTHETIC changed file"
        reviewed_request["envelope"] = synthetic_envelope(files)
        reviewed_request["expected_request_sha256"] = hashlib.sha256(
            reviewed_request["envelope"]
        ).hexdigest()
    with pytest.raises(ValueError, match="hash|five reviewed files"):
        run_mock_stage1(port=port, **reviewed_request)
    assert not requests


@pytest.mark.parametrize("outcome", ["accept", "reject", "contradictory", "malformed"])
def test_pinned_filter_main_consumes_loopback_completion(
    reviewed_request, mock_api, tmp_path, outcome
):
    if not (ROOT / "external/D3-Gym-codex/.git").exists():
        pytest.skip("Pinned D3-Gym Git object store is unavailable")
    if os.environ.get("SNA_STAGE1_REVIEWED_22652") == "1":
        candidate = DEFAULT_CANDIDATE
        envelope = (
            ROOT / "experiments/runs/zenodo_22652_stage1_envelope_check_20261124/request.json"
        )
        reviewed_request = {
            "envelope": envelope.read_bytes(),
            "expected_request_sha256": (
                "5637c8702cfb252d611b8d6e38d4ec412157a522d1c561ad67d3a6ec1907d3b5"
            ),
            "expected_candidate_sha256": APPROVED_SHA256,
        }
    else:
        candidate = tmp_path / TASK
        base = json.loads(reviewed_request["envelope"])
        files = json.loads(base["messages"][1]["content"])["files"]
        for name, contents in files.items():
            path = candidate / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(contents.encode())

    port, requests, response = mock_api
    text = {
        "accept": ACCEPTED,
        "reject": ACCEPTED.replace("dummy_data: 0", "dummy_data: 1").replace(
            "valid: 1", "valid: 0"
        ),
        "contradictory": ACCEPTED.replace("has_mock: 0", "has_mock: 1"),
        "malformed": "SYNTHETIC missing verdict",
    }[outcome]
    response["body"] = json.dumps(synthetic_completion(text=text)).encode()
    output = tmp_path / "rehearsal"
    receipt = run_pinned_stage1_mock(candidate, output, port=port, **reviewed_request)
    [(path, authorization, body)] = requests
    assert path == "/v1/chat/completions" and authorization is None
    wire = json.loads(body)
    assert wire["tools"] == [] and wire["model"] == MOCK_MODEL
    assert wire["messages"][1] == json.loads(reviewed_request["envelope"])["messages"][1]
    rubric = wire["messages"][0]["content"].split("\n\nTool-free transport notes:", 1)[0]
    assert hashlib.sha256(rubric.encode()).hexdigest() == (
        "a04a9f643f98983b4d68ed513c39be7ba08375e5ac31cd4fecd5c6345bff6323"
    )
    assert receipt["real_stage1_status"] == "NOT_RUN" and receipt["external_model_calls"] == 0
    assert receipt["mock_requests_attempted"] == receipt["max_workers"] == 1
    assert receipt["argv"][-2:] == ["--max-workers", "1"]
    assert receipt["candidate_sha256sum_index"] == reviewed_request["expected_candidate_sha256"]
    assert receipt["wire_body_sha256"] == hashlib.sha256(body).hexdigest()
    assert receipt == json.loads((output / "SYNTHETIC_stage1_integration.json").read_bytes())

    filtered = output / "step1_filtered"
    [summary_path] = (filtered / "logs").glob("filter_results_*.json")
    summary = json.loads(summary_path.read_bytes())
    assert summary["total_tasks"] == 1
    [result] = summary["results"]
    dest = filtered / TASK
    assert (summary["valid"], summary["invalid"], result["valid"], dest.exists()) == (
        int(outcome == "accept"),
        int(outcome != "accept"),
        outcome == "accept",
        outcome == "accept",
    )
    if outcome == "accept":
        hashes = {p: hashlib.sha256((dest / p).read_bytes()).hexdigest() for p in CANDIDATE_FILES}
        assert (
            hashes
            == receipt["candidate_file_hashes_sha256"]
            == receipt["accepted_file_hashes_sha256"]
        )
        assert set(p.relative_to(dest).as_posix() for p in dest.rglob("*") if p.is_file()) == set(
            CANDIDATE_FILES
        )
        with pytest.raises(SafetyError):
            validate_solver_workspace(dest)
    elif outcome == "reject":
        assert result["filter_result"]["valid"] == 0
    else:
        assert "filter_result" not in result and result["error"]
    assert not (output / "solver_workspace").exists()
