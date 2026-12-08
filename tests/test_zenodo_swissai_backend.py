"""Offline tests for the Swiss AI research-platform synthesis transport.

No real provider is ever contacted. A fake ``requests.post`` returns canned
HTTP responses so we can verify that each provider/transport condition maps
to a distinct, inspectable outcome and that the key is read from the
environment, never fabricated, never logged. These tests also confirm the
transport integrates with ``ModelBackend`` through the same cache, budget and
validation path as the CLI backend.
"""

import json

import pytest

from scripts import zenodo_factory_synthesis as synthesis
from scripts import zenodo_swissai_backend as swissai


class _FakeResponse:
    def __init__(self, status_code, payload, *, raw=None):
        self.status_code = status_code
        self._payload = payload
        self._raw = raw

    def json(self):
        if self._raw is not None:
            raise ValueError("not json")
        return self._payload


def _config(**kw):
    return swissai.SwissAIConfig(model=swissai.VERIFIED_MODEL, **kw)


def _chat_payload(content, *, finish="stop", usage=None):
    return {
        "choices": [{"message": {"content": content}, "finish_reason": finish}],
        "usage": usage or {"prompt_tokens": 50, "completion_tokens": 70, "total_tokens": 120},
    }


@pytest.fixture
def key(monkeypatch):
    monkeypatch.setenv(swissai.API_KEY_ENV, "secret-value-never-printed")


def test_missing_credentials_is_explicit(monkeypatch):
    monkeypatch.delenv(swissai.API_KEY_ENV, raising=False)
    client = swissai.SwissAIChatClient(_config())
    outcome = client.complete([{"role": "user", "content": "hi"}])
    assert outcome.kind == swissai.MISSING_CREDENTIALS
    assert not outcome.ok
    # The detail names the variable but never a key value.
    assert "secret" not in outcome.detail.lower()


def test_missing_messages_argument_is_explicit(key):
    client = swissai.SwissAIChatClient(_config())
    outcome = client.complete([])
    assert outcome.kind == swissai.MISSING_ARGUMENT


def test_missing_model_fails_at_construction():
    with pytest.raises(ValueError):
        swissai.SwissAIChatClient(swissai.SwissAIConfig(model=""))


def test_thinking_flag_is_passed_through():
    client = swissai.SwissAIChatClient(_config(enable_thinking=False, max_tokens=256))
    body = client.build_request([{"role": "user", "content": "x"}])
    assert body["chat_template_kwargs"] == {"enable_thinking": False}
    assert body["max_tokens"] == 256
    assert body["model"] == swissai.VERIFIED_MODEL


def test_key_is_not_in_request_body(key):
    client = swissai.SwissAIChatClient(_config())
    body = client.build_request([{"role": "user", "content": "x"}])
    assert "secret-value-never-printed" not in json.dumps(body)


def test_successful_completion(key, monkeypatch):
    captured = {}

    def fake_post(url, headers, json, timeout):
        captured["url"] = url
        captured["auth"] = headers["Authorization"]
        return _FakeResponse(200, _chat_payload('{"recipes": []}'))

    monkeypatch.setattr(swissai.requests, "post", fake_post)
    client = swissai.SwissAIChatClient(_config())
    outcome = client.complete([{"role": "user", "content": "x"}])
    assert outcome.kind == swissai.OK
    assert outcome.content == '{"recipes": []}'
    assert outcome.usage["total_tokens"] == 120
    assert captured["url"].endswith("/v1/chat/completions")
    assert captured["auth"] == "Bearer secret-value-never-printed"


def test_stdlib_transport_uses_the_same_bounded_contract(key, monkeypatch):
    from io import BytesIO
    from types import SimpleNamespace

    class Response(BytesIO):
        status = 200

    def open_request(request, timeout):
        assert request.full_url == swissai.DEFAULT_BASE_URL + "/chat/completions"
        assert request.get_header("Authorization") == "Bearer secret-value-never-printed"
        assert json.loads(request.data)["max_tokens"] == 256
        assert timeout == 10
        return Response(json.dumps(_chat_payload('{"recipes": []}')).encode())

    monkeypatch.setattr(swissai, "requests", None)
    monkeypatch.setattr(swissai, "build_opener", lambda *_: SimpleNamespace(open=open_request))
    outcome = swissai.SwissAIChatClient(_config(max_tokens=256, timeout=10)).complete(
        [{"role": "user", "content": "SYNTHETIC example"}]
    )
    assert outcome.kind == swissai.OK
    assert outcome.usage["total_tokens"] == 120


def test_http_error_is_classified(key, monkeypatch):
    def fake_post(url, headers, json, timeout):
        return _FakeResponse(429, {"error": {"type": "rate_limit"}})

    monkeypatch.setattr(swissai.requests, "post", fake_post)
    outcome = swissai.SwissAIChatClient(_config()).complete([{"role": "user", "content": "x"}])
    assert outcome.kind == swissai.HTTP_ERROR
    assert outcome.http_status == 429
    assert "rate_limit" in outcome.detail


def test_transport_failure_is_classified(key, monkeypatch):
    def boom(*a, **k):
        raise swissai.requests.exceptions.ConnectionError("down")

    monkeypatch.setattr(swissai.requests, "post", boom)
    outcome = swissai.SwissAIChatClient(_config()).complete([{"role": "user", "content": "x"}])
    assert outcome.kind == swissai.TRANSPORT_FAILURE


def test_invalid_json_body_is_classified(key, monkeypatch):
    monkeypatch.setattr(
        swissai.requests, "post", lambda *a, **k: _FakeResponse(200, None, raw="<html>")
    )
    outcome = swissai.SwissAIChatClient(_config()).complete([{"role": "user", "content": "x"}])
    assert outcome.kind == swissai.INVALID_JSON


def test_empty_completion_is_classified(key, monkeypatch):
    # Thinking-enabled responses can return null content.
    monkeypatch.setattr(
        swissai.requests, "post", lambda *a, **k: _FakeResponse(200, _chat_payload(None))
    )
    outcome = swissai.SwissAIChatClient(_config()).complete([{"role": "user", "content": "x"}])
    assert outcome.kind == swissai.EMPTY_COMPLETION


def test_token_budget_exhaustion_is_classified(key, monkeypatch):
    monkeypatch.setattr(
        swissai.requests,
        "post",
        lambda *a, **k: _FakeResponse(200, _chat_payload('{"recipes"', finish="length")),
    )
    outcome = swissai.SwissAIChatClient(_config()).complete([{"role": "user", "content": "x"}])
    assert outcome.kind == swissai.TOKEN_BUDGET_EXHAUSTED
    assert outcome.finish_reason == "length"


# --- transport integration with ModelBackend -------------------------------


def _notebook_source():
    return {"id": 12345, "sha256": "a" * 64, "path": "notebook.ipynb", "commit": "b" * 40}


def _analysis():
    return {
        "cell_count": 8,
        "headings": [],
        "imports": ["pandas"],
        "data_paths": ["observations.csv"],
        "relevant_cells": [{"index": 2, "calls": [], "data_paths": ["observations.csv"]}],
        "subtasks": [{"cell": 4, "slice": [2, 4], "operations": ["mean"]}],
        "automatic_proposals": [],
    }


def _assets():
    return {
        "observations.csv": {
            "notebook_id": 12345,
            "path": "observations.csv",
            "measure": "temperature",
            "unit": "°C",
            "group": ["station"],
            "domain": "Climatology",
            "population": "the published station sample",
            "asset": {
                "url": "https://raw.githubusercontent.com/owner/repo/" + "c" * 40 + "/d.csv",
                "bytes": 1024,
                "sha256": "d" * 64,
                "filename": "observations.csv",
                "license": "MIT",
                "license_url": "https://github.com/owner/repo/blob/main/LICENSE",
                "attribution": "Example authors.",
            },
        }
    }


GOOD_RECIPES = {
    "recipes": [
        {
            "template": "describe",
            "filename": "observations.csv",
            "columns": ["temperature"],
            "group": ["station"],
            "cells": [2, 4],
            "scientific_relation": "DERIVED_SUBTASK",
        }
    ]
}


def test_make_transport_parses_model_json(key, monkeypatch):
    monkeypatch.setattr(
        swissai.requests,
        "post",
        lambda *a, **k: _FakeResponse(200, _chat_payload(json.dumps(GOOD_RECIPES))),
    )
    transport = swissai.make_transport(_config())
    payload = {"notebook_id": 1, "x": 1}
    parsed = transport(payload)
    assert parsed == GOOD_RECIPES
    assert transport.last_outcome.kind == swissai.OK


def test_make_transport_reports_failure_without_fabrication(key, monkeypatch):
    monkeypatch.setattr(
        swissai.requests, "post", lambda *a, **k: _FakeResponse(503, {"error": "down"})
    )
    transport = swissai.make_transport(_config())
    assert transport({"notebook_id": 1}) is None
    assert transport.last_outcome.kind == swissai.HTTP_ERROR


def test_make_transport_blocks_oversized_context_before_request(key, monkeypatch):
    def forbidden_post(*args, **kwargs):
        raise AssertionError("oversized input must not reach the provider")

    monkeypatch.setattr(swissai.requests, "post", forbidden_post)
    transport = swissai.make_transport(_config(max_context_bytes=32))
    assert transport({"notebook_id": 1}) is None
    assert transport.last_outcome.kind == swissai.INPUT_CONTEXT_TOO_LARGE


def test_model_backend_uses_swissai_transport(tmp_path, key, monkeypatch):
    monkeypatch.setattr(
        swissai.requests,
        "post",
        lambda *a, **k: _FakeResponse(200, _chat_payload(json.dumps(GOOD_RECIPES))),
    )
    cache = tmp_path / "cache"
    cache.mkdir(parents=True, exist_ok=True)
    (cache / "model-budget-ceiling").write_text("4")
    transport = swissai.make_transport(_config())
    backend = synthesis.ModelBackend(
        cache, transport=transport, budget_dir=cache, model=swissai.VERIFIED_MODEL
    )
    produced = list(backend.proposals(_notebook_source(), _analysis(), _assets()))
    assert len(produced) == 1
    recipe = produced[0]
    assert recipe["synthesis"] == "UNATTENDED_MODEL"
    assert recipe["slug"].startswith("model_")
    assert recipe["model"] == swissai.VERIFIED_MODEL
    assert backend.stats["model_calls"] == 1

    # A cache-only resume reuses the stored response and bills nothing.
    resume = synthesis.ModelBackend(cache, model=swissai.VERIFIED_MODEL)
    again = list(resume.proposals(_notebook_source(), _analysis(), _assets()))
    assert [r["slug"] for r in again] == [recipe["slug"]]
    assert resume.stats["cache_hits"] == 1
    assert resume.stats["model_calls"] == 0


def test_transport_failure_records_outcome_not_empty_science(tmp_path, key, monkeypatch):
    def boom(*a, **k):
        raise swissai.requests.exceptions.ConnectionError("down")

    monkeypatch.setattr(swissai.requests, "post", boom)
    cache = tmp_path / "cache"
    cache.mkdir(parents=True, exist_ok=True)
    (cache / "model-budget-ceiling").write_text("4")
    transport = swissai.make_transport(_config())
    backend = synthesis.ModelBackend(
        cache, transport=transport, budget_dir=cache, model=swissai.VERIFIED_MODEL
    )
    produced = list(backend.proposals(_notebook_source(), _analysis(), _assets()))
    assert produced == []
    assert backend.stats["model_calls"] == 1
    assert backend.stats["last_outcome"] == swissai.TRANSPORT_FAILURE
    # No response cache file was written, so nothing can later masquerade as a
    # result. The budget ledger still records the (failed) reserved attempt.
    cached = [p for p in cache.glob("*.json") if p.name != "model-budget.json"]
    assert cached == []


def test_command_and_transport_are_mutually_exclusive(tmp_path):
    with pytest.raises(ValueError):
        synthesis.ModelBackend(
            tmp_path, command=["true"], transport=lambda p: None, budget_dir=tmp_path
        )
