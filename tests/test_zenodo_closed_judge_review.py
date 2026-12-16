"""SYNTHETIC offline disagreement review checks."""

import json

import pytest

from scripts import zenodo_closed_judge_review as review
from scripts import zenodo_factory_creation as creation


def test_disagreement_review_keeps_model_receipts_unchanged(tmp_path):
    task_id = "task_zenodo_1"
    original = tmp_path / "original"
    closed = tmp_path / "closed"
    for root in (original, closed):
        reference = root / task_id / "reference" / "step2_executed" / task_id
        (reference / "pred_results").mkdir(parents=True)
        (reference / "task_instruction.txt").write_text("SYNTHETIC instruction")
        (reference / "pred_results" / "out.json").write_text("[1]")
    reference_sha = creation.judge_input_fingerprint(original / task_id / "reference", task_id)
    original_judge = original / task_id / "judge" / "step3_validated" / "logs"
    original_judge.mkdir(parents=True)
    original_log = original_judge / f"{task_id}_judge.json"
    original_log.write_text(
        json.dumps(
            {
                "task": task_id,
                "valid": False,
                "raw_response": '{"valid": false, "reason": "SYNTHETIC", "confidence": 1}',
            }
        )
    )
    closed_judge = closed / task_id / "judge" / "step3_validated"
    closed_judge.mkdir(parents=True)
    (closed_judge / "validation-provenance.json").write_text(
        json.dumps(
            {
                "version": "closed-validation-v1",
                "task_id": task_id,
                "judge_model": "gpt-SYNTHETIC",
                "verdict": "PASS",
                "reference_sha256": reference_sha,
                "manual_review_status": "NOT_REVIEWED",
            }
        )
    )
    for root, mode, stage in ((original, "original", "FAILED"), (closed, "closed", "PASS")):
        state = {
            "task_id": task_id,
            "model": "qwen-SYNTHETIC",
            "judge_condition": {"mode": mode, "model": "gpt-SYNTHETIC"},
            "reference": {"state": "PASS", "directory": str(root / task_id / "reference")},
            "judge": {"state": stage, "directory": str(root / task_id / "judge")},
        }
        (root / task_id / "creation-state.json").write_text(json.dumps(state))
    original_before = original_log.read_bytes()
    report = review.review_report(original, closed, [task_id])
    row = report["rows"][0]
    assert report["disagreements"] == 1
    assert row["review_type"] == "DISAGREEMENT"
    assert row["manual_review_status"] == "NOT_REVIEWED"
    assert "SYNTHETIC" not in json.dumps(report)
    review.record_review(closed, row, "human_1", "QWEN_CONFIRMED")
    assert (
        review.review_report(original, closed, [task_id])["rows"][0]["manual_review_status"]
        == "QWEN_CONFIRMED"
    )
    assert original_log.read_bytes() == original_before
    review.record_review(closed, row, "human_2", "CLOSED_CONFIRMED")
    assert (
        review.review_report(original, closed, [task_id])["rows"][0]["manual_review_status"]
        == "CLOSED_CONFIRMED"
    )
    assert len(json.loads((closed / "manual-review.json").read_text())["reviews"][task_id]) == 2
    with pytest.raises(ValueError, match="already recorded"):
        review.record_review(closed, row, "human_2", "CLOSED_CONFIRMED")


def test_review_refuses_non_disagreement(tmp_path):
    with pytest.raises(ValueError, match="disagreeing"):
        review.record_review(tmp_path, {"review_type": "AGREEMENT"}, "human_1", "CLOSED_CONFIRMED")
