"""SYNTHETIC regression tests; these do not execute a native D3 evaluator."""

import pytest

from scientific_notebook_agents.d3.evaluator import (
    TASK95_EVALUATOR_SHA256,
    TASK95_IMAGE,
    EvaluationConfig,
    parse_task95_verdict,
)
from scripts.task95_reference import transform_pdb


def test_reference_matches_hand_calculation_and_preserves_records():
    # SYNTHETIC: (2,3,4) rotated 90 degrees about z, translated (10,20,30).
    line = "HETATM    1  C   SYN A   1       2.000   3.000   4.000  1.00  0.00           C  \r\n"
    source = "REMARK SYNTHETIC\r\n" + line + "CONECT    1\r\n"
    matrix = "0 -1 0 10\n1 0 0 20\n0 0 1 30\n0 0 0 1\n"
    expected = source.replace("   2.000   3.000   4.000", "   7.000  22.000  34.000")
    assert transform_pdb(source, matrix) == expected


@pytest.mark.parametrize("bad", ["nan", "inf", "10000000"])
def test_reference_refuses_nonfinite_and_field_overflow(bad):
    line = "HETATM    1  C   SYN A   1       2.000   3.000   4.000\n"
    with pytest.raises(ValueError):
        transform_pdb(line, f"1 0 0 {bad}\n0 1 0 0\n0 0 1 0\n0 0 0 1\n")


@pytest.mark.parametrize("accepted", [True, False])
def test_reviewed_parser_distinguishes_verdict_from_process_status(accepted):
    text = f"=== Running evaluation ===\nSuccess: {accepted}\nReason: SYNTHETIC example\n"
    assert parse_task95_verdict(text)["passed"] is accepted


@pytest.mark.parametrize(
    "text",
    [
        "Success: True\n",
        "Success: true\nReason: x\n",
        "Success: True\nReason: x\nSuccess: False\nReason: y\n",
        "unreviewed output\nSuccess: True\nReason: x\n",
    ],
)
def test_ambiguous_native_logs_are_never_scored(text):
    with pytest.raises(ValueError):
        parse_task95_verdict(text)


def test_trusted_role_cannot_bypass_image_or_contract_binding():
    args = dict(
        task_id="task_95",
        image=TASK95_IMAGE,
        evidence_type="REAL",
        provenance_url="https://huggingface.co/datasets/osunlp/D3-Gym",
        verdict_contract="task95_text_v1",
        verdict_contract_review_sha256=TASK95_EVALUATOR_SHA256,
        execution_role="TRUSTED_CONTROL",
    )
    assert EvaluationConfig(**args).reviewed_task95
    for key, value in [
        ("task_id", "task_88"),
        ("image", TASK95_IMAGE[:-1] + "0"),
        ("verdict_contract_review_sha256", "a" * 64),
        ("verdict_contract", "json_v1"),
    ]:
        with pytest.raises(ValueError):
            EvaluationConfig(**(args | {key: value}))
