"""Encode and parse Stage 1 and support its loopback and pinned HTTPS transports."""

import hashlib
import json
import re
import ssl
import time
from http.client import HTTPConnection, HTTPException, HTTPSConnection
from pathlib import Path

from scientific_notebook_agents.d3.workflow import parse_filter_response
from scripts.prepare_zenodo_22652_d3 import unique_object
from scripts.prepare_zenodo_22652_stage1 import CANDIDATE_FILES, INSTRUCTION

MOCK_MODEL = "SYNTHETIC-stage1"
MAX_REQUEST_BYTES = 128 * 1024
MAX_RESPONSE_BYTES = 32 * 1024
OPENAI_HOST = "api.openai.com"
OPENAI_PATH = "/v1/chat/completions"
OPENAI_ENDPOINT = f"https://{OPENAI_HOST}{OPENAI_PATH}"
OPENAI_MODEL = "gpt-5.4-mini-2026-03-17"
HTTPS_TIMEOUT = 15


class OpenAIResponseError(ValueError):
    def __init__(self, message: str, request_id: str | None) -> None:
        super().__init__(message)
        self.request_id = request_id


def encode_stage1_request(
    envelope: bytes,
    *,
    expected_request_sha256: str,
    expected_candidate_sha256: str,
    model: str,
    system_instruction: str = INSTRUCTION,
) -> bytes:
    """Bind the frozen envelope and five-file index before encoding the wire body."""
    if len(envelope) > MAX_REQUEST_BYTES:
        raise ValueError("Stage 1 envelope exceeds the request size limit")
    if hashlib.sha256(envelope).hexdigest() != expected_request_sha256:
        raise ValueError("Stage 1 envelope hash differs from the reviewed request")
    request = json.loads(envelope, object_pairs_hook=unique_object)
    if (
        not isinstance(request, dict)
        or set(request) != {"messages", "tools"}
        or request["tools"] != []
    ):
        raise ValueError("Expected a frozen Stage 1 envelope with no tools")
    messages = request["messages"]
    if (
        not isinstance(messages, list)
        or len(messages) != 2
        or messages[0] != {"role": "system", "content": INSTRUCTION}
        or not isinstance(messages[1], dict)
        or set(messages[1]) != {"role", "content"}
        or messages[1]["role"] != "user"
        or not isinstance(messages[1]["content"], str)
    ):
        raise ValueError("Expected the frozen Stage 1 instruction and one file message")
    payload = json.loads(messages[1]["content"], object_pairs_hook=unique_object)
    if not isinstance(payload, dict) or set(payload) != {"files"}:
        raise ValueError("Expected only the five reviewed files in the user message")
    files = payload["files"]
    if not isinstance(files, dict) or set(files) != set(CANDIDATE_FILES):
        raise ValueError("Expected exactly the five reviewed files")
    index = []
    for name in CANDIDATE_FILES:
        content = files[name]
        if not isinstance(content, str) or len(data := content.encode("utf-8")) > 16_384:
            raise ValueError("Expected reviewed UTF-8 file contents of at most 16 KiB each")
        index.append(f"{hashlib.sha256(data).hexdigest()}  {name}\n")
    if hashlib.sha256("".join(index).encode()).hexdigest() != expected_candidate_sha256:
        raise ValueError("Stage 1 file hash index differs from the reviewed candidate")
    body = json.dumps(
        {
            "messages": [{"role": "system", "content": system_instruction}, messages[1]],
            "tools": [],
            "model": model,
            "stream": False,
            "n": 1,
            "temperature": 0,
            "max_tokens": 512,
        }
    ).encode()
    if len(body) > MAX_REQUEST_BYTES:
        raise ValueError("Stage 1 wire body exceeds the request size limit")
    return body


def decode_text_completion(raw: bytes, *, expected_model: str) -> dict:
    """Require one normally finished tool-free text choice and validate usage."""
    if len(raw) > MAX_RESPONSE_BYTES:
        raise ValueError("Stage 1 response exceeds the size limit")
    data = json.loads(raw, object_pairs_hook=unique_object)
    if not isinstance(data, dict) or data.get("object") != "chat.completion":
        raise ValueError("Expected a chat completion object")
    if data.get("model") != expected_model:
        raise ValueError("Reported model differs from the expected model")
    response_id = data.get("id")
    if not isinstance(response_id, str) or not response_id.strip():
        raise ValueError("Missing completion ID")
    choices = data.get("choices")
    if not isinstance(choices, list) or len(choices) != 1 or not isinstance(choices[0], dict):
        raise ValueError("Expected exactly one completion choice")
    choice = choices[0]
    if (
        type(choice.get("index")) is not int
        or choice["index"] != 0
        or choice.get("finish_reason") != "stop"
    ):
        raise ValueError("Expected a normally completed response from choice zero")
    message = choice.get("message")
    if (
        not isinstance(message, dict)
        or message.get("role") != "assistant"
        or not isinstance(message.get("content"), str)
        or message.get("tool_calls") not in (None, [])
        or message.get("function_call") is not None
        or message.get("refusal") is not None
    ):
        raise ValueError("Expected completed assistant text without tool calls or refusal")
    usage = data.get("usage", {})
    if usage is None:
        usage = {}
    if not isinstance(usage, dict):
        raise ValueError("Invalid completion usage metadata")
    input_tokens, output_tokens = usage.get("prompt_tokens"), usage.get("completion_tokens")
    if any(
        value is not None and (type(value) is not int or value < 0)
        for value in (input_tokens, output_tokens)
    ):
        raise ValueError("Invalid completion token count")
    return {
        "reported_model": expected_model,
        "completion_id": response_id,
        "assistant_text": message["content"],
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
    }


def decode_stage1_completion(raw: bytes, *, expected_model: str) -> dict:
    completion = decode_text_completion(raw, expected_model=expected_model)
    return {**completion, "verdict": parse_filter_response(completion["assistant_text"])}


def encode_openai_text(messages: list, *, max_tokens: int) -> bytes:
    """Use the documented stateless, tool-free Chat Completions schema."""
    body = json.dumps(
        {
            "model": OPENAI_MODEL,
            "messages": messages,
            "stream": False,
            "reasoning_effort": "none",
            "service_tier": "default",
            "store": False,
            "n": 1,
            "max_completion_tokens": max_tokens,
        },
        ensure_ascii=True,
        allow_nan=False,
    ).encode()
    if len(body) > MAX_REQUEST_BYTES:
        raise ValueError("OpenAI wire body exceeds the request size limit")
    return body


def post_openai_completion(body: bytes, token: str) -> tuple[bytes, str | None]:
    """One direct TLS request; the caller must enforce authorization and billing."""
    # Construct explicitly so SSLKEYLOGFILE cannot log the TLS session keys.
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    context.load_default_certs()
    connection = HTTPSConnection(OPENAI_HOST, timeout=HTTPS_TIMEOUT, context=context)
    request_id = None
    try:
        connection.request(
            "POST",
            OPENAI_PATH,
            body,
            {"Content-Type": "application/json", "Authorization": f"Bearer {token}"},
        )
        response = connection.getresponse()
        request_id = response.getheader("x-request-id")
        if request_id and re.fullmatch(r"[A-Za-z0-9_-]{1,128}", request_id) is None:
            request_id = None
        if response.status != 200:
            raise OpenAIResponseError(f"OpenAI returned HTTP {response.status}", request_id)
        if response.headers.get_content_type() != "application/json":
            raise OpenAIResponseError("OpenAI did not return application/json", request_id)
        raw = response.read(MAX_RESPONSE_BYTES + 1)
        if len(raw) > MAX_RESPONSE_BYTES:
            raise OpenAIResponseError("OpenAI response exceeds the size limit", request_id)
        return raw, request_id
    except (OSError, HTTPException):
        raise OpenAIResponseError(
            "HTTPS delivery or response failed; the attempt was consumed", request_id
        ) from None
    finally:
        connection.close()


def validate_approval(approval: Path, wire_hash: str) -> dict:
    """Check attestation fields and the wire hash for synthetic adapter tests."""
    expected = {
        "endpoint": OPENAI_ENDPOINT,
        "model": OPENAI_MODEL,
        "wire_body_sha256": wire_hash,
        "request_limit": 1,
        "spending_cap_usd": "0.01",
    }
    data = json.loads(approval.read_bytes(), object_pairs_hook=unique_object)
    references = ("approval_reference", "spending_control_reference")
    if (
        not isinstance(data, dict)
        or set(data) != (expected.keys() | set(references))
        or type(data["request_limit"]) is not int
        or any(data[key] != value for key, value in expected.items())
        or any(
            not isinstance(data[key], str)
            or not 0 < len(data[key].strip()) <= 256
            or any(character in data[key] for character in "<>\r\n")
            for key in references
        )
    ):
        raise ValueError("The approval must bind this exact request and external spending control")
    return data


def post_mock_completion(body: bytes, *, port: int) -> bytes:
    """Send one prepared request to the loopback mock without redirects or credentials."""
    if type(port) is not int or not 1 <= port <= 65535:
        raise ValueError("Expected a numeric loopback port")
    connection = HTTPConnection("127.0.0.1", port, timeout=5)
    try:
        connection.request(
            "POST", "/v1/chat/completions", body, {"Content-Type": "application/json"}
        )
        response = connection.getresponse()
        if response.status != 200:
            raise ValueError(f"Stage 1 mock returned HTTP {response.status}")
        if response.headers.get_content_type() != "application/json":
            raise ValueError("Expected an application/json completion")
        return response.read(MAX_RESPONSE_BYTES + 1)
    finally:
        connection.close()


def run_mock_stage1(
    envelope: bytes, *, expected_request_sha256: str, expected_candidate_sha256: str, port: int
) -> dict:
    """Send one uncredentialed synthetic request to a local mock. Copy no candidate."""
    body = encode_stage1_request(
        envelope,
        expected_request_sha256=expected_request_sha256,
        expected_candidate_sha256=expected_candidate_sha256,
        model=MOCK_MODEL,
    )
    started = time.monotonic()
    raw = post_mock_completion(body, port=port)
    completion = decode_stage1_completion(raw, expected_model=MOCK_MODEL)
    return {
        **completion,
        "evidence_type": "SYNTHETIC",
        "transport": "direct_api_loopback_mock",
        "real_stage1_status": "NOT_RUN",
        "mock_filter_status": "ACCEPTED" if completion["verdict"]["valid"] == 1 else "REJECTED",
        "mock_request_count": 1,
        "external_model_calls": 0,
        "elapsed_seconds": time.monotonic() - started,
        "request_sha256": expected_request_sha256,
        "candidate_sha256sum_index": expected_candidate_sha256,
        "wire_body_sha256": hashlib.sha256(body).hexdigest(),
        "raw_response_sha256": hashlib.sha256(raw).hexdigest(),
        "reported_cost": None,
    }
