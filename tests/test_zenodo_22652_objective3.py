"""Offline SYNTHETIC controls for the Zenodo 22652 creation workflow."""

import hashlib
import json
from pathlib import Path

import pytest

from scripts import run_zenodo_22652_pinned_stage1 as stage1
from scripts import stage1_zenodo_22652_api as api
from scripts.prepare_zenodo_22652_stage1 import CANDIDATE_FILES

ROOT = Path(__file__).resolve().parents[1]
RUNS = ROOT / "experiments/runs"
CANDIDATE = RUNS / "zenodo_22652_offline_20261123/matched_tasks" / stage1.TASK
ENVELOPE = RUNS / "zenodo_22652_stage1_api_preflight_20261124_final/request.json"
FROZEN_WIRE = RUNS / "zenodo_22652_stage1_openai_preflight_20261127_v2/wire_request.json"
ACCEPT = "#### dummy_data: 0\n#### has_mock: 0\n#### valid: 1\n#### response: SYNTHETIC"


def completion(text=ACCEPT, *, model=None):
    return json.dumps(
        {
            "object": "chat.completion",
            "id": "SYNTHETIC-id",
            "model": model or api.OPENAI_MODEL,
            "choices": [
                {
                    "index": 0,
                    "finish_reason": "stop",
                    "message": {"role": "assistant", "content": text},
                }
            ],
            "usage": {"prompt_tokens": 1600, "completion_tokens": 42},
        }
    ).encode()


@pytest.fixture
def reviewed():
    archived = RUNS / "zenodo_22652_stage2_docker_01"
    required = (
        ENVELOPE,
        FROZEN_WIRE,
        ROOT / "external/D3-Gym-codex/.git",
        archived / "stage2_rehearsal.json",
        archived / "pred_results/kinematics.json",
        *(CANDIDATE / name for name in CANDIDATE_FILES),
    )
    if any(not path.exists() for path in required):
        pytest.skip("Requires local reviewed candidate, envelope, Stage 2 archive and pinned Git")
    return ENVELOPE.read_bytes()


def test_openai_dry_run_freezes_exact_body(tmp_path, reviewed, monkeypatch):
    monkeypatch.setattr(api, "HTTPSConnection", lambda *_a, **_k: pytest.fail("Unexpected network"))
    output = tmp_path / "SYNTHETIC-dry"
    result = stage1.run_openai_stage1(CANDIDATE, output, reviewed)
    assert result["real_stage1_status"] == "NOT_RUN"
    assert result["external_model_requests_attempted"] == 0
    assert result["wire_body_bytes"] == 8191
    assert result["input_token_upper_bound"] is None
    assert result["verified_spending_cap_usd"] is None
    assert result["model"] == "gpt-5.4-mini-2026-03-17"
    assert result["wire_body_sha256"] == (
        "2913c5817ca3bf6b814e9764e78a86d66c025ab06ba61d0de5a4a5627e576158"
    )
    assert (output / "wire_request.json").read_bytes() == FROZEN_WIRE.read_bytes()


def test_well_formed_attestation_cannot_unlock_live_run(tmp_path, reviewed, monkeypatch):
    summary = stage1.run_openai_stage1(CANDIDATE, tmp_path / "dry", reviewed)
    approval = tmp_path / "SYNTHETIC-approval.json"
    approval.write_text(
        json.dumps(
            {
                "approval_reference": "SYNTHETIC operator attestation",
                "spending_control_reference": "SYNTHETIC reservation attestation",
                "endpoint": api.OPENAI_ENDPOINT,
                "model": api.OPENAI_MODEL,
                "wire_body_sha256": summary["wire_body_sha256"],
                "request_limit": 1,
                "spending_cap_usd": "0.01",
            }
        )
    )
    api.validate_approval(approval, summary["wire_body_sha256"])
    ledger = tmp_path / "SYNTHETIC-ledger"
    output = tmp_path / "SYNTHETIC-blocked"
    monkeypatch.setattr(stage1, "APPROVAL_LEDGER", ledger)
    monkeypatch.setattr(
        stage1,
        "read_credential",
        lambda *_a: pytest.fail("Unexpected credential read"),
        raising=False,
    )
    monkeypatch.setattr(api, "HTTPSConnection", lambda *_a, **_k: pytest.fail("Unexpected network"))

    with pytest.raises(ValueError, match="Live Stage 1 is blocked"):
        stage1.run_openai_stage1(CANDIDATE, output, reviewed, approval=approval, credential_fd=3)
    assert not output.exists()
    assert not ledger.exists()


@pytest.mark.parametrize("status", [200, 307, 429])
def test_https_posts_only_to_pinned_host_once(monkeypatch, status):
    sent = []

    class Response:
        headers = type("Headers", (), {"get_content_type": lambda self: "application/json"})()

        def read(self, limit):
            assert limit == api.MAX_RESPONSE_BYTES + 1
            return completion()

        def getheader(self, name):
            return "SYNTHETIC-request-id" if name == "x-request-id" else None

    class Connection:
        def __init__(self, host, **kwargs):
            assert host == "api.openai.com"
            assert kwargs["context"].check_hostname

        def request(self, method, path, body, headers):
            sent.append((method, path, body, headers))

        def getresponse(self):
            response = Response()
            response.status = status
            return response

        def close(self):
            pass

    monkeypatch.setattr(api, "HTTPSConnection", Connection)
    if status == 200:
        assert api.post_openai_completion(b"{}", "SYNTHETIC-key")[0] == completion()
    else:
        with pytest.raises(api.OpenAIResponseError, match=f"HTTP {status}") as error:
            api.post_openai_completion(b"{}", "SYNTHETIC-key")
        assert error.value.request_id == "SYNTHETIC-request-id"
    ((method, path, body, headers),) = sent
    assert (method, path, body) == ("POST", "/v1/chat/completions", b"{}")
    assert headers["Authorization"] == "Bearer SYNTHETIC-key"


def test_synthetic_approval_mismatch_and_reuse_stop_before_callback(
    tmp_path, reviewed, monkeypatch
):
    summary = stage1.run_openai_stage1(CANDIDATE, tmp_path / "dry", reviewed)
    approval = tmp_path / "SYNTHETIC-approval.json"
    data = {
        "approval_reference": "SYNTHETIC authorization",
        "spending_control_reference": "SYNTHETIC enforced cap",
        "endpoint": api.OPENAI_ENDPOINT,
        "model": api.OPENAI_MODEL,
        "wire_body_sha256": "0" * 64,
        "request_limit": 1,
        "spending_cap_usd": "0.01",
    }
    approval.write_text(json.dumps(data))
    monkeypatch.setattr(stage1, "APPROVAL_LEDGER", tmp_path / "SYNTHETIC-ledger")
    posts = []

    def mock_post(body):
        posts.append(json.loads(body))
        assert hashlib.sha256(body).hexdigest() == summary["wire_body_sha256"]
        return completion("SYNTHETIC malformed verdict"), "SYNTHETIC-request-id"

    with pytest.raises(ValueError, match="approval"):
        stage1.run_openai_stage1(
            CANDIDATE, tmp_path / "bad", reviewed, approval=approval, mock_completion=mock_post
        )
    assert posts == []

    data["wire_body_sha256"] = summary["wire_body_sha256"]
    approval.write_text(json.dumps(data))
    run = tmp_path / "SYNTHETIC-invalid-response"
    receipt = stage1.run_openai_stage1(
        CANDIDATE, run, reviewed, approval=approval, mock_completion=mock_post
    )
    assert receipt["evidence_type"] == "SYNTHETIC"
    assert receipt["real_stage1_status"] == "NOT_RUN"
    assert receipt["outcome"] == "INVALID_RESPONSE"
    assert receipt["external_model_requests_attempted"] == 0
    assert receipt["mock_requests_attempted"] == 1
    assert receipt["completion_id"] == "SYNTHETIC-id"
    assert receipt["input_tokens"] == 1600
    assert not (run / "step1_filtered" / stage1.TASK).exists()
    assert len(posts) == 1
    assert posts[0]["store"] is False
    assert posts[0]["service_tier"] == "default"
    assert posts[0]["max_completion_tokens"] == 512
    assert "tools" not in posts[0] and "max_tokens" not in posts[0]
    copied_approval = tmp_path / "SYNTHETIC-copied-approval.json"
    copied_approval.write_bytes(approval.read_bytes())
    with pytest.raises(FileExistsError):
        stage1.run_openai_stage1(
            CANDIDATE,
            tmp_path / "replay",
            reviewed,
            approval=copied_approval,
            mock_completion=mock_post,
        )
    assert len(posts) == 1


def test_approval_template_cannot_authorize_a_send(tmp_path):
    approval = tmp_path / "SYNTHETIC-unfilled-approval.json"
    wire_hash = "a" * 64
    approval.write_text(
        json.dumps(
            {
                "approval_reference": "<approval reference>",
                "spending_control_reference": "<spending control reference>",
                "endpoint": api.OPENAI_ENDPOINT,
                "model": api.OPENAI_MODEL,
                "wire_body_sha256": wire_hash,
                "request_limit": 1,
                "spending_cap_usd": "0.01",
            }
        )
    )
    with pytest.raises(ValueError, match="approval"):
        api.validate_approval(approval, wire_hash)


def test_synthetic_accepted_live_path_builds_hash_checked_handoff(tmp_path, reviewed, monkeypatch):
    from scripts import run_zenodo_22652_followup as followup

    summary = stage1.run_openai_stage1(CANDIDATE, tmp_path / "dry", reviewed)
    approval = tmp_path / "SYNTHETIC-approval.json"
    approval.write_text(
        json.dumps(
            {
                "approval_reference": "SYNTHETIC authorization",
                "spending_control_reference": "SYNTHETIC enforced cap",
                "endpoint": api.OPENAI_ENDPOINT,
                "model": api.OPENAI_MODEL,
                "wire_body_sha256": summary["wire_body_sha256"],
                "request_limit": 1,
                "spending_cap_usd": "0.01",
            }
        )
    )
    monkeypatch.setattr(stage1, "APPROVAL_LEDGER", tmp_path / "SYNTHETIC-ledger")

    run = tmp_path / "SYNTHETIC-accepted-live-path"
    stage1_receipt = stage1.run_openai_stage1(
        CANDIDATE,
        run,
        reviewed,
        approval=approval,
        mock_completion=lambda _body: (completion(), "SYNTHETIC-request-id"),
    )
    assert stage1_receipt["outcome"] == "ACCEPTED"
    assert stage1_receipt["real_stage1_status"] == "NOT_RUN"
    assert stage1_receipt["external_model_requests_attempted"] == 0
    assert stage1_receipt["evidence_type"] == "SYNTHETIC"
    raw_receipt = run / "stage1_receipt.json"
    receipt_hash = hashlib.sha256(raw_receipt.read_bytes()).hexdigest()
    handoff = tmp_path / "SYNTHETIC-verified-handoff"
    with pytest.raises(ValueError, match="real Stage 1 acceptance"):
        followup.build_handoff(run, receipt_hash, handoff)
    assert not handoff.exists()
    files, hashes = followup.verify_accepted_stage1_artifacts(run, stage1_receipt)
    reference = followup.read_verified_reference(hashes)
    task = followup.materialize_reference(handoff, files, reference)
    for name in followup.STAGE2_FILES:
        assert hashlib.sha256((task / name).read_bytes()).hexdigest() == followup.REFERENCE_SHA256

    (run / "raw_completion.json").write_bytes(completion() + b" ")
    with pytest.raises(ValueError, match="raw_completion.json"):
        followup.verify_accepted_stage1_artifacts(run, stage1_receipt)


def test_archived_handoff_bytes_and_pinned_followup(tmp_path, reviewed):
    from scripts import run_zenodo_22652_followup as followup
    from scripts.prepare_zenodo_22652_stage1 import read_reviewed_candidate

    files, hashes = read_reviewed_candidate(CANDIDATE)
    reference = followup.read_verified_reference(hashes)
    handoff = tmp_path / "SYNTHETIC-handoff"
    task = followup.materialize_reference(handoff, files, reference)
    assert (task / followup.PREDICTION).read_bytes() == reference
    assert (task / followup.GOLD_RESULT).read_bytes() == reference

    prompts = []

    def respond(call, messages, max_tokens):
        prompts.append(call)
        assert max_tokens > 0
        body = json.dumps(messages)
        assert "kinematics.json" in body and "time_s" in body and "1e-12" in body
        assert "#!/usr/bin/env python3" not in body
        assert "gold_program.py" not in body
        content = messages[-1]["content"]
        text = content if isinstance(content, str) else content[0]["text"]
        assert reference.decode().strip() in text
        if call == "judge":
            assert "meticulous evaluator" in body
            return '{"valid": true, "confidence": 0.9, "reason": "SYNTHETIC"}'
        if call == "planner":
            assert "concrete evaluation plan" in body
            return "SYNTHETIC plan for finite values, exact schema, and fixed tolerances"
        assert "SYNTHETIC plan" in body
        return SYNTHETIC_EVALUATOR

    run = tmp_path / "SYNTHETIC-stages-3-4"
    result = followup.run_pinned_followup(task, run, complete=respond)
    assert result["judge"]["valid"] is True
    assert prompts == ["judge", "planner", "coder"]
    assert result["evaluator_status"] == "STATIC_INTERFACE_CHECKED"
    assert result["evaluator_execution_status"] == "NOT_RUN"
    assert (run / "step4_final" / stage1.TASK / "eval_script.py").read_text() == (
        SYNTHETIC_EVALUATOR.strip()
    )

    # A changed reference must stop before any stage's completion callback.
    (task / followup.GOLD_RESULT).write_bytes(reference + b" ")
    with pytest.raises(ValueError, match="hash"):
        followup.run_pinned_followup(task, tmp_path / "tampered", complete=respond)
    assert prompts == ["judge", "planner", "coder"]


SYNTHETIC_EVALUATOR = """
from pathlib import Path

def eval():
    predictions = Path("pred_results/kinematics.json")
    reference = Path("benchmark/eval_programs/gold_results/kinematics.json")
    if not predictions.is_file() or not reference.is_file():
        return False, "SYNTHETIC missing input"
    return predictions.read_bytes() == reference.read_bytes(), "SYNTHETIC exact-byte fixture"
"""


@pytest.mark.parametrize(
    "verdict",
    [
        '{"valid": false, "confidence": 1, "reason": "SYNTHETIC rejection"}',
        '{"valid": "false", "confidence": 1, "reason": "SYNTHETIC string"}',
        '{"valid": false, "valid": true, "confidence": 1, "reason": "SYNTHETIC duplicate"}',
        '{"valid": true, "confidence": NaN, "reason": "SYNTHETIC nonfinite"}',
    ],
)
def test_pinned_judge_blocks_non_acceptance(tmp_path, reviewed, verdict):
    from scripts import run_zenodo_22652_followup as followup
    from scripts.prepare_zenodo_22652_stage1 import read_reviewed_candidate

    files, hashes = read_reviewed_candidate(CANDIDATE)
    task = followup.materialize_reference(
        tmp_path / "SYNTHETIC-handoff", files, followup.read_verified_reference(hashes)
    )

    def respond(call, _messages, _max_tokens):
        assert call == "judge"
        return verdict

    run = tmp_path / "SYNTHETIC-judge-rejection"
    result = followup.run_pinned_followup(task, run, complete=respond)
    assert result["judge"]["valid"] is False
    assert result["calls_attempted"] == ["judge"]
    assert result["evaluator_status"] == "NOT_RUN"
    assert not (run / "step4_final").exists()


def test_mock_receipt_cannot_unlock_real_handoff(tmp_path):
    from scripts import run_zenodo_22652_followup as followup

    synthetic = tmp_path / "SYNTHETIC-first-stage"
    synthetic.mkdir()
    receipt = b'{"evidence_type":"SYNTHETIC","outcome":"ACCEPTED"}'
    (synthetic / "stage1_receipt.json").write_bytes(receipt)
    with pytest.raises(ValueError, match="real Stage 1 acceptance"):
        followup.build_handoff(
            synthetic, hashlib.sha256(receipt).hexdigest(), tmp_path / "uncreated"
        )
    assert not (tmp_path / "uncreated").exists()


@pytest.mark.parametrize(
    "defect",
    [
        "def eval():\n    return True, 'SYNTHETIC always accept'",
        SYNTHETIC_EVALUATOR.replace("def eval():", "def eval(path):"),
    ],
)
def test_static_evaluator_interface_rejects_missing_paths_and_arguments(defect):
    from scripts import run_zenodo_22652_followup as followup

    with pytest.raises(ValueError, match="Missing relative|zero-argument"):
        followup.check_evaluator_interface(defect)
