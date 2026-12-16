"""SYNTHETIC offline checks for the strict D3-Gym Judge parser."""

import json

import pytest

from scripts.zenodo_judge_verdict import extract_final_verdict

VERDICT = {"valid": True, "reason": "SYNTHETIC accepted output", "confidence": 0.9}


def test_final_verdict_accepts_one_complete_object():
    assert (
        extract_final_verdict("SYNTHETIC explanation\n" + json.dumps(VERDICT))["verdict"] == VERDICT
    )


@pytest.mark.parametrize(
    "raw",
    [
        json.dumps(VERDICT) + "\n" + json.dumps(VERDICT),
        json.dumps(VERDICT) + "\nSYNTHETIC trailing text",
        '{"valid":true,"valid":false,"reason":"SYNTHETIC","confidence":0.9}',
        json.dumps({**VERDICT, "confidence": 1.2}),
        json.dumps({**VERDICT, "valid": "true"}),
    ],
)
def test_ambiguous_or_invalid_verdict_is_rejected(raw):
    with pytest.raises(ValueError, match="INVALID_MODEL_RESPONSE"):
        extract_final_verdict(raw)
