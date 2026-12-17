"""Offline tests of the standalone reference rehearsal plan and controls."""

import hashlib
import json
from types import SimpleNamespace

import pytest

from scientific_notebook_agents.agents.process import BackendError, ProcessOutput
from scientific_notebook_agents.safety import SafetyError
from scripts import rehearse_zenodo_22652_stage2 as stage2
from scripts.prepare_zenodo_22652_d3 import TASK, prepare_candidate

IMAGE = "python@sha256:" + "a" * 64
IMAGE_ID = "sha256:" + "b" * 64
CONTAINER_ID = "c" * 64


@pytest.fixture
def candidate(tmp_path, monkeypatch):
    # The plan and the Docker calls below are synthetic. Keep the production
    # host check in place and model the supported host explicitly in this suite.
    monkeypatch.setattr(stage2, "sys", SimpleNamespace(platform="linux"))
    monkeypatch.setattr(stage2.os, "uname", lambda: SimpleNamespace(machine="x86_64"))
    prepared = tmp_path / "prepared"
    prepare_candidate(prepared)
    return prepared / "matched_tasks" / TASK


def test_plan_splits_mounts_and_verifies_synthetic_controls(candidate, tmp_path):
    output = tmp_path / "plan"
    receipt = stage2.rehearse(candidate, output)
    assert receipt["rehearsal_status"] == receipt["d3_creation_status"] == "NOT_RUN"
    assert receipt["image"] is None
    assert receipt["controls"] == {
        "evidence_type": "SYNTHETIC",
        "positive": "ACCEPTED",
        "wrong": "REJECTED",
        "malformed": "REJECTED",
        "missing": "REJECTED",
        "positive_compared_values": 15,
    }
    argv = receipt["docker_create_argv"]
    assert {"--network=none", "--pull=never", "--read-only", "--platform=linux/amd64"} <= set(argv)
    assert "--user" in argv and not argv[argv.index("--user") + 1].startswith("0:")
    assert {"--pids-limit=16", "--cpus=1", "--memory=128m", "--memory-swap=128m"} <= set(argv)
    assert argv[argv.index("/usr/bin/timeout") + 1 :][:2] == ["--signal=KILL", "15"]
    mounts = [value for value in argv if value.startswith("type=bind,")]
    assert len(mounts) == 2
    assert mounts[0].endswith("dst=/task,readonly")
    assert mounts[1].endswith("dst=/task/pred_results")
    assert argv[-1] == "gold_program.py"
    assert set(receipt["mounted_input_hashes_sha256"]) == {
        "gold_program.py",
        "datasets/kinematics.json",
    }
    assert not list((output / "pred_results").iterdir())
    assert json.loads((output / "stage2_rehearsal.json").read_bytes()) == receipt


def test_refuses_mutable_or_gold_bearing_images(candidate, tmp_path):
    with pytest.raises(SafetyError, match="official Python"):
        stage2.rehearse(candidate, tmp_path / "invalid", image="python:3.12-slim", execute=True)
    with pytest.raises(SafetyError, match="official Python"):
        stage2.rehearse(
            candidate,
            tmp_path / "gold",
            image="hananemoussa/d3-gym@sha256:" + "a" * 64,
            execute=True,
        )


def test_missing_pinned_image_stops_before_container_start(candidate, tmp_path, monkeypatch):
    # SYNTHETIC Docker diagnostic.
    calls = []

    def inspect_only(argv, **_kwargs):
        calls.append(argv)
        assert argv[5:7] == ["image", "inspect"]
        raise BackendError("NONZERO_EXIT", "SYNTHETIC image unavailable")

    monkeypatch.setattr(stage2.shutil, "which", lambda *_a, **_k: "/docker")
    monkeypatch.setattr(stage2, "run_streamed", inspect_only)
    receipt = stage2.rehearse(candidate, tmp_path / "missing_image", image=IMAGE, execute=True)
    assert len(calls) == 1 and receipt["rehearsal_status"] == "NOT_RUN"
    assert receipt["blocker"] == "APPROVED_IMAGE_INSPECTION_FAILED"


@pytest.mark.parametrize(
    ("outcome", "error_category"),
    [
        ("success", None),
        ("timeout", "TIMEOUT"),
        ("nonzero", "NONZERO_EXIT"),
        ("backend_nonzero", "NONZERO_EXIT"),
        ("interrupted", "INTERRUPTED"),
        ("additional_mount", "ISOLATION_MISMATCH"),
        ("survivor", "CONTAINER_SURVIVED"),
        ("cleanup_unconfirmed", "TIMEOUT"),
    ],
)
def test_synthetic_docker_run_result_and_owned_cleanup(
    candidate, tmp_path, monkeypatch, outcome, error_category
):
    calls = []
    present = False
    run_label = None

    def fake_docker(argv, *, cwd, timeout):
        nonlocal present, run_label
        calls.append(argv[5:7])
        match argv[5:7]:
            case ["image", "inspect"]:
                assert argv[-1] == IMAGE
                records = (IMAGE_ID, "linux", "amd64", None, [IMAGE])
                return ProcessOutput("\n".join(map(json.dumps, records)), "", 0)
            case ["create", "--rm"]:
                assert IMAGE_ID in argv and IMAGE not in argv
                assert "--pull=never" in argv
                run_label = argv[argv.index("--label") + 1]
                present = True
                return ProcessOutput(CONTAINER_ID + "\n", "", 0)
            case ["container", "inspect"]:
                assert argv[-1] == CONTAINER_ID
                mounts = [
                    {
                        "Type": "bind",
                        "Source": str(cwd / "source"),
                        "Destination": "/task",
                        "RW": False,
                    },
                    {
                        "Type": "bind",
                        "Source": str(cwd / "pred_results"),
                        "Destination": "/task/pred_results",
                        "RW": True,
                    },
                ]
                if outcome == "additional_mount":
                    mounts.append(
                        {
                            "Type": "volume",
                            "Source": "SYNTHETIC",
                            "Destination": "/extra",
                            "RW": True,
                        }
                    )
                records = (mounts, "none", True)
                return ProcessOutput("\n".join(map(json.dumps, records)), "", 0)
            case ["container", "start"]:
                assert argv[7:] == ["--attach", CONTAINER_ID] and timeout == 20
                if outcome in {"timeout", "cleanup_unconfirmed"}:
                    raise BackendError("TIMEOUT", "SYNTHETIC timeout")
                if outcome == "interrupted":
                    raise KeyboardInterrupt
                fixture = (cwd / "SYNTHETIC_controls/positive.json").read_bytes()
                (cwd / stage2.PREDICTION).write_bytes(fixture)
                if outcome == "backend_nonzero":
                    present = False
                    raise BackendError("NONZERO_EXIT", "rc=7; SYNTHETIC")
                if outcome == "success":
                    present = False
                return ProcessOutput("", "", 7 if outcome == "nonzero" else 0)
            case ["container", "ls"]:
                assert argv[-1] == f"label={run_label}"
                return ProcessOutput(CONTAINER_ID + "\n" if present else "", "", 0)
            case ["container", "rm"]:
                assert argv[7:] == ["--force", CONTAINER_ID]
                if outcome == "cleanup_unconfirmed":
                    raise BackendError("NONZERO_EXIT", "SYNTHETIC daemon refused removal")
                present = False
                return ProcessOutput("", "", 0)
            case _:
                pytest.fail("Unexpected SYNTHETIC Docker invocation")

    monkeypatch.setattr(stage2.shutil, "which", lambda *_a, **_k: "/docker")
    monkeypatch.setattr(stage2, "run_streamed", fake_docker)
    output = tmp_path / "synthetic"
    if outcome == "interrupted":
        with pytest.raises(KeyboardInterrupt):
            stage2.rehearse(candidate, output, image=IMAGE, execute=True)
        receipt = json.loads((output / "stage2_rehearsal.json").read_bytes())
    else:
        receipt = stage2.rehearse(candidate, output, image=IMAGE, execute=True)
    assert receipt["d3_creation_status"] == "NOT_RUN"
    assert receipt["image"]["id"] == IMAGE_ID
    assert receipt["container_absent"] is (outcome != "cleanup_unconfirmed")
    assert present is (outcome == "cleanup_unconfirmed")
    if outcome != "success":
        assert receipt["rehearsal_status"] == "FAILED"
        expected_cleanup = {
            "backend_nonzero": "ALREADY_ABSENT",
            "cleanup_unconfirmed": "UNCONFIRMED",
        }.get(outcome, "REMOVED")
        assert receipt["forced_cleanup"] == expected_cleanup
        assert receipt["verification"] is None
        assert receipt["error_category"] == error_category
        if outcome in {"nonzero", "backend_nonzero"}:
            assert (output / stage2.PREDICTION).read_bytes() == (
                output / "SYNTHETIC_controls/positive.json"
            ).read_bytes()
            assert receipt["container_exit_code"] == (7 if outcome == "nonzero" else None)
            assert "rc=7" in receipt["error_detail"]
            assert receipt["output_sha256"] is None
        if outcome == "additional_mount":
            assert ["container", "start"] not in calls
        if outcome == "cleanup_unconfirmed":
            assert "daemon refused removal" in receipt["cleanup_error"]
    else:
        assert receipt["rehearsal_status"] == "PASS" and receipt["container_exit_code"] == 0
        assert receipt["container_isolation"]["network_mode"] == "none"
        assert receipt["verification"]["analytical"]["compared_values"] == 15
        assert (
            receipt["output_sha256"]
            == hashlib.sha256((output / stage2.PREDICTION).read_bytes()).hexdigest()
        )
