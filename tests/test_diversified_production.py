"""SYNTHETIC offline tests of queue resume, failure recording and the overlap gate."""

import fcntl
import json
import subprocess

import pytest

from scripts import audit_diversified_continuation as pipeline
from scripts import run_diversified_production as production
from scripts.method_overlap import EQUIVALENT, assess


def write_checkpoint(directory, total):
    directory.mkdir(parents=True)
    blob = f"SYNTHETIC union {total}".encode()
    (directory / "union.zip").write_bytes(blob)
    report = {
        "total_after_union": total,
        "new_validated_tasks": 1,
        "archive": {"union_zip": "union.zip", "union_sha256": production.sha(blob)},
    }
    (directory / "verification-report.json").write_text(json.dumps(report))
    return report


@pytest.fixture
def project(tmp_path, monkeypatch):
    root = tmp_path.resolve()
    official = root / "official"
    report = write_checkpoint(official, 3)
    monkeypatch.setattr(production, "ROOT", root)
    monkeypatch.setattr(production, "OFFICIAL", official)
    monkeypatch.setattr(production, "OFFICIAL_SHA", report["archive"]["union_sha256"])
    monkeypatch.setattr(production, "OFFICIAL_COUNT", 3)
    queue = root / "queue.json"
    queue.write_text(json.dumps({"waves": [{"id": "a"}, {"id": "b"}]}))
    return root, queue


def fake_wave(parent_path, wave, workers, destination):
    parent = json.loads(parent_path.read_text())
    return write_checkpoint(destination, parent["total_after_union"] + 1)


def test_failure_is_recorded_and_resume_continues(project, monkeypatch):
    root, queue = project
    output = root / "out"

    def failing(parent_path, wave, workers, destination):
        if wave["id"] == "b":
            raise RuntimeError("SYNTHETIC interruption")
        return fake_wave(parent_path, wave, workers, destination)

    monkeypatch.setattr(production, "run_wave", failing)
    with pytest.raises(RuntimeError):
        production.run(queue, output, 1)
    state = json.loads((output / "state.json").read_text())
    assert state["status"] == "FAILED"
    assert state["total_after_union"] == 4
    monkeypatch.setattr(production, "run_wave", fake_wave)
    state = production.run(queue, output, 1)
    assert state["status"] == "WAITING_FOR_REVIEWED_CANDIDATES"
    assert "failure" not in state
    assert [w["id"] for w in state["completed_waves"]] == ["a", "b"]
    assert state["total_after_union"] == 5
    assert production.run(queue, output, 1)["total_after_union"] == 5


def test_existing_checkpoint_is_verified_instead_of_rerun(project, monkeypatch):
    root, queue = project
    queue.write_text(json.dumps({"waves": [{"id": "a"}]}))
    write_checkpoint(root / "out/001-a", 4)
    verified = []

    def verify(report_path, parent_path, wave):
        verified.append(wave["id"])
        return json.loads(report_path.read_text())

    monkeypatch.setattr(production, "verify_checkpoint", verify)
    monkeypatch.setattr(production, "run_wave", lambda *args: pytest.fail("rerun"))
    assert production.run(queue, root / "out", 1)["total_after_union"] == 4
    assert verified == ["a"]


def test_second_producer_is_refused(project):
    root, queue = project
    (root / "out").mkdir()
    with (root / "out/.lock").open("ab") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        with pytest.raises(BlockingIOError):
            production.run(queue, root / "out", 1)


def test_tampered_union_stops_production(project):
    root, queue = project
    (root / "official/union.zip").write_bytes(b"changed")
    with pytest.raises(ValueError, match="hash differs"):
        production.run(queue, root / "out", 1)


@pytest.mark.parametrize("method", sorted(EQUIVALENT))
def test_recorded_equivalents_are_rejected(method):
    assert assess(method, set())[0] == "SEMANTIC_DUPLICATE"


def test_covered_family_needs_review():
    status, _ = assess("another_changepoint_scan", {"pettitt_rank_changepoint"})
    assert status == "NEEDS_SEMANTIC_REVIEW"
    assert assess("an_unrelated_estimator", {"pettitt_rank_changepoint"})[0] is None


def test_mocked_container_failure_is_not_accepted(monkeypatch):
    monkeypatch.setattr(
        subprocess,
        "run",
        lambda *args, **kwargs: subprocess.CompletedProcess(args, 1, b"", b"SYNTHETIC failure"),
    )
    candidate = ({"task_id": "task_synthetic"}, {"d.csv": b"x"}, "d.csv", "m", "", "SYNTHETIC")
    accepted, rejected = pipeline.validate(candidate)
    assert accepted is None
    assert rejected["status"] == "VALIDATION_FAILED"
