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


def test_model_inference_invocations_reads_ledger(tmp_path):
    assert factory.model_inference_invocations(tmp_path) == 0
    cache = tmp_path / "model-synthesis-cache"
    cache.mkdir()
    (cache / "model-budget.json").write_text(
        json.dumps(
            {
                "reserved": 2,
                "calls": [
                    {"notebook": 5859, "model": "m"},
                    {"notebook": 1, "model": "m"},
                ],
            }
        )
    )
    assert factory.model_inference_invocations(tmp_path) == 2
    # Falls back to the reserved count when no explicit call list is present.
    (cache / "model-budget.json").write_text(json.dumps({"reserved": 3}))
    assert factory.model_inference_invocations(tmp_path) == 3


def _manifest(output_values, mappings, key=None):
    return {
        "output_schema": {"key": key or [], "values": output_values},
        "source": {"data": [{"projection": {"mapping": mapping}} for mapping in mappings]},
    }


def test_export_consistency_rejects_two_column_describe():
    # The stale task_zenodo_22604_model_53ec7a5710 shape: a describe schema whose
    # projection maps two measured columns. The export gate must refuse it.
    manifest = _manifest(
        ["count", "mean", "sample_std", "minimum", "maximum"],
        [{"knee_angle_r": "knee_angle_r", "vas_int_r": "vas_int_r"}],
    )
    reason = factory.export_consistency(manifest)
    assert reason is not None
    assert "single-column arity" in reason


def test_export_consistency_accepts_one_column_describe():
    manifest = _manifest(
        ["count", "mean", "sample_std", "minimum", "maximum"],
        [{"Mass": "Mass"}],
    )
    assert factory.export_consistency(manifest) is None


def test_export_consistency_accepts_grouped_single_column_mean():
    # A grouped summary (key=Segment) over one measured column stays valid: the
    # group label is not a measured column.
    manifest = _manifest(
        ["mean"],
        [{"Segment": "Segment", "Mass": "Mass"}],
        key=["Segment"],
    )
    assert factory.export_consistency(manifest) is None


def _synthetic_conditional_count_manifest():
    manifest = _manifest(
        ["count"],
        [{"raw_cohort": "SYNTHETIC_cohort", "period": "period", "outcome": "outcome"}],
        key=["outcome"],
    )
    manifest.update(
        synthesis="CURATOR_REVIEWED",
        scientific_relation="SOURCE_REPRODUCTION",
        oracle_source="SOURCE_DERIVED",
        workflow={
            "category": "Subflow",
            "operations": {
                "filters": [["SYNTHETIC_cohort", "study"], ["period", "2020"]],
                "outcome": "outcome",
            },
        },
    )
    return manifest


def test_export_consistency_accepts_reviewed_count_with_two_filters():
    manifest = _synthetic_conditional_count_manifest()
    archived = json.dumps(manifest)
    assert factory.export_consistency(manifest) is None
    assert json.dumps(manifest) == archived


@pytest.mark.parametrize("invalid", ["unknown_projection", "unreviewed", "non_count", "wrong_key"])
def test_export_consistency_rejects_unverified_filter_roles(invalid):
    manifest = _synthetic_conditional_count_manifest()
    if invalid == "unknown_projection":
        manifest["source"]["data"][0]["projection"]["mapping"]["measurement"] = "measurement"
    elif invalid == "unreviewed":
        manifest["synthesis"] = "UNATTENDED_MODEL"
    elif invalid == "non_count":
        manifest["output_schema"]["values"] = ["mean"]
    else:
        manifest["workflow"]["operations"]["outcome"] = "SYNTHETIC_cohort"
    assert factory.export_consistency(manifest) is not None


def test_export_consistency_ignores_relational_schemas():
    # A correlation schema (pearson_r) legitimately consumes two columns.
    manifest = _manifest(
        ["pearson_r"],
        [{"r_elbow_flex": "r_elbow_flex", "BIClong": "BIClong"}],
    )
    assert factory.export_consistency(manifest) is None


def test_export_consistency_requires_a_schema():
    assert factory.export_consistency({"output_schema": {"key": [], "values": []}}) is not None
    assert factory.export_consistency({}) is not None


def test_supported_recipe_accepts_and_rejects_structural_shapes():
    recipes = factory.recipes
    # One-column describe, grouped single-column summary and a relational pair
    # are all structurally supported.
    recipes.supported_recipe(
        {"id": 1, "template": "describe", "group": [], "columns": ["x"], "inputs": [{}]}
    )
    recipes.supported_recipe(
        {
            "id": 1,
            "template": "summary",
            "metric": "mean",
            "group": ["g"],
            "columns": ["x"],
            "inputs": [{}],
        }
    )
    recipes.supported_recipe(
        {"id": 1, "template": "correlation", "group": [], "columns": ["x", "y"], "inputs": [{}]}
    )
    # Multi-column summary (the batch-05/06 ambiguity), an unknown template, a
    # bad summary metric and a recipe with no inputs are each rejected.
    with pytest.raises(ValueError, match="exactly 1 column"):
        recipes.supported_recipe(
            {
                "id": 1,
                "template": "summary",
                "metric": "mean",
                "group": [],
                "columns": ["a", "b"],
                "inputs": [{}],
            }
        )
    with pytest.raises(ValueError, match="Unsupported template"):
        recipes.supported_recipe(
            {"id": 1, "template": "histogram", "group": [], "columns": ["x"], "inputs": [{}]}
        )
    with pytest.raises(ValueError, match="Unsupported summary metric"):
        recipes.supported_recipe(
            {
                "id": 1,
                "template": "summary",
                "metric": "variance",
                "group": [],
                "columns": ["x"],
                "inputs": [{}],
            }
        )
    with pytest.raises(ValueError, match="no inputs"):
        recipes.supported_recipe(
            {"id": 1, "template": "describe", "group": [], "columns": ["x"], "inputs": []}
        )


class _BatchArgs:
    def __init__(self, recipes_path):
        self.recipes = recipes_path
        self.id = None
        self.execution_workers = 1
        self.attempts = 1
        self.retry_failed = False
        self.auto_repair = False
        self.execution_seconds = 5
        self.cached_only = True


def test_process_batch_rejects_bad_recipes_per_item_without_aborting(tmp_path, capsys):
    # A batch mixing a duplicate task identity, an unsupported multi-column
    # summary and a well-formed recipe must not abort: each bad recipe is
    # rejected on its own and the batch keeps going. None of these notebook IDs
    # exist in the real source cache, so no Docker reference runs; the point is
    # the pre-execution gate.
    base = {"group": [], "columns": ["x"], "inputs": [{"sha256": "0" * 64, "bytes": 1}]}
    selected = [
        {"id": 90001, "slug": "dup", "template": "describe", **base},
        {"id": 90001, "slug": "dup", "template": "summary", "metric": "mean", **base},
        {
            "id": 90002,
            "slug": "wide",
            "template": "summary",
            "metric": "mean",
            "group": [],
            "columns": ["a", "b", "c"],
            "inputs": [{"sha256": "0" * 64, "bytes": 1}],
        },
        {"id": 90003, "slug": "ok", "template": "describe", **base},
    ]
    recipes_path = tmp_path / "recipes.json"
    recipes_path.write_text(json.dumps(selected))
    factory.process_batch(tmp_path, _BatchArgs(recipes_path))
    lines = [json.loads(line) for line in capsys.readouterr().out.splitlines() if line.strip()]
    by_reason = {line["task_id"]: line for line in lines}
    # The second "dup" recipe is rejected as a duplicate identity.
    assert "Duplicate task identity" in by_reason["task_zenodo_90001_dup"]["reason"]
    # The 3-column summary is rejected for arity before any execution.
    assert "exactly 1 column" in by_reason["task_zenodo_90002_wide"]["reason"]
    # Every emitted bad record is BLOCKED. Both invalid recipes produced a
    # record; the well-formed one (90003) has no source in this tmp cache, so
    # it is silently skipped — the batch did not crash on the first bad recipe.
    assert all(line["state"] == "BLOCKED" for line in lines)
    assert len(lines) == 2
