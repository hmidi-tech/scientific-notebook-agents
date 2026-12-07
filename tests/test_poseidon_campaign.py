import pytest

from scripts import zenodo_scitas as campaign
from scripts.zenodo_task_factory import atomic_json


def test_SYNTHETIC_worker_result_import_is_idempotent(tmp_path):
    result = tmp_path / "result.json"
    key = "a" * 64
    atomic_json(result, {"source_key": key, "candidates": [], "failures": []})
    db = {"imports": {}}
    campaign.import_result(db, key, result)
    original = dict(db["imports"])
    campaign.import_result(db, key, result)
    assert original == db["imports"]
    atomic_json(result, {"source_key": key, "candidates": [], "failures": ["changed"]})
    with pytest.raises(ValueError, match="changed"):
        campaign.import_result(db, key, result)


def test_SYNTHETIC_reconcile_submission_after_client_interruption(monkeypatch):
    def slurm(tool, *args):
        if tool == "squeue":
            return "423\n"
        raise AssertionError("An active job must not be submitted twice")

    monkeypatch.setattr(campaign, "slurm", slurm)
    assert campaign.reconcile("SYNTHETIC-campaign") == "423"


def test_SYNTHETIC_collect_detects_tampered_file(tmp_path):
    root = tmp_path / "root"
    root.mkdir()
    (root / "receipt.json").write_text("SYNTHETIC receipt")
    manifest = campaign.manifest(root, [root / "receipt.json"])
    campaign.verify_manifest(root, manifest)
    (root / "receipt.json").write_text("changed")
    with pytest.raises(ValueError, match="checksum"):
        campaign.verify_manifest(root, manifest)
    with pytest.raises(ValueError, match="path"):
        campaign.verify_manifest(root, {"../outside": {"sha256": "x", "bytes": 1}})


def test_SYNTHETIC_inference_budget_uses_prior_reservations(tmp_path):
    from scripts.hpc.kuma_inference_worker import request_budget, reserve

    path = tmp_path / "budget.json"
    config = {"max_requests": 1}
    first = request_budget(path, config)
    assert reserve(path, first, "SYNTHETIC-1")
    resumed = request_budget(path, config)
    assert not reserve(path, resumed, "SYNTHETIC-1")
    with pytest.raises(ValueError, match="budget exhausted"):
        reserve(path, resumed, "SYNTHETIC-2")
    with pytest.raises(ValueError, match="configuration changed"):
        request_budget(path, {"max_requests": 2})


def test_SYNTHETIC_submission_adopts_active_job_without_a_duplicate(tmp_path, monkeypatch):
    campaign_dir = tmp_path / "SYNTHETIC-campaign"
    campaign_dir.mkdir()
    monkeypatch.setattr(campaign, "RUNS", tmp_path)
    calls = []

    def slurm(tool, *args):
        calls.append(tool)
        if tool == "squeue":
            return "524"
        raise AssertionError("The active job already owns the campaign")

    monkeypatch.setattr(campaign, "slurm", slurm)
    assert campaign.submit(campaign_dir, {}) == "524"
    assert campaign.submit(campaign_dir, {}) == "524"
    assert calls == ["squeue", "squeue"]
    assert len(campaign.read(campaign_dir / "submission.json")["launches"]) == 1


def test_SYNTHETIC_trusted_host_is_ineligible_for_promotion():
    from scripts.zenodo_promote_verified import verify_reference

    with pytest.raises(ValueError, match="ineligible for promotion"):
        verify_reference({"execution_backend": "trusted_host"}, "SYNTHETIC", "hash", 1)


def test_SYNTHETIC_scitas_targets_use_explicit_gaspar_identity(monkeypatch):
    monkeypatch.setenv("USER", "SYNTHETIC_local_account")
    target = campaign.scitas_targets()
    assert target == {
        "jed": "hmidi@jed.hpc.epfl.ch",
        "kuma": "hmidi@kuma.hpc.epfl.ch",
    }


def test_SYNTHETIC_gpu_advice_accepts_one_object_and_rejects_duplicate_keys():
    from scripts.hpc.verify_kuma_advice import parse_reply

    assert parse_reply('```json\n{"anchor":[3,1],"cells":[0,3],"mask":[]}\n```')["cells"] == [0, 3]
    with pytest.raises(ValueError, match="Duplicate JSON key"):
        parse_reply('{"anchor":[3,1],"anchor":[2,1],"cells":[0,3],"mask":[]}')
