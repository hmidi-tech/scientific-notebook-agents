"""SYNTHETIC coverage for bounded intake and duplicate-safe Slurm submission."""

import subprocess
import sys
import zipfile
from io import BytesIO
from types import SimpleNamespace

import pytest

from scripts.hpc import scitas_factory as factory
from scripts.hpc import scitas_intake_windows as windows
from scripts.hpc import scitas_kuma_repair as repair
from scripts.hpc import scitas_supply as supply
from scripts.hpc import scitas_zenodo_recovery as zenodo


def test_factory_and_recovery_import_without_cycle_in_clean_process():
    result = subprocess.run(
        [
            sys.executable,
            "-c",
            (
                "from scripts.hpc import scitas_factory, scitas_zenodo_recovery; "
                "assert scitas_factory.run_path is scitas_zenodo_recovery.run_path"
            ),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr


def test_download_ceiling_is_durable_and_cache_hit_spends_no_request(tmp_path, monkeypatch):
    class Response(BytesIO):
        headers = {"Content-Length": "3"}

    calls = []

    def open_response(request, timeout):
        calls.append(request.full_url)
        return Response(b"abc")

    monkeypatch.setattr(supply, "build_opener", lambda *args: SimpleNamespace(open=open_response))
    monkeypatch.setattr(supply.time, "time", lambda: 1)
    url = "https://raw.githubusercontent.com/synthetic/example/" + "0" * 40 + "/x.csv"
    ledger = supply.DownloadBudget(tmp_path, 50, byte_limit=4, request_limit=1)
    assert ledger.fetch(url, 3) == b"abc"
    resumed = supply.DownloadBudget(tmp_path, 50, byte_limit=4, request_limit=1)
    assert resumed.fetch(url, 3) == b"abc"
    with pytest.raises(ValueError, match="budget exhausted"):
        resumed.fetch(url + ".other", 3)
    assert calls == [url]
    assert resumed.summary()["response_bytes_reserved"] == 4


def test_exact_reuse_requires_file_scope_and_separate_declaration():
    raw = b"""
version = 1
[[annotations]]
path = ["data/observations.csv"]
SPDX-FileCopyrightText = "2026 SYNTHETIC Team"
SPDX-License-Identifier = "CC-BY-4.0"
"""
    assert supply.exact_reuse_annotation(raw, "data/observations.csv") == (
        "CC-BY-4.0",
        "2026 SYNTHETIC Team",
    )
    with pytest.raises(ValueError, match="exact-path"):
        supply.exact_reuse_annotation(
            raw.replace(b"observations.csv", b"observations.csv*"), "data/observations.csv"
        )
    with pytest.raises(ValueError, match="exact-path"):
        supply.exact_reuse_annotation(
            raw + raw.split(b"[[annotations]]")[1].join([b"[[annotations]]", b""]),
            "data/observations.csv",
        )


def test_array_submission_adopts_prior_job_id(tmp_path, monkeypatch):
    replies = iter(["", "123456", "123456\n123456"])
    called = []

    def slurm(command, *args):
        called.append(command)
        if command == "sbatch":
            assert "--array=0-5%1" in args
            assert "--export=NIL" in args
        return next(replies)

    monkeypatch.setattr(factory.stage_g, "slurm", slurm)
    plan = {"wave_count": 6, "wall_minutes": 9, "workers": 2}
    assert factory.submit(tmp_path, plan) == "123456"
    assert factory.submit(tmp_path, plan) == "123456"
    assert called == ["squeue", "sbatch", "squeue"]


def test_scheduled_windows_reuse_slurm_job_ids(tmp_path, monkeypatch):
    script = tmp_path / "controller.py"
    script.write_text("# SYNTHETIC controller\n")
    factory.factory.atomic_json(tmp_path / "plan.json", {"code_sha256": "synthetic", "workers": 2})
    monkeypatch.setattr(windows.c, "on_jed", lambda: True)
    monkeypatch.setattr(windows.c, "code_signature", lambda: "synthetic")
    monkeypatch.setattr(windows.c, "reconcile", lambda _: None)
    calls = []

    def submit(command, *args):
        assert command == "sbatch"
        assert any(arg.startswith("--begin=") for arg in args)
        assert any(arg.startswith("--deadline=") for arg in args)
        calls.append(args)
        return str(100000 + len(calls))

    monkeypatch.setattr(windows.c, "slurm", submit)
    first = windows.schedule(tmp_path, script)
    assert windows.schedule(tmp_path, script) == first
    assert len(calls) == len(windows.HOURS)


def test_zenodo_archive_recovery_uses_only_bounded_csv_bytes(tmp_path):
    def make_archive(name):
        target = BytesIO()
        with zipfile.ZipFile(target, "w") as archive:
            archive.writestr(name, "station,value\nSYNTHETIC,3\n")
            archive.writestr("document.txt", "SYNTHETIC metadata")
        return target.getvalue()

    result = zenodo.recover_csv_members(make_archive("inputs/observations.csv"), tmp_path)
    assert [row["member"] for row in result] == ["inputs/observations.csv"]
    assert (tmp_path / result[0]["sha256"]).read_text() == "station,value\nSYNTHETIC,3\n"
    with pytest.raises(ValueError, match="Unsafe"):
        zenodo.recover_csv_members(make_archive("../outside.csv"), tmp_path)


def test_repair_numeric_types_do_not_include_labels_or_unapproved_fields():
    csv = b"station,signal,auxiliary,mixed\nSYNTHETIC,2,4,2\nSYNTHETIC,3,5,missing\n"
    assert repair.numeric_columns(csv, ["station", "signal", "mixed"]) == ["signal"]
