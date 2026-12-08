"""SYNTHETIC checks of the persistent Kuma queue without Slurm or a model."""

from pathlib import Path
from types import SimpleNamespace

from scripts.hpc import scitas_advisory_queue as advisor


def test_exhausted_queue_exits_without_waiting_or_regenerating(tmp_path, monkeypatch):
    run = tmp_path / "synthetic-campaign"
    folder = run / "advice"
    digest = "a" * 64
    request_id = f"{digest}.synthesis"
    request = {
        "id": request_id,
        "context_sha256": "b" * 64,
        "messages": [{"role": "user", "content": "SYNTHETIC workload"}],
    }
    advisor.atomic_json(
        run / "config.json",
        {
            "paired_advisor": {
                "notebook_sha256": [digest],
                "max_requests": 1,
                "local_synthesis": True,
            }
        },
    )
    model = tmp_path / "model"
    advisor.atomic_json(model / advisor.REVISION / "sha256.json", {})
    monkeypatch.setattr(advisor, "MODEL_HOME", model)
    monkeypatch.setenv("SLURM_JOB_ID", "123")
    monkeypatch.setenv("SLURM_CLUSTER_NAME", "kuma")
    monkeypatch.setattr(advisor.kuma, "_refuse_external_credentials", lambda: None)
    now = 0.0
    calls = []

    def advance(seconds):
        nonlocal now
        now += seconds

    def wait(seconds):
        advance(seconds)
        advisor.publish(folder, request)

    def load(path):
        assert Path(path) == model / advisor.REVISION
        calls.append("load")
        advance(12)
        return "tokenizer", "weights"

    def generate(*args, **kwargs):
        calls.append("generate")
        advance(3)
        return '{"recipes": []}', 10, 4

    monkeypatch.setattr(
        advisor, "time", SimpleNamespace(time=lambda: now, monotonic=lambda: now, sleep=wait)
    )
    monkeypatch.setattr(advisor.kuma, "load_local_model", load)
    monkeypatch.setattr(advisor.kuma, "generate_once", generate)

    advisor.run_worker(run, minutes=35)

    status = advisor.read(folder / "gpu-status.json")
    assert status["status"] == "BUDGET_EXHAUSTED"
    assert status["elapsed_seconds"] == 17
    assert status["model_load_seconds"] == 12
    assert status["queue_wait_seconds"] == 2
    assert status["generation_seconds"] == 3
    budget = advisor.read(folder / "inference-budget.json")
    assert set(budget["reservations"]) == {request_id}
    assert budget["reservations"][request_id]["status"] == "COMPLETED"
    assert budget["reservations"][request_id]["generation_seconds"] == 3
    assert advisor.read(folder / f"{request_id}.json")["recipes"] == []

    advisor.run_worker(run, minutes=35)

    assert calls == ["load", "generate"]
    assert advisor.read(folder / "inference-budget.json") == budget
    resumed = advisor.read(folder / "gpu-status.json")
    assert resumed["elapsed_seconds"] == 0
    assert resumed["model_load_seconds"] is None
    assert resumed["generation_seconds"] == resumed["queue_wait_seconds"] == 0
