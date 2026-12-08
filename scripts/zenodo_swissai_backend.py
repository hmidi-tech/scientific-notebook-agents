"""OpenAI-compatible transport for the Swiss AI Research Platform.

This module provides a minimal, dependency-light client for the academic
Swiss AI inference endpoint (``/v1/chat/completions``) that plugs into the
existing ``ModelBackend`` synthesis abstraction as a *transport*. All of the
scientific safety machinery (content-addressed cache, single-call budget
ledger, structured-proposal validation, independent oracle, Docker replay)
stays in ``zenodo_factory_synthesis.ModelBackend``; this file only turns one
prepared context payload into one provider call and returns a *typed* outcome.

Design rules enforced here:

* The API key is read from the ``SWISSAI_RESEARCH_API_KEY`` environment
  variable on demand. It is never logged, never written to disk, never placed
  in a returned object, and never interpolated into any model-visible text.
* Missing credentials or a missing model/base URL fail *explicitly* with a
  typed outcome; they are never silently downgraded to an empty proposal.
* Every non-success path is a distinct, inspectable outcome so the caller can
  tell a genuine empty-science answer apart from a transport failure, an
  invalid JSON body, an empty completion, or a token-budget exhaustion.
* ``enable_thinking`` is passed through ``chat_template_kwargs`` exactly as
  the verified smoke test requires; disabling it is the default for
  structured extraction because thinking returns ``null`` final content.

The transport uses the standard library when ``requests`` is unavailable.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from types import SimpleNamespace
from typing import Any
from urllib.error import HTTPError
from urllib.request import HTTPRedirectHandler, Request, build_opener

try:  # requests is an installed runtime dependency; guard so imports never break.
    import requests
except ImportError:  # pragma: no cover - exercised only without requests
    requests = None  # type: ignore[assignment]

DEFAULT_BASE_URL = "https://api.swissai.svc.cscs.ch/v1"
VERIFIED_MODEL = "SwissAI-Research/Qwen/Qwen3.8-27B"
API_KEY_ENV = "SWISSAI_RESEARCH_API_KEY"

# Models the platform lists that the task names explicitly. Keeping this as a
# reference set documents what is selectable; it is NOT an allow-list that the
# backend iterates over, and the backend never calls a model it was not asked
# to call.
KNOWN_MODELS = (
    VERIFIED_MODEL,
    "CSCS-Inference/Qwen/Qwen3.8-Flash-Next-FP8",
    "CSCS-Inference/zai-org/GLM-5.3",
    "CSCS-Inference/zai-org/GLM-5.3-Flash",
    "RCP-AIaaS/moonshotai/Kimi-K3.1-Pro",
    "RCP-AIaaS/openai/gpt-oss-120b",
)

# Outcome kinds. Each is a terminal classification of one request attempt and
# must never be collapsed into "no proposal" by the caller.
OK = "OK"
MISSING_CREDENTIALS = "MISSING_CREDENTIALS"
MISSING_ARGUMENT = "MISSING_ARGUMENT"
TRANSPORT_FAILURE = "TRANSPORT_FAILURE"
HTTP_ERROR = "HTTP_ERROR"
INVALID_JSON = "INVALID_JSON"
EMPTY_COMPLETION = "EMPTY_COMPLETION"
TOKEN_BUDGET_EXHAUSTED = "TOKEN_BUDGET_EXHAUSTED"
DEPENDENCY_MISSING = "DEPENDENCY_MISSING"
INPUT_CONTEXT_TOO_LARGE = "INPUT_CONTEXT_TOO_LARGE"
MAX_RESPONSE_BYTES = 1_048_576


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


@dataclass
class SwissAIOutcome:
    """Typed result of exactly one provider attempt.

    ``content`` is the model's textual completion (only on ``OK``). ``usage``
    carries the provider's token accounting when present. ``kind`` is the
    terminal classification; ``detail`` is a short, credential-free message.
    """

    kind: str
    content: str | None = None
    usage: dict[str, Any] = field(default_factory=dict)
    finish_reason: str | None = None
    http_status: int | None = None
    detail: str = ""

    @property
    def ok(self) -> bool:
        return self.kind == OK


@dataclass
class SwissAIConfig:
    """Configuration for one Swiss AI chat-completions client.

    All fields are plain data; the API key is deliberately absent here so a
    config object can be logged safely. The key is fetched from the
    environment at call time by :class:`SwissAIChatClient`.
    """

    model: str = VERIFIED_MODEL
    base_url: str = DEFAULT_BASE_URL
    enable_thinking: bool = False
    max_tokens: int = 2048
    timeout: float = 120.0
    temperature: float = 0.0
    max_context_bytes: int | None = None
    # Extra per-model request fields. The task warns that not all models accept
    # identical parameters, so callers may add/remove keys per model instead of
    # the client assuming a universal schema.
    extra_body: dict[str, Any] = field(default_factory=dict)


class SwissAIChatClient:
    """Minimal OpenAI-compatible client for one Swiss AI model.

    One instance is bound to one model/config. It performs no retries beyond
    the caller's single-call budget and keeps no state between calls, so the
    content-addressed cache in ``ModelBackend`` remains the single source of
    truth for resumability.
    """

    def __init__(self, config: SwissAIConfig):
        if not config.model:
            raise ValueError("SwissAIChatClient requires a model id")
        if not config.base_url:
            raise ValueError("SwissAIChatClient requires a base URL")
        if config.max_context_bytes is not None and config.max_context_bytes < 1:
            raise ValueError("max_context_bytes must be positive")
        self.config = config

    def _api_key(self) -> str | None:
        key = os.environ.get(API_KEY_ENV)
        return key if key else None

    def _chat_url(self) -> str:
        base = self.config.base_url.rstrip("/")
        return f"{base}/chat/completions"

    def build_request(self, messages: list[dict[str, Any]]) -> dict[str, Any]:
        """Assemble the request body without any credential material."""
        body: dict[str, Any] = {
            "model": self.config.model,
            "messages": messages,
            "max_tokens": self.config.max_tokens,
            "temperature": self.config.temperature,
            # Verified parameter that disables server-side thinking so the
            # final content is a usable JSON object rather than null.
            "chat_template_kwargs": {"enable_thinking": self.config.enable_thinking},
        }
        body.update(self.config.extra_body)
        return body

    def complete(self, messages: list[dict[str, Any]]) -> SwissAIOutcome:
        """Perform one chat-completions call and classify the outcome.

        Never raises for an expected provider/transport problem: each is a
        typed :class:`SwissAIOutcome`. Only genuine programming errors (e.g. a
        malformed ``messages`` argument) propagate.
        """
        if not messages:
            return SwissAIOutcome(MISSING_ARGUMENT, detail="messages must be non-empty")
        key = self._api_key()
        if key is None:
            return SwissAIOutcome(
                MISSING_CREDENTIALS,
                detail=f"{API_KEY_ENV} is not set in this environment",
            )
        headers = {
            "Authorization": f"Bearer {key}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }
        body = self.build_request(messages)
        if requests is None:
            return self._stdlib_call(headers, body)
        try:
            response = requests.post(
                self._chat_url(),
                headers=headers,
                json=body,
                timeout=self.config.timeout,
            )
        except requests.exceptions.RequestException as exc:  # type: ignore[union-attr]
            # Connection, TLS, DNS, read timeout: a transport failure, never
            # an empty scientific answer.
            return SwissAIOutcome(TRANSPORT_FAILURE, detail=type(exc).__name__)
        return self._classify(response)

    def _stdlib_call(self, headers, body):
        request = Request(
            self._chat_url(),
            data=json.dumps(body).encode("utf-8"),
            headers=headers,
            method="POST",
        )
        try:
            try:
                response = build_opener(_NoRedirect()).open(request, timeout=self.config.timeout)
            except HTTPError as exc:
                response = exc
            with response:
                status = response.status
                raw = response.read(MAX_RESPONSE_BYTES + 1)
        except OSError as exc:
            return SwissAIOutcome(TRANSPORT_FAILURE, detail=type(exc).__name__)
        if len(raw) > MAX_RESPONSE_BYTES:
            return SwissAIOutcome(INVALID_JSON, http_status=status, detail="response too large")
        return self._classify(SimpleNamespace(status_code=status, json=lambda: json.loads(raw)))

    def _classify(self, response: Any) -> SwissAIOutcome:
        status = getattr(response, "status_code", None)
        try:
            payload = response.json()
        except ValueError:
            return SwissAIOutcome(
                INVALID_JSON,
                http_status=status,
                detail="response body was not JSON",
            )
        if status is not None and status >= 400:
            # Surface the provider's error type/message but never the key.
            message = ""
            if isinstance(payload, dict):
                err = payload.get("error")
                if isinstance(err, dict):
                    message = str(err.get("type") or err.get("message") or "")
                elif isinstance(err, str):
                    message = err
            if key := self._api_key():
                message = message.replace(key, "[redacted]")
            return SwissAIOutcome(HTTP_ERROR, http_status=status, detail=message[:200])
        choices = payload.get("choices") if isinstance(payload, dict) else None
        usage = payload.get("usage") if isinstance(payload, dict) else {}
        usage = usage if isinstance(usage, dict) else {}
        if not choices:
            return SwissAIOutcome(
                EMPTY_COMPLETION,
                usage=usage,
                http_status=status,
                detail="no choices returned",
            )
        choice = choices[0] if isinstance(choices[0], dict) else {}
        finish = choice.get("finish_reason")
        message = choice.get("message") if isinstance(choice.get("message"), dict) else {}
        content = message.get("content")
        if finish == "length":
            # The model hit the token ceiling before finishing: treat the
            # (possibly truncated) body as budget exhaustion, not a result.
            return SwissAIOutcome(
                TOKEN_BUDGET_EXHAUSTED,
                usage=usage,
                finish_reason=finish,
                http_status=status,
                detail="completion truncated at max_tokens",
            )
        if not isinstance(content, str) or not content.strip():
            # Thinking-enabled responses can return null content; that is an
            # empty completion for our structured-extraction purpose.
            return SwissAIOutcome(
                EMPTY_COMPLETION,
                usage=usage,
                finish_reason=finish,
                http_status=status,
                detail="null or blank final content",
            )
        return SwissAIOutcome(
            OK,
            content=content,
            usage=usage,
            finish_reason=finish,
            http_status=status,
        )


def build_messages(payload: dict[str, Any]) -> list[dict[str, Any]]:
    """Turn a factory context payload into OpenAI-style chat messages.

    The payload is the deterministic, gold-free context produced by
    ``zenodo_factory_synthesis.context_payload``. The system message states
    the strict JSON contract; the user message is the payload itself. No
    credential or gold material is ever included.
    """
    system = (
        "You are a scientific data-analysis task designer. You are given a "
        "notebook's static analysis and a set of authorized datasets with "
        "their real column schemas. Propose reproducible summary computations "
        "over those datasets. Respond with a single JSON object only, no prose "
        "and no markdown fences. The object must have a 'recipes' array. Each "
        "recipe is an object with these exact keys: 'template' (one of the "
        "supported templates), 'filename' (exactly one authorized dataset "
        "filename), 'columns' (a JSON array of real column names), 'group' (a "
        "JSON array of grouping column names, empty [] for a single group), "
        "and 'cells' (a JSON array of integer source cell indices). For the "
        "'summary' template also include 'metric'. Use real columns only and "
        "do not invent datasets or columns that are not listed."
    )
    user = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return [
        {"role": "system", "content": system},
        {"role": "user", "content": user},
    ]


def make_transport(config: SwissAIConfig):
    """Return a ``ModelBackend`` transport callable backed by Swiss AI.

    The transport takes the prepared context payload and returns either a
    parsed ``{"recipes": [...]}`` dict on success, or ``None`` on any
    non-success outcome. It records the last outcome on ``.last_outcome`` so
    the caller can log *why* a call produced nothing without conflating an
    infrastructure failure with an empty scientific answer.
    """
    client = SwissAIChatClient(config)

    def transport(payload: dict[str, Any]) -> dict[str, Any] | None:
        messages = build_messages(payload)
        if config.max_context_bytes is not None:
            context_bytes = len(
                json.dumps(
                    messages, ensure_ascii=False, sort_keys=True, separators=(",", ":")
                ).encode("utf-8")
            )
            if context_bytes > config.max_context_bytes:
                transport.last_outcome = SwissAIOutcome(
                    INPUT_CONTEXT_TOO_LARGE,
                    detail=f"serialized input context exceeds {config.max_context_bytes} bytes",
                )
                return None
        outcome = client.complete(messages)
        transport.last_outcome = outcome  # type: ignore[attr-defined]
        if not outcome.ok or outcome.content is None:
            return None
        try:
            parsed = json.loads(outcome.content)
        except ValueError:
            transport.last_outcome = SwissAIOutcome(  # type: ignore[attr-defined]
                INVALID_JSON,
                usage=outcome.usage,
                http_status=outcome.http_status,
                detail="model content was not valid JSON",
            )
            return None
        if not isinstance(parsed, dict) or "recipes" not in parsed:
            transport.last_outcome = SwissAIOutcome(  # type: ignore[attr-defined]
                INVALID_JSON,
                usage=outcome.usage,
                http_status=outcome.http_status,
                detail="model JSON lacked a 'recipes' array",
            )
            return None
        return parsed

    transport.last_outcome = None  # type: ignore[attr-defined]
    transport.client = client  # type: ignore[attr-defined]
    return transport


def _cli(argv=None):
    """Minimal one-shot connectivity check against the Swiss AI endpoint.

    Reads ``SWISSAI_RESEARCH_API_KEY`` from the environment, sends one tiny
    chat-completions request with thinking disabled, and prints a credential-
    free JSON summary of the typed outcome. It never prints the key and never
    writes anything. This is a smoke test, not a benchmark.
    """
    import argparse

    parser = argparse.ArgumentParser(description="Swiss AI one-shot smoke test")
    parser.add_argument("--model", default=VERIFIED_MODEL)
    parser.add_argument("--base-url", default=DEFAULT_BASE_URL)
    parser.add_argument("--max-tokens", type=int, default=70)
    parser.add_argument("--timeout", type=float, default=30.0)
    parser.add_argument("--thinking", action="store_true")
    parser.add_argument(
        "--prompt",
        default='Reply with the JSON object {"ok": true} and nothing else.',
    )
    args = parser.parse_args(argv)

    config = SwissAIConfig(
        model=args.model,
        base_url=args.base_url,
        enable_thinking=args.thinking,
        max_tokens=args.max_tokens,
        timeout=args.timeout,
    )
    client = SwissAIChatClient(config)
    outcome = client.complete([{"role": "user", "content": args.prompt}])
    summary = {
        "model": args.model,
        "kind": outcome.kind,
        "ok": outcome.ok,
        "finish_reason": outcome.finish_reason,
        "http_status": outcome.http_status,
        "usage": outcome.usage,
        "content_preview": (outcome.content or "")[:200],
        "detail": outcome.detail,
    }
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0 if outcome.ok else 1


if __name__ == "__main__":
    raise SystemExit(_cli())
