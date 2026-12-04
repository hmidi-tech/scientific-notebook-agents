"""Offline regressions for the Zenodo task factory."""

import json
from pathlib import Path

import pytest

from scripts import zenodo_task_factory as factory


def test_catalog_counts_and_existing_ids():
    queue = factory.ranked_queue()
    assert len(queue) == 879
    assert sum(row["license_preselected"] for row in queue) == 400
    assert len({row["repository_key"] for row in queue if row["repository_key"]}) == 272
    assert {row["id"] for row in queue if row.get("exclusion") == "EXISTING_CANDIDATE"} >= {
        74,
        4083,
    }


def test_analysis_slices_data_and_leaves_broken_cells_out():
    raw = json.dumps(
        {
            "nbformat": 4,
            "nbformat_minor": 5,
            "metadata": {},
            "cells": [
                {"cell_type": "markdown", "source": "SYNTHETIC measurements"},
                {"cell_type": "code", "source": "import pandas as pd"},
                {"cell_type": "code", "source": "x = pd.read_csv('inputs.csv')"},
                {"cell_type": "code", "source": "%matplotlib inline\nmean = x.groupby('t').mean()"},
                {"cell_type": "code", "source": "broken = ["},
                {"cell_type": "code", "source": "mean.to_csv('result.csv')"},
            ],
        }
    ).encode()
    document = json.loads(raw)
    for cell in document["cells"]:
        cell["metadata"] = {}
        if cell["cell_type"] == "code":
            cell.update(outputs=[], execution_count=None)
    raw = json.dumps(document).encode()
    result = factory.inspect_notebook(raw)
    assert result["data_paths"] == ["inputs.csv"]
    assert result["unparsed_cells"] == [3, 4]
    assert result["subtasks"][-1]["slice"] == [1, 2, 3, 5]


def test_factory_path_rejects_paths_outside_root():
    with pytest.raises(ValueError):
        factory.private_root(Path("/etc"))


def test_exported_candidates_recheck_hashes_and_scaled_oracle_values():
    exported = factory.RECIPES.parent / "batch-01"
    readiness = factory.read(exported / "readiness.json")
    assert len(readiness) == 10
    assert len({item["notebook_id"] for item in readiness.values()}) == 8
    for identifier, state in readiness.items():
        manifest, oracle, _ = factory.verified_export(exported, identifier)
        assert factory.batch.verify_rows(identifier, oracle, oracle, config=manifest)["passed"]
        receipt = factory.read(exported / state["receipt"])
        assert len(receipt["runs"]) == 2
        assert receipt["negative_control"]["passed"] is False
        assert len({run["output_sha256"] for run in receipt["runs"]}) == 1
        assert state["d3_creation"] == "NOT_RUN"


def test_source_acquisition_is_idempotent_and_checks_cached_hashes(tmp_path, monkeypatch):
    row = next(item for item in factory.ranked_queue(reprocess=True) if item["id"] == 22663)
    raw = b'{"nbformat":4,"nbformat_minor":5,"metadata":{},"cells":[]}'
    requests = []

    def fetched(url, _maximum):
        requests.append(url)
        return raw if url.endswith(".ipynb") else b"SYNTHETIC notice"

    monkeypatch.setattr(factory, "fetch_retry", fetched)
    result, fresh = factory.acquire_one(row, tmp_path)
    assert fresh
    assert result["state"] == "SOURCE_ACQUIRED"
    assert result["data_license"] == "UNREVIEWED"
    assert not factory.acquire_one(row, tmp_path)[1]
    assert len(requests) == 2
    (tmp_path / "notebooks" / f"{result['sha256']}.ipynb").write_bytes(b"SYNTHETIC tampered")
    with pytest.raises(ValueError, match="Cached notebook hash mismatch"):
        factory.acquire_one(row, tmp_path)


def test_one_row_export_supplies_a_key_negative_control():
    from scripts.validate_zenodo_d3_batch_evaluator import controls

    package = factory.RECIPES.parent / "batch-01"
    manifest, oracle, _ = factory.verified_export(package, "task_zenodo_22663_flight")
    cases = {name: expected for name, _, expected in controls(manifest, oracle, oracle)}
    assert len(cases) == 8
    assert cases["SYNTHETIC_wrong_key"] is False
