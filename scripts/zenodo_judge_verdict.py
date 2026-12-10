"""Strictly extract one final D3-Gym judge verdict from a retained response."""

import json
import math
import re

FENCE = re.compile(r"(?ms)^```([^\n]*)\n(.*?)^```[ \t]*(?=\n|\Z)")
KEYS = {"valid", "reason", "confidence"}


def _pairs(items):
    result = {}
    for key, value in items:
        if key in result:
            raise ValueError("INVALID_MODEL_RESPONSE: duplicate JSON key")
        result[key] = value
    return result


def _constant(value):
    raise ValueError(f"INVALID_MODEL_RESPONSE: nonfinite JSON constant {value}")


def extract_final_verdict(raw):
    """Accept one complete JSON object, optionally after prose or in a final fence.

    Other JSON objects, malformed brace expressions, and trailing text after a
    fenced verdict are ambiguous. Non-JSON code fences are ignored as code.
    """
    if not isinstance(raw, str) or not raw.strip():
        raise ValueError("INVALID_MODEL_RESPONSE: empty response")
    decoder = json.JSONDecoder(object_pairs_hook=_pairs, parse_constant=_constant)
    candidates = []
    outside = list(raw)
    for fence in FENCE.finditer(raw):
        outside[fence.start() : fence.end()] = " " * (fence.end() - fence.start())
        language = fence.group(1).strip().lower()
        if language in ("", "json"):
            try:
                value = decoder.decode(fence.group(2).strip())
            except (ValueError, json.JSONDecodeError) as exc:
                raise ValueError(f"INVALID_MODEL_RESPONSE: malformed JSON fence: {exc}") from exc
            candidates.append((fence.start(), fence.end(), value, "FENCED_JSON"))
    text = "".join(outside)
    cursor = 0
    while (start := text.find("{", cursor)) != -1:
        try:
            value, length = decoder.raw_decode(text[start:])
        except (ValueError, json.JSONDecodeError) as exc:
            raise ValueError(f"INVALID_MODEL_RESPONSE: malformed or ambiguous JSON: {exc}") from exc
        end = start + length
        candidates.append((start, end, value, "PLAIN_JSON"))
        cursor = end
    if len(candidates) != 1:
        raise ValueError("INVALID_MODEL_RESPONSE: expected exactly one verdict object")
    start, end, value, kind = candidates[0]
    if not isinstance(value, dict) or set(value) != KEYS:
        raise ValueError("INVALID_MODEL_RESPONSE: verdict schema differs")
    if type(value["valid"]) is not bool or not isinstance(value["reason"], str):
        raise ValueError("INVALID_MODEL_RESPONSE: invalid verdict fields")
    if not value["reason"].strip():
        raise ValueError("INVALID_MODEL_RESPONSE: empty reason")
    confidence = value["confidence"]
    if type(confidence) not in (int, float) or not math.isfinite(confidence):
        raise ValueError("INVALID_MODEL_RESPONSE: invalid confidence")
    if not 0 <= confidence <= 1:
        raise ValueError("INVALID_MODEL_RESPONSE: confidence outside [0, 1]")
    if raw[end:].strip():
        raise ValueError("INVALID_MODEL_RESPONSE: text after final verdict")
    if "}" in text[:start] or "{" in text[end:]:
        raise ValueError("INVALID_MODEL_RESPONSE: ambiguous JSON boundaries")
    return {"verdict": value, "format": kind, "has_prose": bool(text[:start].strip())}
