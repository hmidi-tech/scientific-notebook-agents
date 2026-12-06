"""Safety-contract regressions for unattended model-assisted synthesis.

These tests exercise ModelBackend without any real provider: a fake CLI
emits a canned JSON proposal. They verify that the backend caches calls,
honours the budget ceiling, rejects malformed or unlicensed proposals
instead of fabricating a recipe, and labels every accepted recipe
UNATTENDED_MODEL so it is never confused with template or session work.
"""

import json
import sys

import pytest

from scripts import zenodo_factory_synthesis as synthesis


def _notebook_source():
    return {
        "id": 12345,
        "sha256": "a" * 64,
        "path": "notebook.ipynb",
        "repository_key": "owner/repo",
        "commit": "b" * 40,
        "analysis": {"cell_count": 8},
    }


def _analysis():
    return {
        "cell_count": 8,
        "headings": ["# Station temperatures"],
        "imports": ["pandas"],
        "data_paths": ["observations.csv"],
        "relevant_cells": [{"index": 2, "calls": ["read_csv"], "data_paths": ["observations.csv"]}],
        "subtasks": [{"cell": 4, "slice": [2, 4], "operations": ["groupby", "mean"]}],
        "automatic_proposals": [],
    }


def _assets():
    return {
        "observations.csv": {
            "notebook_id": 12345,
            "path": "observations.csv",
            "measure": "temperature",
            "unit": "°C",
            "group": ["station"],
            "domain": "Climatology",
            "population": "the published station sample",
            "asset": {
                "url": (
                    "https://raw.githubusercontent.com/owner/repo/"
                    + "c" * 40
                    + "/data/observations.csv"
                ),
                "bytes": 1024,
                "sha256": "d" * 64,
                "filename": "observations.csv",
                "license": "MIT",
                "license_url": "https://github.com/owner/repo/blob/main/LICENSE",
                "attribution": "Example authors.",
            },
        }
    }


GOOD = {
    "recipes": [
        {
            "template": "describe",
            "filename": "observations.csv",
            "columns": ["temperature"],
            "group": ["station"],
            "cells": [2, 4],
            "scientific_relation": "DERIVED_SUBTASK",
        }
    ]
}

BAD = {
    "recipes": [
        {"template": "describe", "filename": "unlicensed.csv", "columns": ["x"], "cells": [1]},
        {
            "template": "no_such_template",
            "filename": "observations.csv",
            "columns": ["temperature"],
            "cells": [2],
        },
        {"template": "describe", "filename": "observations.csv", "columns": ["t"], "cells": [999]},
    ]
}


def _echo_command(tmp_path, response):
    """A fake authorized CLI: ignore the prompt, print a canned JSON object."""
    payload = tmp_path / "response.json"
    payload.write_text(json.dumps(response))
    script = tmp_path / "fake_cli.py"
    script.write_text("import sys;print(open(sys.argv[1]).read())\n")
    return [sys.executable, str(script), str(payload)]


def test_cache_only_backend_makes_no_proposal_on_miss(tmp_path):
    backend = synthesis.ModelBackend(tmp_path / "cache")
    produced = list(backend.proposals(_notebook_source(), _analysis(), _assets()))
    assert produced == []
    assert backend.stats["cache_misses"] == 1
    assert backend.stats["model_calls"] == 0


def test_live_call_is_cached_and_relabelled(tmp_path):
    command = _echo_command(tmp_path, GOOD)
    backend = synthesis.ModelBackend(
        tmp_path / "cache", command=command, budget_dir=tmp_path / "cache", model="demo-model"
    )
    (tmp_path / "cache").mkdir(parents=True, exist_ok=True)
    (tmp_path / "cache" / "model-budget-ceiling").write_text("4")
    produced = list(backend.proposals(_notebook_source(), _analysis(), _assets()))
    assert len(produced) == 1
    recipe = produced[0]
    assert recipe["synthesis"] == "UNATTENDED_MODEL"
    assert recipe["template"] == "describe"
    assert recipe["inputs"][0]["filename"] == "observations.csv"
    assert recipe["slug"].startswith("model_")
    assert backend.stats["model_calls"] == 1

    # A second backend with no command reuses the cache and bills nothing.
    resume = synthesis.ModelBackend(tmp_path / "cache", model="demo-model")
    again = list(resume.proposals(_notebook_source(), _analysis(), _assets()))
    assert [r["slug"] for r in again] == [recipe["slug"]]
    assert resume.stats["cache_hits"] == 1
    assert resume.stats["model_calls"] == 0


def test_budget_ceiling_blocks_further_calls(tmp_path):
    command = _echo_command(tmp_path, GOOD)
    cache = tmp_path / "cache"
    cache.mkdir(parents=True, exist_ok=True)
    (cache / "model-budget-ceiling").write_text("0")
    backend = synthesis.ModelBackend(cache, command=command, budget_dir=cache, model="demo-model")
    produced = list(backend.proposals(_notebook_source(), _analysis(), _assets()))
    assert produced == []
    assert backend.stats["model_calls"] == 0


def test_malformed_and_unlicensed_proposals_are_rejected(tmp_path):
    command = _echo_command(tmp_path, BAD)
    cache = tmp_path / "cache"
    cache.mkdir(parents=True, exist_ok=True)
    (cache / "model-budget-ceiling").write_text("4")
    backend = synthesis.ModelBackend(cache, command=command, budget_dir=cache, model="demo-model")
    produced = list(backend.proposals(_notebook_source(), _analysis(), _assets()))
    assert produced == []
    assert backend.stats["rejected"] == 3


def test_live_command_requires_budget_directory(tmp_path):
    with pytest.raises(ValueError):
        synthesis.ModelBackend(tmp_path, command=["true"])


def test_synthetic_backend_is_labelled_distinctly(tmp_path):
    """A stand-in CLI must never be counted as a genuine UNATTENDED_MODEL run."""
    command = _echo_command(tmp_path, GOOD)
    cache = tmp_path / "cache"
    cache.mkdir(parents=True, exist_ok=True)
    (cache / "model-budget-ceiling").write_text("4")
    backend = synthesis.ModelBackend(
        cache,
        command=command,
        budget_dir=cache,
        model="demo-model",
        provenance="SYNTHETIC_BACKEND",
    )
    produced = list(backend.proposals(_notebook_source(), _analysis(), _assets()))
    assert produced and all(r["synthesis"] == "SYNTHETIC_BACKEND" for r in produced)


def test_invalid_provenance_is_rejected(tmp_path):
    with pytest.raises(ValueError):
        synthesis.ModelBackend(tmp_path / "c", provenance="GENUINE")


def test_tab_delimited_asset_gets_projection_on_model_columns(tmp_path):
    """A non-comma asset must receive a projection onto the model's columns."""
    cache = tmp_path / "cache"
    cache.mkdir(parents=True, exist_ok=True)
    (cache / "model-budget-ceiling").write_text("4")
    assets = _assets()
    assets["observations.csv"]["asset"]["delimiter"] = "\t"
    command = _echo_command(
        tmp_path,
        {
            "recipes": [
                {
                    "template": "describe",
                    "filename": "observations.csv",
                    "columns": ["temperature"],
                    "group": ["station"],
                    "cells": [2],
                    "metric": None,
                    "scientific_relation": "DERIVED_SUBTASK",
                }
            ]
        },
    )
    backend = synthesis.ModelBackend(
        cache, command=command, budget_dir=cache, model="demo-model"
    )
    produced = list(backend.proposals(_notebook_source(), _analysis(), assets))
    assert len(produced) == 1
    projection = produced[0]["inputs"][0].get("projection")
    assert projection and projection["delimiter"] == "\t"
    assert set(projection["mapping"]) == {"station", "temperature"}
    assert "delimiter" not in produced[0]["inputs"][0]


def test_context_payload_excludes_gold_and_names_datasets(tmp_path):
    payload = synthesis.context_payload(_notebook_source(), _analysis(), _assets())
    assert payload["notebook_sha256"] == "a" * 64
    assert payload["authorized_datasets"][0]["filename"] == "observations.csv"
    assert "oracle" not in json.dumps(payload).lower()
    assert payload["provenance"]["commit"] == "b" * 40


def _schema_backend(tmp_path, response, header):
    """A fake CLI backend whose inputs cache holds a real header row, so the
    schema-aware column validation in _finalize is exercised (mission P4)."""
    cache = tmp_path / "cache"
    cache.mkdir(parents=True, exist_ok=True)
    (cache / "model-budget-ceiling").write_text("4")
    inputs = tmp_path / "inputs"
    inputs.mkdir(parents=True, exist_ok=True)
    (inputs / ("d" * 64)).write_bytes(header)
    return synthesis.ModelBackend(
        cache,
        command=_echo_command(tmp_path, response),
        budget_dir=cache,
        model="demo-model",
        inputs_dir=inputs,
    )


def test_finalize_rejects_columns_absent_from_real_schema(tmp_path):
    """Mission P4: a model recipe naming a column the real file does not have
    is rejected at synthesis (cheap), not later with a Docker KeyError."""
    response = {
        "recipes": [
            {
                "template": "describe",
                "filename": "observations.csv",
                "columns": ["growth_phase"],  # not in the header
                "group": [],
                "cells": [2],
                "scientific_relation": "DERIVED_SUBTASK",
            }
        ]
    }
    backend = _schema_backend(tmp_path, response, b"station,temperature\nA,1.0\n")
    produced = list(backend.proposals(_notebook_source(), _analysis(), _assets()))
    assert produced == []
    assert backend.stats["rejected"] == 1


def test_finalize_accepts_columns_present_in_real_schema(tmp_path):
    """A recipe whose column exists in the real header is still accepted."""
    response = {
        "recipes": [
            {
                "template": "describe",
                "filename": "observations.csv",
                "columns": ["temperature"],  # present in the header
                "group": ["station"],
                "cells": [2],
                "scientific_relation": "DERIVED_SUBTASK",
            }
        ]
    }
    backend = _schema_backend(tmp_path, response, b"station,temperature\nA,1.0\n")
    produced = list(backend.proposals(_notebook_source(), _analysis(), _assets()))
    assert len(produced) == 1
    assert produced[0]["columns"] == ["temperature"]


# A real Swiss AI run emitted recipes with synonym field names
# (dataset/source_cells/group_by) rather than the canonical filename/cells/
# group. The model's science is identical; only the field names differ, and
# the backend must accept it instead of rejecting all proposals.
SYNONYM = {
    "recipes": [
        {
            "template": "describe",
            "dataset": "observations.csv",
            "columns": ["temperature"],
            "group_by": "station",
            "source_cells": [2, 4],
            "scientific_relation": "DERIVED_SUBTASK",
        }
    ]
}


def test_model_record_synonyms_are_accepted(tmp_path):
    command = _echo_command(tmp_path, SYNONYM)
    cache = tmp_path / "cache"
    cache.mkdir(parents=True, exist_ok=True)
    (cache / "model-budget-ceiling").write_text("4")
    backend = synthesis.ModelBackend(
        cache, command=command, budget_dir=cache, model="demo-model"
    )
    produced = list(backend.proposals(_notebook_source(), _analysis(), _assets()))
    assert backend.stats["rejected"] == 0
    assert len(produced) == 1
    recipe = produced[0]
    assert recipe["template"] == "describe"
    assert recipe["columns"] == ["temperature"]
    assert recipe["group"] == ["station"]
    assert recipe["cells"] == [2, 4]
    assert recipe["inputs"][0]["filename"] == "observations.csv"


def test_normalize_model_record_coerces_scalar_group():
    record = synthesis._normalize_model_record(
        {"dataset": "d.csv", "group_by": "Method", "source_cells": [1], "column": "Resolution"}
    )
    assert record["filename"] == "d.csv"
    assert record["group"] == ["Method"]
    assert record["cells"] == [1]
    assert record["columns"] == ["Resolution"]


def test_normalize_model_record_prefers_canonical_over_alias():
    record = synthesis._normalize_model_record(
        {"filename": "canon.csv", "dataset": "alias.csv"}
    )
    assert record["filename"] == "canon.csv"


def test_packaged_input_projects_tab_delimited_asset():
    asset = {
        "url": "https://raw.githubusercontent.com/o/r/" + "c" * 40 + "/d.tsv",
        "bytes": 10,
        "sha256": "d" * 64,
        "filename": "d.csv",
        "license": "MIT",
        "license_url": "https://example.org/LICENSE",
        "attribution": "x",
        "delimiter": "\t",
    }
    record = synthesis.packaged_input(asset, ["Method"], ["Resolution"])
    assert "delimiter" not in record
    assert record["projection"]["delimiter"] == "\t"
    assert set(record["projection"]["mapping"]) == {"Method", "Resolution"}


def test_packaged_input_leaves_plain_csv_unprojected():
    asset = {"filename": "d.csv"}
    record = synthesis.packaged_input(asset, [], ["x"])
    assert "projection" not in record
