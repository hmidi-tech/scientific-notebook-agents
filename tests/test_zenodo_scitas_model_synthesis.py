"""Offline tests for the opt-in SCITAS ModelBackend integration."""

import json
from types import SimpleNamespace

import pytest

from scripts import zenodo_scitas as scitas
from scripts.zenodo_task_factory import recipe_key

NOTEBOOK_ID = 12345
NOTEBOOK_SHA = "a" * 64
DATA_SHA = "d" * 64


def _source():
    return {
        "id": NOTEBOOK_ID,
        "sha256": NOTEBOOK_SHA,
        "path": "notebook.ipynb",
        "repository_key": "owner/repo",
        "commit": "b" * 40,
    }


def _rights():
    return [
        {
            "notebook_id": NOTEBOOK_ID,
            "path": "observations.csv",
            "measure": "temperature",
            "unit": "C",
            "group": ["station"],
            "domain": "Climatology",
            "population": "the reviewed sample",
            "asset": {
                "url": "https://raw.githubusercontent.com/owner/repo/" + "c" * 40 + "/d.csv",
                "bytes": 25,
                "sha256": DATA_SHA,
                "filename": "observations.csv",
                "license": "MIT",
                "license_url": "https://github.com/owner/repo/blob/main/LICENSE",
                "attribution": "Example authors.",
            },
        }
    ]


def _eligible():
    return {NOTEBOOK_ID: (_source(), _rights())}


def _policy():
    scope = [{"notebook_id": NOTEBOOK_ID, "notebook_sha256": NOTEBOOK_SHA}]
    return {
        "model_synthesis": {
            "notebook_ids": [NOTEBOOK_ID],
            "source_scope_sha256": recipe_key(scope),
            "max_requests": 1,
            "max_tokens": 2048,
            "timeout_seconds": 120,
            "external_inference_approval_reference": "approval-source-1",
            "api_budget_approval_reference": "approval-budget-1",
        }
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


def test_swissai_policy_is_source_scoped_and_hard_bounded():
    configured = scitas.approved_model_synthesis(_policy(), _eligible())
    assert configured["provider"] == "swissai"
    assert configured["notebook_ids"] == [NOTEBOOK_ID]
    assert configured["max_requests"] == 1
    assert configured["max_total_output_tokens"] == 2048
    assert configured["max_context_bytes"] == scitas.MAX_SWISSAI_CONTEXT_BYTES
    assert configured["stage_h"] == "QUEUE_ONLY"


def test_swissai_policy_rejects_unbound_or_unapproved_scope():
    policy = _policy()
    policy["model_synthesis"]["source_scope_sha256"] = "0" * 64
    with pytest.raises(ValueError, match="exact source"):
        scitas.approved_model_synthesis(policy, _eligible())

    policy = _policy()
    policy["model_synthesis"]["notebook_ids"] = [NOTEBOOK_ID + 1]
    with pytest.raises(ValueError, match="currently eligible"):
        scitas.approved_model_synthesis(policy, _eligible())

    policy = _policy()
    policy["model_synthesis"]["api_key"] = "must-not-be-configured"
    with pytest.raises(ValueError, match="unsupported fields"):
        scitas.approved_model_synthesis(policy, _eligible())

    policy = _policy()
    policy["model_synthesis"]["api_budget_approval_reference"] = "<approval pending>"
    with pytest.raises(ValueError, match="approvals are required"):
        scitas.approved_model_synthesis(policy, _eligible())


def test_slurm_exports_only_the_approved_secret_name(monkeypatch):
    model_config = {"api_key_env": "SWISSAI_RESEARCH_API_KEY"}
    monkeypatch.setenv(model_config["api_key_env"], "not-for-output")
    option = scitas.slurm_export_option(model_config)
    assert option == "--export=PATH=/usr/bin:/bin,SWISSAI_RESEARCH_API_KEY"
    assert "not-for-output" not in option

    monkeypatch.delenv(model_config["api_key_env"])
    with pytest.raises(ValueError, match="environment credential"):
        scitas.slurm_export_option(model_config)
    assert scitas.slurm_export_option(None) == "--export=NIL"


def test_pilot_without_model_scope_does_not_require_or_export_the_api_key():
    model_config = {"notebook_ids": [NOTEBOOK_ID + 1]}
    pilot = {"deployment": {"model_synthesis": model_config}, "ids": [NOTEBOOK_ID]}
    production = {"deployment": {"model_synthesis": model_config}, "ids": []}

    assert scitas.campaign_model_config(pilot) is None
    assert scitas.slurm_export_option(scitas.campaign_model_config(pilot)) == "--export=NIL"
    assert scitas.campaign_model_config(production) is model_config


def test_campaign_parser_accepts_the_authorized_72_hour_eight_cpu_ceiling():
    args = scitas.parser().parse_args(["run", "--hours", "72", "--workers", "8"])
    assert args.hours == 72
    assert args.workers == 8
    with pytest.raises(SystemExit):
        scitas.parser().parse_args(["run", "--workers", "9"])


def test_modelbackend_proposals_share_budget_cache_and_stageg_path(tmp_path, monkeypatch):
    from scripts import zenodo_factory_analysis as analysis_module
    from scripts import zenodo_swissai_backend as swissai

    source = _source()
    state = tmp_path / "state"
    (state / "inputs").mkdir(parents=True)
    (state / "inputs" / DATA_SHA).write_text("station,temperature\nA,1.0\n")
    config = {
        "deployment": {"model_synthesis": scitas.approved_model_synthesis(_policy(), _eligible())}
    }
    run = tmp_path / "campaign"
    scitas.initialize_model_synthesis(run, config)
    out = run / "workers" / "source-key" / "attempt-1"
    out.mkdir(parents=True)
    monkeypatch.setattr(analysis_module, "inspect_notebook", lambda raw: _analysis())
    monkeypatch.setenv("SWISSAI_RESEARCH_API_KEY", "test-only")

    calls = []

    def make_transport(_client_config):
        def transport(_payload):
            calls.append(1)
            transport.last_outcome = SimpleNamespace(
                kind="OK", usage={"prompt_tokens": 13, "completion_tokens": 29}
            )
            return {
                "recipes": [
                    {
                        "template": "describe",
                        "filename": "observations.csv",
                        "columns": ["temperature"],
                        "group": ["station"],
                        "cells": [2, 4],
                    }
                ]
            }

        transport.last_outcome = None
        return transport

    monkeypatch.setattr(swissai, "make_transport", make_transport)
    proposals, stats = scitas.model_synthesis_proposals(
        state, out, source, _rights(), config, b"notebook"
    )
    assert len(proposals) == 1
    assert proposals[0]["synthesis"] == "UNATTENDED_MODEL"
    assert proposals[0]["workflow"]["category"] == "ModelSynthesis"
    assert stats["prompt_tokens"] == 13
    assert stats["completion_tokens"] == 29
    assert len(calls) == 1

    resumed, resumed_stats = scitas.model_synthesis_proposals(
        state, out, source, _rights(), config, b"notebook"
    )
    assert [row["slug"] for row in resumed] == [row["slug"] for row in proposals]
    assert resumed_stats["cache_hits"] == 1
    assert len(calls) == 1
    budget = json.loads((run / "model-synthesis-cache" / "model-budget.json").read_text())
    assert budget["reserved"] == 1


def test_worker_runs_model_recipe_through_reference_and_stageg(tmp_path, monkeypatch):
    from scripts import zenodo_factory_evaluator as evaluations
    from scripts import zenodo_factory_final as final
    from scripts import zenodo_task_factory as factory

    source = _source()
    state = tmp_path / "state"
    notebook = b"{}"
    source["sha256"] = scitas.sha(notebook)
    notebook_path = state / "notebooks" / f"{source['sha256']}.ipynb"
    notebook_path.parent.mkdir(parents=True)
    notebook_path.write_bytes(notebook)
    recipe = {
        "id": NOTEBOOK_ID,
        "notebook_sha256": source["sha256"],
        "slug": "model_temperature",
        "template": "describe",
        "metric": "mean",
        "group": [],
        "columns": ["temperature"],
        "cells": [2, 4],
        "inputs": [{"filename": "observations.csv", "sha256": DATA_SHA}],
        "workflow": {
            "category": "ModelSynthesis",
            "family": "family",
            "fingerprint": "fingerprint",
            "cells": [2, 4],
            "operations": {"template": "describe"},
        },
    }
    monkeypatch.setattr(scitas.static, "discover", lambda _raw: [])
    monkeypatch.setattr(scitas.workflow, "discover", lambda _raw: [])
    monkeypatch.setattr(
        scitas,
        "model_synthesis_proposals",
        lambda *args: ([recipe], {"status": "OK", "model_calls": 1}),
    )
    monkeypatch.setattr(scitas, "mirror", lambda _state, _out: None)
    monkeypatch.setattr(scitas, "manifest", lambda _root, _files: {})
    monkeypatch.setattr(
        factory,
        "process_task",
        lambda *args: {"state": "REFERENCE_VALIDATED"},
    )

    def export(_state, export_args):
        location = export_args.output / "matched_tasks" / export_args.task
        location.mkdir(parents=True)
        (location / "task_instruction.txt").write_text("Summarize temperature.")

    monkeypatch.setattr(factory, "export", export)
    monkeypatch.setattr(
        factory,
        "verified_export",
        lambda package, task_id: ({}, {}, package / "matched_tasks" / task_id),
    )
    monkeypatch.setattr(
        evaluations,
        "validate_task",
        lambda *args, **kwargs: {"passed": True, "controls": 8},
    )
    monkeypatch.setattr(
        final,
        "candidate_signature",
        lambda *args: {
            "dataset_hashes": ["dataset"],
            "oracle_fingerprint": "oracle",
            "semantic_fingerprint": "semantic",
        },
    )
    out = tmp_path / "campaign" / "workers" / "source-key" / "attempt-1"
    config = {
        "deployment": {"model_synthesis": {"notebook_ids": [NOTEBOOK_ID]}},
        "environment": {"oracle": "test"},
        "max_candidates_per_source": 4,
    }
    scitas.worker(
        state,
        out,
        "source-key",
        source,
        _rights(),
        SimpleNamespace(),
        config,
        set(),
        ([], False),
    )
    result = json.loads((out / "result.json").read_text())
    assert len(result["candidates"]) == 1
    assert result["candidates"][0]["reference"] == "REFERENCE_VALIDATED"
    assert result["candidates"][0]["evaluator"] == "PASS"
    assert result["candidates"][0]["acceptance"] == "PENDING"
    assert result["candidates"][0]["solver"] == "NOT_RUN"
    assert result["model_synthesis"]["status"] == "OK"


def test_kuma_synthesis_requires_a_matching_context_and_spends_no_jed_calls(tmp_path, monkeypatch):
    from scripts import zenodo_factory_analysis as analysis_module

    state = tmp_path / "state"
    (state / "inputs").mkdir(parents=True)
    (state / "inputs" / DATA_SHA).write_text("station,temperature\nA,1.0\n")
    advice = tmp_path / "advice"
    config = {
        "deployment": {},
        "paired_advisor": {
            "directory": str(advice),
            "notebook_sha256": [NOTEBOOK_SHA],
            "local_synthesis": True,
        },
    }
    monkeypatch.setattr(analysis_module, "inspect_notebook", lambda raw: _analysis())
    recipes, stats = scitas.kuma_synthesis_proposals(
        state, _source(), _rights(), config, b"notebook", None
    )
    assert not recipes and stats["status"] == "KUMA_SYNTHESIS_QUEUED"
    request = json.loads((advice / "requests" / f"{NOTEBOOK_SHA}.synthesis.json").read_text())
    response = {
        "context_sha256": request["context_sha256"],
        "recipes": [
            {
                "template": "summary",
                "metric": metric,
                "filename": "observations.csv",
                "columns": ["temperature"],
                "group": ["station"],
                "cells": [2, 4],
            }
            for metric in ("mean", "max")
        ],
    }
    recipes, stats = scitas.kuma_synthesis_proposals(
        state, _source(), _rights(), config, b"notebook", response
    )
    assert {recipe["metric"] for recipe in recipes} == {"mean", "max"}
    assert all(recipe["workflow"]["model_provider"] == "kuma_local" for recipe in recipes)
    assert stats["model_calls"] == 0

    with pytest.raises(ValueError, match="context"):
        scitas.kuma_synthesis_proposals(
            state,
            _source(),
            _rights(),
            config,
            b"notebook",
            {**response, "context_sha256": "wrong"},
        )


def test_model_projection_keeps_reviewed_row_filter_before_selecting_output_columns():
    from scripts import zenodo_factory_recipes as recipes
    from scripts import zenodo_factory_synthesis as synthesis
    from scripts import zenodo_task_factory as factory

    prior = {
        "mapping": {"station": "site", "temperature": "temp", "reviewed": "quality"},
        "select": ["reviewed", ["ok"]],
    }
    payload = b"site,temp,quality\nA,2,ok\nA,50,exclude\nB,9,\n"
    item = synthesis.packaged_input(
        {"projection": prior}, ["station"], ["temperature"], restrict_projection=True
    )
    assert recipes.apply_projection(payload, item["projection"]) == b"station,temperature\nA,2\n"
    assert item["projection"]["select"] == prior["select"]
    assert "result_columns" not in prior
    assert (
        factory.export_consistency(
            {
                "source": {"data": [item]},
                "output_schema": {"key": ["station"], "values": ["mean"]},
            }
        )
        is None
    )
