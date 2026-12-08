"""SYNTHETIC candidate retention, repair and historical receipt checks."""

from copy import deepcopy

import pytest

from scripts import zenodo_candidate_pool as pool
from scripts import zenodo_factory_analysis as analysis_module
from scripts import zenodo_factory_synthesis as synthesis
from scripts import zenodo_scitas as scitas
from scripts.zenodo_task_factory import atomic_json, recipe_key
from scripts.zenodo_workflow import sha
from tests.test_zenodo_model_synthesis import GOOD, _analysis, _assets, _notebook_source


def test_arities_keep_original_and_never_split_unspecified_multicolumn_results(tmp_path):
    retention = pool.Retention(tmp_path / "attempt", _notebook_source(), list(_assets().values()))
    backend = synthesis.ModelBackend(
        tmp_path / "cache",
        provenance="SYNTHETIC_BACKEND",
        observe=retention.model_observer("SYNTHETIC"),
    )
    record = {**GOOD["recipes"][0], "columns": ["temperature", "rain"]}
    recipes = list(
        backend.validate_response(
            _notebook_source(),
            _analysis(),
            _assets(),
            {"observations.csv": ["station", "temperature", "rain"]},
            {"recipes": [record]},
        )
    )
    assert recipes == []
    index = tmp_path / "pool"
    assert pool.ingest_worker(index, tmp_path / "attempt") == 1
    assert pool.ingest_worker(index, tmp_path / "attempt") == 0
    (entry,) = pool.entries(index)
    assert entry["original"] == record
    assert entry["flags"] == ["COMPILER_REJECTED", "NEEDS_REPAIR", "WRONG_COLUMN_ARITY"]
    assert entry["lifecycle"] == "CANDIDATE_GENERATED"
    assert pool.summary(index)["unique_candidates"] == 0
    assert pool.summary(index)["pending_repairs"] == 0


def test_explicit_role_cleanup_preserves_repair_and_candidate_identity(tmp_path):
    source = _notebook_source()
    backend = synthesis.ModelBackend(
        tmp_path / "cache",
        provenance="SYNTHETIC_BACKEND",
        observe=pool.Retention(
            tmp_path / "attempt", source, list(_assets().values())
        ).model_observer("SYNTHETIC"),
    )
    record = {
        **GOOD["recipes"][0],
        "columns": ["station", "temperature"],
        "value_columns": ["temperature"],
    }
    proposed = list(
        backend.validate_response(
            source,
            _analysis(),
            _assets(),
            {"observations.csv": ["station", "temperature"]},
            {"recipes": [record]},
        )
    )
    (recipe,) = proposed
    assert recipe["columns"] == ["temperature"]
    assert recipe["group"] == ["station"]
    index = tmp_path / "pool"
    pool.ingest_worker(index, tmp_path / "attempt")
    (retained,) = pool.entries(index)
    assert retained["original"] == record
    assert retained["repair"]["category"] == "EXPLICIT_COLUMN_ROLES"
    assert retained["candidate_id"] == recipe["candidate_pool_id"]
    atomic_json(tmp_path / "attempt/result.json", {"files": {}})
    with pytest.raises(ValueError, match="candidate event manifest"):
        pool.ingest_worker(index, tmp_path / "attempt")


def test_exact_duplicates_and_repair_outcomes_keep_one_scientific_candidate(tmp_path):
    source = _notebook_source()
    retention = pool.Retention(tmp_path / "attempt", source, list(_assets().values()))
    recipe = {
        **deepcopy(GOOD["recipes"][0]),
        "metric": "describe",
        "inputs": [_assets()["observations.csv"]["asset"]],
    }
    candidate_id = retention.record_recipe("SYNTHETIC_TEMPLATE", recipe)
    retention.record_outcome(
        candidate_id,
        "SYNTHETIC_TEMPLATE",
        "REFERENCE_VALIDATED",
        [
            "EVALUATOR_FAILED",
            "NEEDS_REPAIR",
        ],
        task_id="task_zenodo_12345_describe",
        phase="EVALUATOR",
    )
    retention.record_outcome(
        candidate_id,
        "SYNTHETIC_TEMPLATE",
        "STAGE_G_VALIDATED",
        [],
        task_id="task_zenodo_12345_describe",
        phase="EVALUATOR",
    )
    index = tmp_path / "pool"
    assert pool.ingest_worker(index, tmp_path / "attempt") == 3
    counts = pool.summary(index)
    assert counts["unique_candidates"] == 0
    assert counts["synthetic_candidates"] == 1
    assert counts["lifecycle_counts"]["STAGE_G_VALIDATED"] == 1
    assert counts["pending_repairs"] == 0


def test_kuma_history_replay_checks_budget_receipts_without_inference(tmp_path, monkeypatch):
    source = _notebook_source()
    raw = b"SYNTHETIC notebook"
    source["sha256"] = sha(raw)
    assets = _assets()
    state = tmp_path / "state"
    (state / "notebooks").mkdir(parents=True)
    (state / "notebooks" / f"{source['sha256']}.ipynb").write_bytes(raw)
    rights = list(assets.values())
    monkeypatch.setattr(scitas, "load_rights", lambda *args: rights)
    monkeypatch.setattr(scitas, "inventory", lambda *args: ({}, {source["id"]: (source, rights)}))
    monkeypatch.setattr(analysis_module, "inspect_notebook", lambda *args: _analysis())
    monkeypatch.setattr(synthesis.ModelBackend, "_invoke", lambda *args: pytest.fail("inference"))
    campaign = tmp_path / "SYNTHETIC-campaign"
    directory = campaign / "advice"
    policy = {
        "local_synthesis": True,
        "stage_h": "QUEUE_ONLY",
        "max_requests": 1,
        "notebook_sha256": [source["sha256"]],
    }
    atomic_json(
        campaign / "config.json",
        {
            "deployment": {"state": str(state)},
            "paired_advisor": policy,
            "ids": [source["id"]],
        },
    )
    rid = source["sha256"] + ".synthesis"
    context = synthesis.context_digest(synthesis.context_payload(source, _analysis(), assets))
    request = {"id": rid, "context_sha256": context, "messages": []}
    request_path = directory / "requests" / f"{rid}.json"
    atomic_json(request_path, request)
    rejected = {**GOOD["recipes"][0], "columns": ["temperature", "humidity"]}
    receipt = {
        "request_sha256": recipe_key(request),
        "job_id": "123",
        "status": "COMPLETED",
        "reply": {"context_sha256": context, "recipes": GOOD["recipes"] + [rejected]},
    }
    atomic_json(directory / "receipts" / f"{rid}.json", receipt)
    atomic_json(
        directory / "inference-budget.json",
        {
            "config": {
                "policy_sha256": recipe_key(policy),
                "max_requests": 1,
                "model": "a" * 40,
            },
            "reservations": {rid: receipt},
        },
    )
    index = tmp_path / "pool"
    assert pool.import_kuma_queue(index, campaign) == {
        "synthesis_reservations": 1,
        "completed_requests": 1,
        "proposals_reviewed": 2,
        "compiled_proposals": 1,
        "rejected_proposals": 1,
    }
    pool.import_kuma_queue(index, campaign)
    assert len(list(pool.entries(index))) == 2
    counts = pool.summary(index)
    assert counts["unique_candidates"] == 1
    assert counts["pending_repairs"] == 1
    monkeypatch.setattr(
        synthesis.ModelBackend, "prepare_context", lambda *args: ({"changed": True}, {})
    )
    drift_index = tmp_path / "drift-pool"
    result = pool.import_kuma_queue(drift_index, campaign)
    assert result["retained_uncompiled_proposals"] == 2
    assert pool.summary(drift_index)["unique_candidates"] == 0
    for retained in pool.entries(drift_index):
        assert retained["flags"] == ["CONTEXT_CHANGED", "NEEDS_REPAIR"]
        assert retained["context"]["request_sha256"] == recipe_key(request)
    atomic_json(request_path, {**request, "messages": [{"content": "changed"}]})
    with pytest.raises(ValueError, match="request and receipt hashes"):
        pool.import_kuma_queue(index, campaign)
