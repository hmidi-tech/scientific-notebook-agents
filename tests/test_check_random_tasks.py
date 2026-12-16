"""Offline tests for examples/check_random_tasks.py (no archive, no Docker).

The archive used here is a SYNTHETIC miniature built in the test.
"""

from __future__ import annotations

import stat
import sys
import zipfile
from pathlib import Path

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
