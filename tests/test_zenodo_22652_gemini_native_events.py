import json

import pytest

from scripts import zenodo_22652_gemini_pilot as pilot

RESPONSE = json.dumps(
    {
        "valid": True,
        "reason": "Scientific output is consistent.",
        "confidence": 1.0,
    }
)


def encode(*events):
    return ("\n".join(json.dumps(e) for e in events) + "\n").encode("utf-8")


def result():
    return {
        "event": "result",
        "result": {
            "status": "SUCCESS",
            "num_turns": 1,
            "response": RESPONSE,
            "usage": {"total_tokens": 42},
        },
    }


def test_native_gemini_result_is_decoded():
    raw = encode(
        {"event": "init", "init": {}},
        {
            "event": "step_update",
            "step_update": {
                "step_index": 1,
                "step_type": "thinking",
                "state": "COMPLETED",
                "text_delta": "Analysis complete.",
            },
        },
        result(),
    )
    parsed = pilot.parse_agy_output(raw)

    assert parsed["format"] == "stream-json"
    assert parsed["num_turns"] == 1
    assert parsed["event_count"] == 3
    assert json.loads(parsed["response_text"])["valid"] is True


def test_native_tool_attempt_is_rejected_even_if_denied():
    raw = encode(
        {"event": "init", "init": {}},
        {
            "event": "step_update",
            "step_update": {
                "step_index": 2,
                "step_type": "tool",
                "state": "ACTIVE",
                "tool_name": "run_command",
                "tool_info": {
                    "name": "run_command",
                    "parameters": {"CommandLine": "python3 -c 'print(1)'"},
                },
            },
        },
        {
            "event": "step_update",
            "step_update": {
                "step_index": 2,
                "step_type": "tool",
                "state": "ERROR",
                "tool_name": "run_command",
                "tool_info": {
                    "name": "run_command",
                    "error": {
                        "type": "TOOL_ERROR",
                        "message": "Permission denied",
                    },
                },
            },
        },
        result(),
    )

    with pytest.raises(Exception) as exc:
        pilot.parse_agy_output(raw)

    assert "UNEXPECTED_TOOL" in str(exc.value)


def test_duplicate_terminal_events_are_rejected():
    with pytest.raises(ValueError, match="Multiple agy terminal"):
        pilot.parse_agy_output(encode(result(), result()))


def test_failed_nested_terminal_is_rejected():
    bad = result()
    bad["result"]["status"] = "FAILED"

    with pytest.raises(ValueError):
        pilot.parse_agy_output(encode(bad))


def test_legacy_stream_json_still_supported():
    raw = encode(
        {
            "type": "result",
            "status": "SUCCESS",
            "num_turns": 1,
            "response": RESPONSE,
        }
    )

    parsed = pilot.parse_agy_output(raw)
    assert json.loads(parsed["response_text"])["valid"] is True


def test_missing_step_payload_is_rejected():
    with pytest.raises(ValueError, match="step_update"):
        pilot.parse_agy_output(encode({"event": "step_update", "step_update": None}, result()))
