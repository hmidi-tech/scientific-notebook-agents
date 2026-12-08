"""Offline SYNTHETIC tests for the LLM conversion pipeline helpers (no model, no Docker)."""

import pytest

from scripts import zenodo_llm_conversion as conv

SYNTHETIC_CSV = b"site,temp_C,depth\nA,1.50,3\nB,2.25,4\nC,3.75,5\nD,4.00,6\n"


def test_headers_expose_no_data_rows():
    summary = conv.headers(SYNTHETIC_CSV)
    assert summary["header"] == ["site", "temp_C", "depth"]
    assert b"1.50" not in repr(summary).encode()


def test_extract_json_accepts_fenced_reply():
    assert conv.extract_json('```json\n{"verdict": "TASK"}\n```') == {"verdict": "TASK"}
    with pytest.raises(ValueError):
        conv.extract_json("no object here")


def test_perturbations_change_bytes_and_keep_header():
    edits = list(conv.perturbations(SYNTHETIC_CSV))
    assert len(edits) == 3
    assert all(e.startswith(b"site,temp_C,depth\n") and e != SYNTHETIC_CSV for e in edits)
    assert b"2.055" in edits[0]  # 1.50 * 1.37; integer columns untouched
    assert b",3\n" in edits[0]


def test_normalized_output_ignores_float_noise_only():
    rows = [{"key": ["A"], "values": [1.0, 2.0]}]
    noisy = [{"key": ["A"], "values": [1.0 + 1e-9, 2.0]}]
    other = [{"key": ["A"], "values": [1.1, 2.0]}]
    assert conv.normalized(rows) == conv.normalized(noisy)
    assert conv.normalized(rows) != conv.normalized(other)
