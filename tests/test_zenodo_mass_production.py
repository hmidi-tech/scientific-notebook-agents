"""Offline regressions for mass candidate discovery and validation.

These exercise the pure, offline behavior: one computation per subtask becomes a
flagged candidate record, nothing is discarded, and the validation driver
reconciles each candidate against existing factory/ledger evidence. No network,
Docker or model inference.
"""

import json

import pytest

from scripts import zenodo_mass_discovery as discovery
from scripts import zenodo_mass_validate as validate


def _notebook_bytes():
    document = {
        "nbformat": 4,
        "nbformat_minor": 5,
        "metadata": {},
        "cells": [
            {"cell_type": "markdown", "metadata": {}, "source": "# Study heading"},
            {
                "cell_type": "code",
                "metadata": {},
                "source": "import pandas as pd\ndf = pd.read_csv('data/x.csv')",
            },
            {"cell_type": "code", "metadata": {}, "source": "m = df['v'].mean()"},
            {"cell_type": "code", "metadata": {}, "source": "p = df.plot()"},
        ],
    }
    return json.dumps(document).encode()


def _source(nid, sha):
    return {
        "id": nid,
        "state": "SOURCE_ACQUIRED",
        "sha256": sha,
        "repo": "owner/repo",
        "repository_key": "owner/repo",
        "commit": "a" * 40,
        "path": "nb.ipynb",
        "article_doi": "10.0/x",
        "code_license": {"archived_spdx": "mit", "status": "NOTICE_ACQUIRED"},
        "analysis": {
            "cell_count": 4,
            "headings": ["# Study heading"],
            "imports": ["pandas"],
            "data_paths": ["data/x.csv"],
            "relevant_cells": [],
            "subtasks": [
                {"cell": 2, "slice": [1, 2], "operations": ["mean"]},
                {"cell": 3, "slice": [1, 3], "operations": ["plot"]},
            ],
            "automatic_proposals": [],
        },
    }


def _build_state(tmp_path):
    sha = "b" * 64
    (tmp_path / "sources").mkdir()
    (tmp_path / "sources" / "700.json").write_text(json.dumps(_source(700, sha)))
    (tmp_path / "notebooks").mkdir()
    (tmp_path / "notebooks" / f"{sha}.ipynb").write_bytes(_notebook_bytes())
    (tmp_path / "inputs").mkdir()
    (tmp_path / "tasks").mkdir()
    (tmp_path / "phase2-assets.json").write_text("{}")
    (tmp_path / "production-rights.json").write_text("[]")
    return tmp_path, sha


def test_discovery_emits_one_flagged_candidate_per_subtask(tmp_path, monkeypatch):
    state, _ = _build_state(tmp_path)
    monkeypatch.setattr(discovery, "ROOT", tmp_path)  # no ledger in fake ROOT
    run_dir = tmp_path / "run"
    summary = discovery.generate(state, run_dir, limit=None)
    assert summary["candidates_generated"] == 2
    records = [json.loads(line) for line in (run_dir / "candidates.jsonl").open()]
    by_type = {r["task_type"]: r for r in records}
    # The mean subtask is a supported descriptive statistic; the plot subtask is
    # a figure reproduction flagged UNSUPPORTED_COMPUTATION. Neither is dropped.
    assert by_type["descriptive_statistic"]["status"] == "GENERATED"
    assert "UNSUPPORTED_COMPUTATION" not in by_type["descriptive_statistic"]["flags"]
    assert "UNSUPPORTED_COMPUTATION" in by_type["figure_reproduction"]["flags"]
    # Data is not cached, so both are DATA_MISSING and the candidate artifacts
    # and instructions are persisted per candidate.
    for record in records:
        assert "DATA_MISSING" in record["flags"]
        cand_dir = run_dir / "tasks" / record["candidate_id"]
        assert (cand_dir / "candidate.json").exists()
        assert (cand_dir / "task_instruction.txt").exists()
        assert record["provenance_source_excerpt"]  # real source slice retained


def test_validation_inherits_accepted_evidence_and_marks_duplicate(tmp_path, monkeypatch):
    state, sha = _build_state(tmp_path)
    monkeypatch.setattr(discovery, "ROOT", tmp_path)
    run_dir = tmp_path / "run"
    discovery.generate(state, run_dir, limit=None)

    # A factory task for the same notebook and the same mean cell, already
    # reference-validated, accepted, evaluator-passed and solved.
    task_dir = state / "tasks" / "task_zenodo_700_mean"
    task_dir.mkdir(parents=True)
    (task_dir / "state.json").write_text(
        json.dumps({"notebook_id": 700, "state": "REFERENCE_VALIDATED"})
    )
    (task_dir / "manifest.json").write_text(
        json.dumps({"notebook_id": 700, "source": {"cells": [1, 2]}})
    )
    ledger = {
        "summary": {},
        "tasks": [
            {
                "task_id": "task_zenodo_700_mean",
                "notebook_id": 700,
                "status": "FINAL_ACCEPTED",
                "gates": {
                    "evaluator": {"state": "PASS"},
                    "solver": {"state": "SOLVED"},
                },
            }
        ],
    }
    (tmp_path / "reports").mkdir()
    (tmp_path / "reports" / "final-acceptance.json").write_text(json.dumps(ledger))
    monkeypatch.setattr(validate, "ROOT", tmp_path)
    monkeypatch.setattr(validate, "LEDGER", tmp_path / "reports" / "final-acceptance.json")

    summary = validate.validate(run_dir, state)
    results = [json.loads(line) for line in (run_dir / "validation-results.jsonl").open()]
    mean_record = next(r for r in results if r["task_type"] == "descriptive_statistic")
    # The mean candidate inherits the accepted task's measured status and is
    # flagged a potential duplicate; it is never silently discarded.
    assert mean_record["status"] == "FINAL_ACCEPTED"
    assert "POTENTIAL_DUPLICATE" in mean_record["flags"]
    # An accepted-match candidate is excluded from every ready tranche.
    ready = json.loads((run_dir / "ready-for-solver.json").read_text())
    assert mean_record["candidate_id"] not in ready["ready_now"]["candidate_ids"]
    assert mean_record["candidate_id"] not in ready["after_data_acquisition"]["candidate_ids"]
    assert summary["validation"]["status_counts"]["FINAL_ACCEPTED"] == 1


def test_classify_prioritizes_specific_task_types():
    assert discovery.classify(["accuracy_score"]) == "classification"
    assert discovery.classify(["linregress", "plot"]) == "regression"
    assert discovery.classify(["corr"]) == "correlation"
    assert discovery.classify(["trapz"]) == "numerical_integration"
    assert discovery.classify(["describe"]) == "distribution_summary"
    assert discovery.classify(["groupby"]) == "grouped_aggregation"
    assert discovery.classify(["plot"]) == "figure_reproduction"
    assert discovery.classify(["unknown_op"]) == "unclassified_computation"


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
