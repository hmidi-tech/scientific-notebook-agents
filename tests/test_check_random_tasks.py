"""Offline tests for examples/check_random_tasks.py (no archive, no Docker).

The archive used here is a SYNTHETIC miniature built in the test.
"""

from __future__ import annotations

import stat
import sys
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "examples"))
sys.path.insert(0, str(ROOT / "scripts"))

import check_random_tasks as crt  # noqa: E402
import paper_sandbox_audit as audit  # noqa: E402


def _zip(path: Path, names: list[str], link: str | None = None) -> zipfile.ZipFile:
    with zipfile.ZipFile(path, "w") as z:
        for name in names:
            z.writestr(name, "x")
        if link:
            info = zipfile.ZipInfo(link)
            info.external_attr = (stat.S_IFLNK | 0o777) << 16
            z.writestr(info, "target")
    return zipfile.ZipFile(path)


@pytest.mark.parametrize("bad", ["../escape.txt", "/abs.txt", "a\\b.txt"])
def test_unsafe_member_paths_are_rejected(tmp_path, bad):
    with pytest.raises(crt.CheckError):
        crt.safe_members(_zip(tmp_path / "a.zip", ["ok.txt", bad]), "a.zip")


def test_symlink_members_are_rejected(tmp_path):
    with pytest.raises(crt.CheckError):
        crt.safe_members(_zip(tmp_path / "a.zip", ["ok.txt"], link="link"), "a.zip")


def test_wrong_archive_hash_is_rejected(tmp_path):
    archive = tmp_path / "not the handoff.zip"
    _zip(archive, ["SYNTHETIC.txt"])
    with pytest.raises(crt.CheckError, match="SHA-256"):
        crt.prepare(archive, tmp_path / "cache")


def test_interrupted_cache_preparation_can_be_retried(tmp_path, monkeypatch):
    archive = tmp_path / "handoff.zip"
    archive.write_bytes(b"SYNTHETIC")
    digest = crt.sha256_file(archive)
    monkeypatch.setattr(crt, "ARCHIVE_SHA256", digest)
    cache = tmp_path / "cache"
    calls = []

    def unpack(_archive, staging):
        calls.append(staging)
        (staging / crt.TOP / "curator").mkdir(parents=True)
        if len(calls) == 1:
            raise crt.CheckError("SYNTHETIC interruption")
        (staging / "VERIFIED.json").write_text('{"verified": true}')
        return {"verified": True}

    monkeypatch.setattr(crt, "unpack_verified_archive", unpack)
    with pytest.raises(crt.CheckError, match="interruption"):
        crt.prepare(archive, cache)
    assert not (cache / digest[:16]).exists()
    handoff, curator, verification = crt.prepare(archive, cache)
    assert curator == handoff / "curator" and curator.is_dir()
    assert verification == {"verified": True}
    assert crt.prepare(archive, cache) == (handoff, curator, verification)
    assert len(calls) == 2


def test_concurrent_cache_preparation_keeps_one_verified_entry(tmp_path, monkeypatch):
    archive = tmp_path / "handoff.zip"
    archive.write_bytes(b"SYNTHETIC")
    monkeypatch.setattr(crt, "ARCHIVE_SHA256", crt.sha256_file(archive))
    cache = tmp_path / "cache"
    ready = Barrier(2)

    def unpack(_archive, staging):
        (staging / crt.TOP / "curator").mkdir(parents=True)
        (staging / "VERIFIED.json").write_text('{"verified": true}')
        ready.wait(timeout=5)
        return {"verified": True}

    monkeypatch.setattr(crt, "unpack_verified_archive", unpack)
    with ThreadPoolExecutor(max_workers=2) as executor:
        first = executor.submit(crt.prepare, archive, cache)
        second = executor.submit(crt.prepare, archive, cache)
        assert first.result() == second.result()
    assert [entry.name for entry in cache.iterdir()] == [crt.ARCHIVE_SHA256[:16]]


def test_sampling_is_deterministic_and_seed_dependent():
    ledger = [{"task_id": f"t{f}{i:03d}", "diversity_family": f} for f in "ABC" for i in range(50)]
    first = [r["task_id"] for r in audit.sample(ledger, 3, 42)]
    shuffled = list(reversed(ledger))
    assert first == [r["task_id"] for r in audit.sample(shuffled, 3, 42)]
    assert first != [r["task_id"] for r in audit.sample(ledger, 3, 7)]
    assert len(first) == 9


def _row(ok: bool) -> dict:
    return {
        "task_id": "task_SYNTHETIC",
        "diversity_family": "NAMED_METHOD",
        "runs": [{"status": "OK"}, {"status": "OK"}],
        "repeatable": True,
        "matches_archived_gold": True,
        "controls": {"positive": True, "wrong_value": not ok},
    }


def test_task_line_flags_unexpected_control():
    assert crt.task_line(_row(True))[1] is True
    text, ok = crt.task_line(_row(False))
    assert ok is False and "wrong_value" in text


def test_task_line_requires_positive_control():
    row = _row(True)
    del row["controls"]["positive"]
    text, ok = crt.task_line(row)
    assert not ok and "missing positive control" in text


def test_failed_task_gives_nonzero_exit(tmp_path, monkeypatch):
    monkeypatch.setattr(crt, "check_docker", lambda image: None)
    monkeypatch.setattr(crt, "prepare", lambda a, c: (tmp_path, tmp_path, {}))

    def fake_audit(*args, progress, **kwargs):
        progress(_row(True))
        progress(_row(False))
        return {
            "controls": {
                "wrong_value": {
                    "applicable": 2,
                    "as_expected": 1,
                    "unexpected_task_ids": ["task_SYNTHETIC"],
                }
            }
        }

    monkeypatch.setattr(crt, "run_audit", fake_audit)
    code = crt.main(["--archive", str(tmp_path / "x.zip"), "--output", str(tmp_path / "out")])
    assert code == 1
    receipt = next((tmp_path / "out").glob("*/receipt.json")).read_text()
    assert '"verdict": "FAIL"' in receipt
