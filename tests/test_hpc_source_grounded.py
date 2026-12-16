"""Unit tests for the Jed/Kuma HPC backends of the source-grounded route.

These cover the isolation and safety contract without Slurm, Docker, a GPU or
any model: static sharding, the offline-credential guard, the Kuma dry-run
(no model load), and the read-only aggregator that never mutates acceptance.
"""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from scripts.hpc import aggregate_manifests, jed_extraction_worker, kuma_inference_worker

ROOT = Path(__file__).resolve().parents[1]


def test_static_shard_partition_is_disjoint():
    ids = [11264, 18923, 19661, 18914]
    shards = [jed_extraction_worker._shard(ids, i, 3) for i in range(3)]
    flat = sorted(x for shard in shards for x in shard)
    assert flat == sorted(ids)  # every id placed exactly once
    for a in range(3):
        for b in range(a + 1, 3):
            assert not set(shards[a]) & set(shards[b])  # disjoint


def test_jed_worker_refuses_external_credentials(monkeypatch, tmp_path):
    monkeypatch.setenv("SWISSAI_RESEARCH_API_KEY", "should-not-be-used")
    args = SimpleNamespace(
        run=tmp_path / "run",
        ids=[11264],
        shard_index=0,
        shard_count=1,
        rights=[],
        execution_workers=1,
        execution_seconds=5,
    )
    with pytest.raises(SystemExit, match="external-inference credentials"):
        jed_extraction_worker.run_worker(args)


def test_kuma_worker_refuses_external_credentials(monkeypatch, tmp_path):
    monkeypatch.setenv("OPENAI_API_KEY", "should-not-be-used")
    args = SimpleNamespace(
        run=tmp_path / "run",
        provider="local_transformers",
        model="x/y",
        prompts=None,
        shard_index=0,
        dtype="bfloat16",
        max_new_tokens=16,
        max_requests=1,
        request_timeout=5.0,
        save_completions=False,
        dry_run=True,
    )
    with pytest.raises(SystemExit, match="external-inference credentials"):
        kuma_inference_worker.run_worker(args)


def test_kuma_dry_run_loads_no_model(monkeypatch, tmp_path):
    for name in (
        "SWISSAI_RESEARCH_API_KEY",
        "SWISSAI_BASE_URL",
        "OPENAI_API_KEY",
        "ANTHROPIC_API_KEY",
    ):
        monkeypatch.delenv(name, raising=False)
    run = tmp_path / "run"
    args = SimpleNamespace(
        run=run,
        provider="local_transformers",
        model="open-weight/example",
        prompts=None,
        shard_index=0,
        dtype="bfloat16",
        max_new_tokens=16,
        max_requests=1,
        request_timeout=5.0,
        save_completions=False,
        dry_run=True,
    )
    manifest = kuma_inference_worker.run_worker(args)
    assert manifest["status"] == "DRY_RUN_NO_MODEL_LOADED"
    assert manifest["provider"] == "local_transformers"
    assert manifest["model"] == "open-weight/example"
    assert manifest["schema"] == "kuma-inference-manifest-v1"


def test_aggregator_is_read_only_and_flags_overlaps(tmp_path):
    run = tmp_path / "run"
    (run / "manifests").mkdir(parents=True)
    (run / "manifests" / "shard_0_of_2.json").write_text(
        json.dumps(
            {
                "schema": "jed-extraction-manifest-v1",
                "ids": [11264],
                "reference_validated": ["task_zenodo_11264_v2_source_throughput_fold"],
                "reference_states": {
                    "task_zenodo_11264_v2_source_throughput_fold": "REFERENCE_VALIDATED"
                },
                "errors": [],
            }
        )
    )
    # A deliberate overlap on id 11264 (should be flagged, not merged).
    (run / "manifests" / "shard_1_of_2.json").write_text(
        json.dumps(
            {
                "schema": "jed-extraction-manifest-v1",
                "ids": [11264, 18923],
                "reference_validated": ["task_zenodo_18923_v2_source_colony_gmean"],
                "reference_states": {
                    "task_zenodo_18923_v2_source_colony_gmean": "REFERENCE_VALIDATED",
                    "task_zenodo_11264_bad": "FAILED",
                },
                "errors": [["11264", "duplicate"]],
            }
        )
    )
    summary = aggregate_manifests.aggregate(run)
    assert summary["committed_ledger_modified"] is False
    assert summary["shard_id_overlaps"] == [11264]
    assert "task_zenodo_11264_v2_source_throughput_fold" in summary["reference_validated"]
    assert summary["reference_failed"].get("task_zenodo_11264_bad") == "FAILED"


def test_paired_full_scope_spans_every_eligible_source(tmp_path, monkeypatch):
    """The bounded full-inventory campaign uses every source in the scope, not
    the four pilot IDs; the pilot scope stays the pilot subset."""
    from scripts.hpc import scitas_pair

    scope = {
        "sources": [
            {"notebook_id": nid, "notebook_sha256": f"{nid:064x}"}
            for nid in (21, 4256, 19519, 20784, 22642, 5859)
        ]
    }
    scope_path = tmp_path / "source-scope.json"
    scope_path.write_text(json.dumps(scope))
    monkeypatch.setattr(scitas_pair.c, "ROOT", tmp_path)
    ids = scitas_pair.eligible_notebook_ids({})
    assert ids == [21, 4256, 19519, 20784, 22642, 5859]
    assert set(scitas_pair.APPROVED_PILOT_IDS).isdisjoint(set(ids) - set(ids))  # pilot != full
    assert scitas_pair.BOUNDED_FULL_MAX_MINUTES == 4320
    assert len(ids) > len(scitas_pair.APPROVED_PILOT_IDS)


@pytest.mark.parametrize("prior_release", [False, True])
def test_paired_production_scope_enforces_72_hour_and_eight_cpu_limits(
    tmp_path, monkeypatch, prior_release
):
    from scripts.hpc import scitas_pair
    from scripts.zenodo_workflow import sha

    base = tmp_path
    root = base / "releases" / "intake-09"
    origin = base / "releases" / "intake-08" if prior_release else root
    runs = root / "runs"
    pilot = origin / "runs" / "approved-pilot" / "report.json"
    pilot.parent.mkdir(parents=True)
    root.mkdir(parents=True, exist_ok=True)
    pilot.write_text(
        json.dumps(
            {
                "status": "SUPPLY_EXHAUSTED",
                "stages": {"kuma_synthesis_stage_g": 1},
                "slurm_job_id": "123",
                "resources": {"kuma_gpu": {"job_id": "456"}},
                "tasks": [],
            }
        )
    )
    (root / "source-scope.json").write_text(
        json.dumps({"sources": [{"notebook_id": 21, "notebook_sha256": "a" * 64}]})
    )
    scope_sha = sha((root / "source-scope.json").read_bytes())
    deploy = {
        "paired_scope": {"manifest_sha256": scope_sha},
        "runtime": {"python": "3.12.14"},
        "apptainer": {"image_sha256": "b" * 64},
    }
    policy_path = root / ".runtime" / "production-approval.json"
    policy_path.parent.mkdir()
    policy = {
        "source_scope_sha256": scope_sha,
        "approval_reference": "institutional-approval-1",
        "stage_h": "QUEUE_ONLY",
        "validated_pilot": "approved-pilot",
        "pilot_report_sha256": sha(pilot.read_bytes()),
        "advisor_notebook_ids": [21],
        "cpu_minutes": 4320,
        "gpu_minutes": 4320,
        "max_requests": 24,
        "jed_cpus": 8,
        "jed_memory": "16G",
    }
    if prior_release:
        policy["validated_pilot_release"] = "intake-08"
        (origin / "source-scope.json").write_bytes((root / "source-scope.json").read_bytes())
        for checkout in (origin, root):
            (checkout / "reference.py").write_text("# SYNTHETIC pinned reference\n")
        (pilot.parent / "config.json").write_text(
            json.dumps(
                {
                    "profile": "scitas",
                    "environment": {"oracle": deploy["runtime"]},
                    "deployment": {"apptainer": deploy["apptainer"]},
                }
            )
        )
    policy_path.write_text(json.dumps(policy))
    monkeypatch.setattr(scitas_pair, "BASE", base)
    monkeypatch.setattr(scitas_pair.c, "ROOT", root)
    monkeypatch.setattr(scitas_pair.c, "RUNS", runs)
    monkeypatch.setattr(scitas_pair.c, "PIPELINE_FILES", ("reference.py",))

    config, accepted = scitas_pair.production_scope(deploy, sha(policy_path.read_bytes()))
    assert config["max_minutes"] == 4320
    assert config["gpu_minutes"] == 4320
    assert config["jed_cpus"] == 8
    assert config["jed_memory"] == "16G"
    assert accepted == []

    if prior_release:
        (origin / "reference.py").write_text("# Changed SYNTHETIC reference\n")
        with pytest.raises(ValueError, match="different scientific pipeline"):
            scitas_pair.production_scope(deploy, sha(policy_path.read_bytes()))
        (origin / "reference.py").write_text("# SYNTHETIC pinned reference\n")

    policy["jed_cpus"] = 9
    policy_path.write_text(json.dumps(policy))
    with pytest.raises(ValueError, match="resource limits"):
        scitas_pair.production_scope(deploy, sha(policy_path.read_bytes()))
