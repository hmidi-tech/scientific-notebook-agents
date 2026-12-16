"""SYNTHETIC checks for private SCITAS intake and Stage H eligibility."""

import pytest

from scripts import zenodo_factory_rights
from scripts.hpc import scitas_advisory_queue, scitas_stage_h


def test_file_spdx_declaration_must_name_one_license_and_holder():
    raw = b"SPDX-FileCopyrightText: 2026 SYNTHETIC Author\nSPDX-License-Identifier: CC-BY-4.0\n"
    assert zenodo_factory_rights.explicit_file_license(raw) == (
        "CC-BY-4.0",
        "2026 SYNTHETIC Author",
    )
    for ambiguous in (
        raw.replace(b"CC-BY-4.0", b"CC-BY-4.0 OR MIT"),
        raw.replace(b"2026 SYNTHETIC Author", b"NOASSERTION"),
        b"REUSE-IgnoreStart\n" + raw,
    ):
        with pytest.raises(ValueError):
            zenodo_factory_rights.explicit_file_license(ambiguous)


def test_kuma_synthesis_reply_accepts_json_fences_and_enforces_candidate_limit():
    assert scitas_advisory_queue.synthesis_reply('```json\n{"recipes": []}\n```', "synthetic") == {
        "context_sha256": "synthetic",
        "recipes": [],
    }
    with pytest.raises(ValueError, match="recipe bound"):
        scitas_advisory_queue.synthesis_reply('{"recipes": [{}, {}, {}, {}]}', "synthetic")


def test_stage_h_queue_excludes_synthetic_duplicates_and_previously_accepted_tasks():
    task = {
        "task_id": "task_zenodo_123_fixture",
        "reference": "REFERENCE_VALIDATED",
        "evaluator": "PASS",
    }
    assert scitas_stage_h.queueable(task, set())
    assert not scitas_stage_h.queueable(task, {task["task_id"]})
    assert not scitas_stage_h.queueable({**task, "source_evidence_type": "SYNTHETIC"}, set())
    assert not scitas_stage_h.queueable({**task, "duplicate_of": "task_zenodo_321"}, set())
    assert not scitas_stage_h.queueable({**task, "category": "Correction"}, set())
