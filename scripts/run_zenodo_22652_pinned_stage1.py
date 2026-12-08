"""Run pinned D3-Gym Stage 1 with a tool-free completion."""

import argparse
import hashlib
import json
import logging
import os
import subprocess
import sys
import time
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(PROJECT), str(PROJECT / "src")]

from scientific_notebook_agents.d3.workflow import parse_filter_response  # noqa: E402
from scientific_notebook_agents.safety import SafetyError, project_output  # noqa: E402
from scripts.prepare_zenodo_22652_d3 import (  # noqa: E402
    D3_PIN,
    DATASET,
    PREVIEW,
    ROOT,
    TASK,
    write_json,
)
from scripts.prepare_zenodo_22652_stage1 import (  # noqa: E402
    APPROVED_SHA256,
    DEFAULT_CANDIDATE,
    read_reviewed_candidate,
)
from scripts.stage1_zenodo_22652_api import (  # noqa: E402
    MOCK_MODEL,
    OPENAI_ENDPOINT,
    OPENAI_MODEL,
    decode_stage1_completion,
    decode_text_completion,
    encode_openai_text,
    encode_stage1_request,
    post_mock_completion,
    validate_approval,
)

FILTER_PATH = "workflow/filter_tasks.py"
FILTER_SHA256 = "bca410d5d2bf96b21420fc11b7816d6411e798c06738423a8c40b0bf37a35b5c"
ENVELOPE_SHA256 = "5637c8702cfb252d611b8d6e38d4ec412157a522d1c561ad67d3a6ec1907d3b5"
OPENAI_MAX_TOKENS = 512
APPROVAL_LEDGER = ROOT / ".local/stage1-approval-ledger"
LIVE_STAGE1_BLOCKER = (
    "Live Stage 1 is blocked pending a verified Chat Completions input-token bound "
    "and an enforceable pre-send spending reservation for the API project"
)
TOOL_FREE_NOTES = """\n\nTool-free transport notes:
The user message contains the entire candidate as named files. Inspect those bytes as data.
You cannot access a filesystem or call tools. The curator supplied the input-only preview
as kinematics_preview.txt, so Phase 2 needs no file write. Apply the Phase 1 validation
criteria above and return only the four verdict lines."""


def run_pinned_stage1_mock(
    candidate: Path,
    output: Path,
    *,
    envelope: bytes,
    expected_request_sha256: str,
    expected_candidate_sha256: str,
    port: int,
) -> dict:
    """Call the pinned CLI entry point on a private snapshot with a loopback-only callback."""
    candidate = project_output(candidate)
    output = project_output(output)
    if output.is_relative_to(candidate) or not any(
        output.is_relative_to(ROOT / prefix) and output != ROOT / prefix
        for prefix in (".local", "experiments/runs")
    ):
        raise SafetyError("Use a fresh private output directory outside the candidate")
    files, input_hashes = read_reviewed_candidate(
        candidate, expected_sha256=expected_candidate_sha256
    )
    check_preview(files)
    stage = load_filter()
    prompt = stage["FILTER_PROMPT_TEMPLATE"]
    body = encode_stage1_request(
        envelope,
        expected_request_sha256=expected_request_sha256,
        expected_candidate_sha256=expected_candidate_sha256,
        model=MOCK_MODEL,
        system_instruction=prompt + TOOL_FREE_NOTES,
    )
    output.mkdir(mode=0o700, parents=True, exist_ok=False)
    raw_response_sha256 = None

    def complete_filter():
        nonlocal raw_response_sha256
        raw = post_mock_completion(body, port=port)
        raw_response_sha256 = hashlib.sha256(raw).hexdigest()
        return decode_stage1_completion(raw, expected_model=MOCK_MODEL)["assistant_text"]

    receipt = {
        "evidence_type": "SYNTHETIC",
        "real_stage1_status": "NOT_RUN",
        "external_model_calls": 0,
        "envelope_sha256": expected_request_sha256,
        "wire_body_sha256": hashlib.sha256(body).hexdigest(),
    }
    receipt.update(run_filter(stage, output, files, input_hashes, complete_filter))
    receipt["mock_requests_attempted"] = receipt.pop("filter_requests_attempted")
    receipt["mock_filter_valid"] = receipt.pop("filter_valid")
    receipt["raw_response_sha256"] = raw_response_sha256
    _, final_hashes = read_reviewed_candidate(candidate, expected_sha256=expected_candidate_sha256)
    if input_hashes != final_hashes:
        raise ValueError("Original candidate changed during the filter rehearsal")
    write_json(output / "SYNTHETIC_stage1_integration.json", receipt)
    return receipt


def check_preview(files: dict) -> None:
    if files[PREVIEW] != f"{DATASET}\n\n".encode() + files[DATASET]:
        raise SafetyError("The prebuilt preview differs from the input-only dataset bytes")


def pinned_source(path: str) -> bytes:
    source = subprocess.run(
        ["git", "cat-file", "blob", f"{D3_PIN}:{path}"],
        cwd=ROOT / "external/D3-Gym-codex",
        env={"PATH": os.defpath, "GIT_ALLOW_PROTOCOL": "", "GIT_NO_LAZY_FETCH": "1"},
        check=True,
        capture_output=True,
        timeout=5,
    ).stdout
    return source


def load_filter() -> dict:
    source = pinned_source(FILTER_PATH)
    if hashlib.sha256(source).hexdigest() != FILTER_SHA256:
        raise ValueError("Pinned D3-Gym filter source hash mismatch")
    stage = {"__name__": "pinned_d3_stage1"}
    exec(compile(source, FILTER_PATH, "exec"), stage)
    return stage


def run_filter(stage, output, files, input_hashes, complete_filter) -> dict:
    """Run the pinned CLI over exactly one snapshot and one supplied completion."""
    prompt = stage["FILTER_PROMPT_TEMPLATE"]
    index = "".join(f"{digest}  {name}\n" for name, digest in input_hashes.items())
    candidate_hash = hashlib.sha256(index.encode()).hexdigest()
    snapshot = output / "matched_tasks" / TASK
    for name, data in files.items():
        destination = snapshot / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(data)
    filtered = output / "step1_filtered"
    requests = 0

    def checked_completion(sent_prompt, cwd):
        nonlocal requests
        if requests or sent_prompt != prompt or Path(cwd) != snapshot:
            raise ValueError("Unexpected pinned filter request")
        requests += 1
        return complete_filter()

    stage["call_claude_headless"] = checked_completion
    stage["parse_filter_response"] = parse_filter_response
    argv = [
        FILTER_PATH,
        "--input-dir",
        str(snapshot.parent),
        "--output-dir",
        str(filtered),
        "--max-workers",
        "1",
    ]
    previous_argv = sys.argv
    logger = logging.getLogger()
    previous_handlers, previous_level = logger.handlers[:], logger.level
    try:
        sys.argv = argv
        stage["main"]()
    finally:
        sys.argv = previous_argv
        for handler in logger.handlers[:]:
            if handler not in previous_handlers:
                logger.removeHandler(handler)
                handler.close()
        logger.setLevel(previous_level)

    (summary_path,) = (filtered / "logs").glob("filter_results_*.json")
    summary = json.loads(summary_path.read_bytes())
    if requests != 1 or summary["total_tasks"] != 1 or len(summary["results"]) != 1:
        raise ValueError("Expected one request and one pinned Stage 1 result")
    accepted = filtered / TASK
    accepted_hashes = None
    if summary["valid"] == 1:
        _, accepted_hashes = read_reviewed_candidate(accepted, expected_sha256=candidate_hash)
        if accepted_hashes != input_hashes or summary["results"][0]["filter_result"]["valid"] != 1:
            raise ValueError("Accepted artifact differs from the reviewed candidate or verdict")
    elif accepted.exists():
        raise ValueError("Pinned filter copied a rejected candidate")
    return {
        "filter_requests_attempted": requests,
        "max_workers": 1,
        "d3_gym_commit": D3_PIN,
        "filter_source_sha256": FILTER_SHA256,
        "filter_prompt_sha256": hashlib.sha256(prompt.encode()).hexdigest(),
        "argv": argv,
        "candidate_sha256sum_index": candidate_hash,
        "candidate_file_hashes_sha256": input_hashes,
        "accepted_file_hashes_sha256": accepted_hashes,
        "pinned_filter_summary": summary_path.relative_to(output).as_posix(),
        "pinned_filter_summary_sha256": hashlib.sha256(summary_path.read_bytes()).hexdigest(),
        "filter_valid": summary["valid"],
    }


def private_path(path: Path) -> Path:
    path = project_output(path)
    if not any(
        path.is_relative_to(ROOT / parent) and path != ROOT / parent
        for parent in (".local", "experiments/runs")
    ):
        raise SafetyError("Use a private path under .local/ or experiments/runs/")
    return path


def run_openai_stage1(
    candidate: Path,
    output: Path,
    envelope: bytes,
    *,
    approval: Path | None = None,
    credential_fd: int | None = None,
    mock_completion: Callable[[bytes], tuple[bytes, str | None]] | None = None,
) -> dict:
    """Freeze the wire body offline or exercise the filter with a mock completion."""
    if credential_fd is not None or (approval is not None and mock_completion is None):
        raise SafetyError(LIVE_STAGE1_BLOCKER)
    if mock_completion is not None and approval is None:
        raise ValueError("A mock completion requires a synthetic approval record")

    candidate = project_output(candidate)
    output = private_path(output)
    if output.is_relative_to(candidate):
        raise SafetyError("The run directory must be outside the candidate")
    files, hashes = read_reviewed_candidate(candidate)
    check_preview(files)
    stage = load_filter()
    rubric = stage["FILTER_PROMPT_TEMPLATE"] + TOOL_FREE_NOTES
    base = encode_stage1_request(
        envelope,
        expected_request_sha256=ENVELOPE_SHA256,
        expected_candidate_sha256=APPROVED_SHA256,
        model=OPENAI_MODEL,
        system_instruction=rubric,
    )
    body = encode_openai_text(json.loads(base)["messages"], max_tokens=OPENAI_MAX_TOKENS)
    wire_hash = hashlib.sha256(body).hexdigest()
    receipt = {
        "evidence_type": "OFFLINE_PREFLIGHT",
        "real_stage1_status": "NOT_RUN",
        "outcome": "WIRE_BODY_PREPARED",
        "transport": "direct_programmatic_api",
        "endpoint": OPENAI_ENDPOINT,
        "model": OPENAI_MODEL,
        "d3_gym_commit": D3_PIN,
        "envelope_sha256": ENVELOPE_SHA256,
        "candidate_sha256sum_index": APPROVED_SHA256,
        "candidate_file_hashes_sha256": hashes,
        "wire_body_sha256": wire_hash,
        "wire_body_bytes": len(body),
        "max_completion_tokens": OPENAI_MAX_TOKENS,
        "input_token_upper_bound": None,
        "verified_spending_cap_usd": None,
        "live_stage1_blocker": LIVE_STAGE1_BLOCKER,
        "external_model_requests_attempted": 0,
        "reported_cost_usd": None,
    }
    if mock_completion is not None:
        authorization = validate_approval(private_path(approval), wire_hash)
    output.mkdir(mode=0o700, parents=True, exist_ok=False)
    with (output / "wire_request.json").open("xb") as stream:
        stream.write(body)
    if mock_completion is None:
        write_json(output / "stage1_preflight.json", receipt)
        return receipt

    started = time.monotonic()
    receipt.update(
        evidence_type="SYNTHETIC",
        authorization=authorization,
        started_utc=datetime.now(UTC).isoformat(),
        outcome="NO_REQUEST",
        input_tokens=None,
        output_tokens=None,
    )
    ledger = private_path(APPROVAL_LEDGER)
    ledger.mkdir(mode=0o700, parents=True, exist_ok=True)
    approval_id = hashlib.sha256(authorization["approval_reference"].strip().encode()).hexdigest()
    # Reserve the attempt even if the authorization record was moved or copied.
    write_json(
        ledger / f"{approval_id}.consumed", {"run": str(output), "wire_body_sha256": wire_hash}
    )

    def complete_filter():
        receipt["mock_requests_attempted"] = 1
        raw, request_id = mock_completion(body)
        with (output / "raw_completion.json").open("xb") as stream:
            stream.write(raw)
        receipt.update(
            provider_request_id=request_id,
            raw_response_sha256=hashlib.sha256(raw).hexdigest(),
            outcome="INVALID_RESPONSE",
        )
        try:
            completion = decode_text_completion(raw, expected_model=OPENAI_MODEL)
            text = completion.pop("assistant_text")
            receipt.update(completion)
            receipt["verdict"] = parse_filter_response(text)
        except ValueError:
            raise ValueError("Invalid Stage 1 completion or filter verdict") from None
        receipt["outcome"] = "FILTER_ARTIFACT_UNCONFIRMED"
        return text

    try:
        receipt.update(run_filter(stage, output, files, hashes, complete_filter))
        if "verdict" in receipt:
            read_reviewed_candidate(candidate)
            if receipt["filter_valid"] != receipt["verdict"]["valid"]:
                raise ValueError("Filter verdict and artifact disagree")
            receipt["outcome"] = "ACCEPTED" if receipt["filter_valid"] else "REJECTED"
        else:
            summary = json.loads((output / receipt["pinned_filter_summary"]).read_bytes())
            receipt["failure_reason"] = summary["results"][0]["error"]
    finally:
        receipt["elapsed_seconds"] = round(time.monotonic() - started, 6)
        write_json(output / "stage1_receipt.json", receipt)
    return receipt


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidate", type=Path, default=DEFAULT_CANDIDATE)
    parser.add_argument("--envelope", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--approval", type=Path, help="Live runs are currently blocked")
    parser.add_argument("--credential-fd", type=int, help="Live runs are currently blocked")
    args = parser.parse_args()
    if args.approval is not None or args.credential_fd is not None:
        parser.error(LIVE_STAGE1_BLOCKER)
    try:
        receipt = run_openai_stage1(
            args.candidate,
            args.output,
            private_path(args.envelope).read_bytes(),
        )
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        parser.error(str(error))
    print(json.dumps({key: receipt[key] for key in ("outcome", "wire_body_sha256")}))
    return 0 if receipt["outcome"] in {"WIRE_BODY_PREPARED", "ACCEPTED"} else 1


if __name__ == "__main__":
    sys.exit(main())
