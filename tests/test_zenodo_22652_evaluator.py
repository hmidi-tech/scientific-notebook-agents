"""SYNTHETIC evaluator validation controls. Docker execution is mocked."""

import hashlib
import json
from pathlib import Path

import pytest

from experiments.track_b_notebook_22652.verify import reference_frame
from scientific_notebook_agents.agents.process import BackendError, ProcessOutput
from scripts import validate_zenodo_22652_evaluator as validation

SYNTHETIC_SOURCE = """from pathlib import Path
import json
import math

def eval():
    predicted = Path("pred_results/kinematics.json")
    reference = Path("benchmark/eval_programs/gold_results/kinematics.json")
    if not predicted.exists() or not reference.exists():
        return False, "SYNTHETIC missing file"
    return True, "SYNTHETIC"
"""


@pytest.fixture
def reference(monkeypatch):
    payload = json.dumps([reference_frame(frame) for frame in (0, 13, 39)]).encode()
    monkeypatch.setattr(validation, "REFERENCE_SHA256", hashlib.sha256(payload).hexdigest())
    monkeypatch.setattr(validation, "REFERENCE_BYTES", len(payload))
    return payload


def test_control_expectations_and_byte_reuse(tmp_path, reference):
    root = tmp_path / "controls"
    receipt = validation.prepare_controls(reference, root)
    assert receipt["evidence_type"] == "SYNTHETIC"
    assert receipt["reference_sha256"] == hashlib.sha256(reference).hexdigest()
    assert receipt["atol"] == receipt["rtol"] == 1e-12
    rows = {row["control"]: row for row in receipt["controls"]}
    assert len(rows) == 12
    assert {key for key, row in rows.items() if row["expected"]} == {"correct", "near"}
    assert {key for key, row in rows.items() if row["mandatory"]} == {
        "correct",
        "near",
        "out_of_tolerance",
        "malformed",
        "missing",
    }
    assert (root / "correct/pred_results/kinematics.json").read_bytes() == reference
    assert list((root / "missing/pred_results").iterdir()) == []
    assert (
        json.loads((root / "near/pred_results/kinematics.json").read_bytes())[0]["time_s"] == 5e-13
    )
    assert rows["correct"]["oracle"]["analytical"]["compared_values"] == 15


def test_static_gate_allows_read_only_stdlib():
    validation.check_static_evaluator(SYNTHETIC_SOURCE)


@pytest.mark.parametrize(
    "suffix",
    [
        "import subprocess\n",
        "import os\nos.system('SYNTHETIC')\n",
        "open('pred_results/kinematics.json', 'w')\n",
        "Path('/etc/passwd').read_text()\n",
        "Path('pred_results/../hidden').read_text()\n",
        "Path('pred_results/kinematics.json').write_text('SYNTHETIC')\n",
        "__import__('socket')\n",
    ],
)
def test_static_gate_rejects_out_of_scope_operations(suffix):
    with pytest.raises(ValueError):
        validation.check_static_evaluator(SYNTHETIC_SOURCE + suffix)


def test_output_parser_requires_strict_boolean_and_one_record():
    for payload in (
        '{"valid":"false","reason":"SYNTHETIC"}',
        '{"valid":true,"valid":false,"reason":"SYNTHETIC"}',
        '{"valid":false,"reason":""}',
        'noisy\n{"valid":false,"reason":"SYNTHETIC"}',
    ):
        with pytest.raises(ValueError):
            validation.parse_verdict(payload)
    assert validation.parse_verdict('{"valid":false,"reason":"SYNTHETIC"}')["valid"] is False


@pytest.mark.parametrize("fault", [None, "isolation", "crash", "wrong_verdict"])
def test_mocked_docker_control_execution_and_failure(tmp_path, reference, monkeypatch, fault):
    source = tmp_path / "generation" / "eval_script.py"
    source.parent.mkdir()
    source.write_text(SYNTHETIC_SOURCE)
    controls = tmp_path / "controls"
    plan = validation.prepare_controls(reference, controls)
    starts = []
    created = {}
    container_id = "b" * 64
    monkeypatch.setattr(
        validation,
        "inspect_evaluator_environment",
        lambda output: {
            "docker": ["/SYNTHETIC/docker"],
            "image": {"id": f"sha256:{'a' * 64}"},
            "seccomp": "name=seccomp,profile=builtin",
        },
    )

    def command(argv, *, cwd, timeout, max_bytes):
        assert argv[0] == "/SYNTHETIC/docker"
        assert 0 < timeout <= 20
        args = argv[1:]
        if args[0] == "create":
            assert "--pull=never" in args
            assert "--network=none" in args and "--cap-drop=ALL" in args
            assert "--read-only" in args and "--memory=128m" in args
            assert "--pids-limit=16" in args and "--cpus=1" in args
            assert "--security-opt=no-new-privileges=true" in args
            mount = next(arg for arg in args if arg.startswith("type=bind,"))
            mounted_path = Path(mount.split(",")[1].removeprefix("src="))
            assert mounted_path.name not in {row["control"] for row in plan["controls"]}
            assert {
                path.relative_to(mounted_path).as_posix()
                for path in mounted_path.rglob("*")
                if path.is_file()
            } <= {
                "eval_script.py",
                "runner.py",
                "pred_results/kinematics.json",
                "benchmark/eval_programs/gold_results/kinematics.json",
            }
            created.update(
                cwd=cwd,
                name=args[args.index("--name") + 1],
                mount=mounted_path,
                user=args[args.index("--user") + 1],
                command=args[args.index("--entrypoint") + 3 :],
            )
            return ProcessOutput(container_id + "\n", "", 0)
        if args[:2] == ["container", "inspect"]:
            assert args[-1] == container_id
            settings = {
                "Image": f"sha256:{'a' * 64}",
                "Config": {
                    "User": created["user"],
                    "WorkingDir": "/task",
                    "Env": [],
                    "Labels": {"sna.zenodo22652.evaluator": created["name"]},
                    "Entrypoint": ["/usr/bin/env"],
                    "Cmd": created["command"],
                },
                "HostConfig": {
                    "NetworkMode": "none",
                    "ReadonlyRootfs": fault != "isolation",
                    "Privileged": False,
                    "CapAdd": None,
                    "CapDrop": ["ALL"],
                    "SecurityOpt": ["no-new-privileges=true"],
                    "PidsLimit": 16,
                    "Memory": 134217728,
                    "MemorySwap": 134217728,
                    "NanoCpus": 1000000000,
                    "IpcMode": "none",
                    "PidMode": "",
                    "UTSMode": "",
                    "Devices": [],
                    "DeviceRequests": [],
                    "LogConfig": {"Type": "none"},
                    "AutoRemove": True,
                    "Binds": None,
                    "Tmpfs": None,
                    "GroupAdd": None,
                    "Ulimits": [{"Name": "fsize", "Hard": 65536, "Soft": 65536}],
                },
                "Mounts": [
                    {
                        "Type": "bind",
                        "Source": str(created["mount"]),
                        "Destination": "/task",
                        "RW": False,
                        "Propagation": "rprivate",
                    }
                ],
            }
            return ProcessOutput(json.dumps([settings]), "", 0)
        if args[:2] == ["container", "start"]:
            assert max_bytes == 65536
            index = len(starts)
            starts.append(argv)
            if fault == "crash" and index == 2:
                raise BackendError("NONZERO_EXIT", "rc=1; SYNTHETIC crash")
            valid = plan["controls"][index]["expected"]
            if fault == "wrong_verdict" and index == 2:
                valid = not valid
            return ProcessOutput(json.dumps({"valid": valid, "reason": "SYNTHETIC"}), "", 0)
        if args[:2] == ["container", "ls"]:
            assert f"label=sna.zenodo22652.evaluator={created['name']}" in args
            return ProcessOutput("", "", 0)
        raise AssertionError(f"Unexpected SYNTHETIC Docker call {args}")

    monkeypatch.setattr(validation, "run_streamed", command)
    result = validation.validate_evaluator(
        source,
        evaluator_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
        reference=reference,
        controls=controls,
        output=tmp_path / "validation",
    )
    assert (tmp_path / "validation/evaluator_validation.json").is_file()
    if fault is None:
        assert result["validation_status"] == "PASS" and len(starts) == 12
        assert result["mandatory_positive_passed"] == 2
        assert result["mandatory_negative_passed"] == 3
    elif fault == "isolation":
        assert len(starts) == 0
        assert result["validation_status"] == "BLOCKED"
        assert result["controls"][0]["execution_status"] == "NOT_RUN"
    else:
        assert len(starts) == 12
        assert result["validation_status"] == "REAL_FAILURE"
        assert result["controls"][2]["execution_status"] == (
            "FAILED" if fault == "crash" else "PASS"
        )
        assert result["controls"][2]["verdict_correct"] is False
