#!/usr/bin/env python3
"""Prepare a standalone Stage 2 reference rehearsal, with opt-in Docker execution."""

import argparse
import json
import os
import re
import shutil
import sys
import time
import uuid
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "src")]

from scientific_notebook_agents.agents.process import BackendError, run_streamed  # noqa: E402
from scientific_notebook_agents.safety import SafetyError, contained, project_output  # noqa: E402
from scripts.prepare_zenodo_22652_d3 import (  # noqa: E402
    DATASET,
    PILOT,
    PREDICTION,
    sha256,
    verify_prediction,
    write_json,
)
from scripts.prepare_zenodo_22652_stage1 import (  # noqa: E402
    APPROVED_SHA256,
    DEFAULT_CANDIDATE,
    read_reviewed_candidate,
)

MOUNTED_INPUTS = ("gold_program.py", DATASET)
CONTAINER_TIMEOUT = 15
TIMEOUT = 20
PYTHON_IMAGE = re.compile(r"(?:docker\.io/library/)?python@sha256:[0-9a-f]{64}")


def verifier_controls(output: Path, protocol: dict) -> dict:
    controls = output / "SYNTHETIC_controls"
    controls.mkdir()
    positive, wrong, malformed, missing = (
        controls / f"{name}.json" for name in ("positive", "wrong", "malformed", "missing")
    )
    frozen = json.dumps(protocol["reference"])
    positive.write_text(frozen, encoding="utf-8")
    rows = json.loads(frozen)
    rows[0]["velocity"][0] *= -1
    wrong.write_text(json.dumps(rows), encoding="utf-8")
    malformed.write_text("SYNTHETIC invalid JSON", encoding="utf-8")

    accepted = verify_prediction(positive, protocol)
    if not accepted["passed"] or verify_prediction(wrong, protocol)["passed"]:
        raise ValueError("Positive or wrong-value verifier control failed")
    for path, expected_error in ((malformed, ValueError), (missing, FileNotFoundError)):
        try:
            verify_prediction(path, protocol)
        except expected_error:
            continue
        raise ValueError(f"Verifier accepted the {path.stem} control")
    return {
        "evidence_type": "SYNTHETIC",
        "positive": "ACCEPTED",
        "wrong": "REJECTED",
        "malformed": "REJECTED",
        "missing": "REJECTED",
        "positive_compared_values": accepted["analytical"]["compared_values"],
    }


def docker_create_argv(
    docker: list[str], root: Path, name: str, image: str, uid: int, gid: int
) -> list[str]:
    source = root / "source"
    pred_dir = root / PREDICTION.parent
    return [
        *docker,
        "create",
        "--rm",
        "--pull=never",
        "--platform=linux/amd64",
        "--name",
        name,
        "--label",
        f"sna.stage2.run={name}",
        "--network=none",
        "--ipc=none",
        "--read-only",
        "--cap-drop=ALL",
        "--log-driver=none",
        "--no-healthcheck",
        "--security-opt=no-new-privileges",
        "--pids-limit=16",
        "--cpus=1",
        "--memory=128m",
        "--memory-swap=128m",
        "--ulimit",
        "fsize=65536:65536",
        "--user",
        f"{uid}:{gid}",
        "--mount",
        f"type=bind,src={source},dst=/task,readonly",
        "--mount",
        f"type=bind,src={pred_dir},dst=/task/pred_results",
        "--workdir",
        "/task",
        "--entrypoint",
        "/usr/bin/env",
        image,
        "-i",
        "HOME=/nonexistent",
        "LANG=C.UTF-8",
        "/usr/bin/timeout",
        "--signal=KILL",
        str(CONTAINER_TIMEOUT),
        "/usr/local/bin/python3",
        "-I",
        "-B",
        "gold_program.py",
    ]


def inspect_image(docker: list[str], image: str, output: Path) -> dict:
    fields = (".Id", ".Os", ".Architecture", '(index .Config "Volumes")', ".RepoDigests")
    template = "\n".join("{{json " + field + "}}" for field in fields)
    inspect = run_streamed(
        [*docker, "image", "inspect", "--format", template, image], cwd=output, timeout=10
    )
    identity, operating_system, architecture, volumes, digests = map(
        json.loads, inspect.stdout.splitlines()
    )
    wanted = image.removeprefix("docker.io/library/")
    if (
        (operating_system, architecture) != ("linux", "amd64")
        or volumes
        or not isinstance(identity, str)
        or not re.fullmatch(r"sha256:[a-f0-9]{64}", identity)
        or not isinstance(digests, list)
        or wanted not in {ref.removeprefix("docker.io/library/") for ref in digests}
    ):
        raise ValueError("Image identity, repository digest, platform or declared volumes differ")
    return {"id": identity, "reference": image, "platform": "linux/amd64", "repo_digests": digests}


def inspect_isolation(docker: list[str], container: str, output: Path) -> dict:
    template = (
        "{{json .Mounts}}\n{{json .HostConfig.NetworkMode}}\n{{json .HostConfig.ReadonlyRootfs}}"
    )
    inspected = run_streamed(
        [*docker, "container", "inspect", "--format", template, container], cwd=output, timeout=10
    )
    mounts, network, readonly = map(json.loads, inspected.stdout.splitlines())
    expected = {
        ("bind", str(output / "source"), "/task", False),
        ("bind", str(output / PREDICTION.parent), "/task/pred_results", True),
    }
    actual = {(m["Type"], m["Source"], m["Destination"], m["RW"]) for m in mounts}
    if len(mounts) != 2 or actual != expected or network != "none" or readonly is not True:
        raise BackendError("ISOLATION_MISMATCH", "Docker mounts, network mode or root differ")
    return {"mounts": mounts, "network_mode": network, "read_only_root": readonly}


def owned_containers(docker: list[str], name: str, output: Path) -> list[str]:
    result = run_streamed(
        [
            *docker,
            "container",
            "ls",
            "--all",
            "--quiet",
            "--no-trunc",
            "--filter",
            f"label=sna.stage2.run={name}",
        ],
        cwd=output,
        timeout=10,
    )
    containers = result.stdout.splitlines()
    if any(not re.fullmatch(r"[0-9a-f]{64}", container) for container in containers):
        raise BackendError("DOCKER_INVENTORY", "Docker returned an invalid container ID")
    return containers


def cleanup_container(docker: list[str], name: str, output: Path, receipt: dict) -> None:
    receipt["forced_cleanup"] = "UNCONFIRMED"
    try:
        containers = owned_containers(docker, name, output)
        if containers:
            try:
                run_streamed(
                    [*docker, "container", "rm", "--force", *containers], cwd=output, timeout=10
                )
            except BackendError as error:
                # Auto-removal may finish between the inventory check and the stop request.
                receipt["cleanup_error"] = str(error)
            receipt["container_absent"] = not owned_containers(docker, name, output)
            if receipt["container_absent"]:
                receipt["forced_cleanup"] = (
                    "ABSENT_CONFIRMED" if "cleanup_error" in receipt else "REMOVED"
                )
        else:
            receipt["container_absent"] = True
            receipt["forced_cleanup"] = "ALREADY_ABSENT"
    except BackendError as error:
        receipt["cleanup_error"] = str(error)


def rehearse(
    candidate: Path, output: Path, *, image: str | None = None, execute: bool = False
) -> dict:
    if (execute and image is None) or (image is not None and not PYTHON_IMAGE.fullmatch(image)):
        raise SafetyError("Supply an approved official Python repository digest")
    if sys.platform != "linux" or os.uname().machine != "x86_64":
        raise SafetyError("The Stage 2 runner requires a Linux x86_64 host")
    output = project_output(output)
    if not any(
        output.is_relative_to(ROOT / prefix) and output != ROOT / prefix
        for prefix in (".local", "experiments/runs")
    ):
        raise SafetyError("Use a fresh output directory under .local/ or experiments/runs/")
    if any(char in str(output) for char in (",", "\n", "\r")):
        raise SafetyError("Docker mount path contains unsupported characters")
    uid, gid = os.getuid(), os.getgid()
    if uid == 0:
        raise SafetyError("Start the rehearsal under an ordinary user for non-root bind access")
    payloads, hashes = read_reviewed_candidate(candidate)
    protocol_path = PILOT / "protocol.json"
    protocol = json.loads(protocol_path.read_bytes())
    output.mkdir(parents=True, mode=0o700, exist_ok=False)
    source = output / "source"
    for name in MOUNTED_INPUTS:
        target = source / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(payloads[name])
    (source / PREDICTION.parent).mkdir()
    (output / PREDICTION.parent).mkdir()
    (output / "docker-config").mkdir()
    docker = [
        shutil.which("docker", path=os.defpath) or "docker",
        "--config",
        str(output / "docker-config"),
        "--host",
        "unix:///var/run/docker.sock",
    ]
    name = f"sna-22652-stage2-{uuid.uuid4().hex}"
    receipt = {
        "task": "task_zenodo_22652",
        "scope": "Standalone trusted reference rehearsal",
        "rehearsal_status": "NOT_RUN",
        "d3_creation_status": "NOT_RUN",
        "notebook_replay_status": "NOT_RUN",
        "external_model_calls": 0,
        "started_utc": datetime.now(UTC).isoformat(),
        "candidate_sha256sum_index": APPROVED_SHA256,
        "candidate_file_hashes_sha256": hashes,
        "mounted_input_hashes_sha256": {name: hashes[name] for name in MOUNTED_INPUTS},
        "protocol_sha256": sha256(protocol_path),
        "oracle_sha256": sha256(PILOT / "verify.py"),
        "atol": protocol["atol"],
        "rtol": protocol["rtol"],
        "image": None,
        "requested_image": image,
        "blocker": "APPROVED_IMAGE_PIN_REQUIRED" if image is None else "EXECUTION_NOT_REQUESTED",
        "controls": None,
        "verification": None,
        "output_sha256": None,
        "container_timeout_seconds": CONTAINER_TIMEOUT,
        "client_timeout_seconds": TIMEOUT,
        "container_exit_code": None,
        "container_absent": None,
        "docker_create_argv": docker_create_argv(
            docker, output, name, image or "python@sha256:<approved-amd64-manifest>", uid, gid
        ),
    }
    try:
        receipt["controls"] = verifier_controls(output, protocol)
        if not execute:
            return receipt
        try:
            receipt["image"] = inspect_image(docker, image, output)
        except (BackendError, ValueError, TypeError, AttributeError) as error:
            receipt["blocker"] = "APPROVED_IMAGE_INSPECTION_FAILED"
            receipt["error_detail"] = str(error)
            return receipt

        receipt["blocker"] = None
        receipt["rehearsal_status"] = "FAILED"
        receipt["docker_create_argv"] = docker_create_argv(
            docker, output, name, receipt["image"]["id"], uid, gid
        )
        try:
            created = run_streamed(receipt["docker_create_argv"], cwd=output, timeout=10)
            container = created.stdout.strip()
            if not re.fullmatch(r"[0-9a-f]{64}", container):
                raise BackendError("DOCKER_CREATE", "Docker returned an invalid container ID")
            receipt["container_id"] = container
            receipt["container_isolation"] = inspect_isolation(docker, container, output)
            receipt["docker_start_argv"] = [*docker, "container", "start", "--attach", container]
            started = time.monotonic()
            try:
                result = run_streamed(receipt["docker_start_argv"], cwd=output, timeout=TIMEOUT)
            finally:
                receipt["execution_seconds"] = round(time.monotonic() - started, 6)
            receipt["container_exit_code"] = result.returncode
            if result.returncode != 0:
                raise BackendError("NONZERO_EXIT", f"rc={result.returncode}")
            receipt["container_absent"] = not owned_containers(docker, name, output)
            if not receipt["container_absent"]:
                raise BackendError("CONTAINER_SURVIVED", "Docker did not auto-remove the container")
        except BackendError as error:
            receipt["error_category"] = error.category
            receipt["error_detail"] = str(error)
            return receipt
        except (KeyError, TypeError, ValueError) as error:
            receipt["error_category"] = "DOCKER_INSPECTION_INVALID"
            receipt["error_detail"] = str(error)
            return receipt
        except KeyboardInterrupt:
            receipt["error_category"] = "INTERRUPTED"
            raise
        finally:
            if receipt["container_absent"] is not True:
                cleanup_container(docker, name, output, receipt)

        expected = output / PREDICTION
        if set(expected.parent.iterdir()) != {expected}:
            raise ValueError("Unexpected reference output inventory")
        prediction = contained(output, PREDICTION.as_posix())
        if not prediction.is_file():
            raise ValueError("Expected reference result is not a regular file")
        receipt["verification"] = verify_prediction(prediction, protocol)
        if not receipt["verification"]["passed"]:
            raise ValueError("Container reference disagrees with the independent verifier")
        if any(sha256(contained(source, rel)) != hashes[rel] for rel in MOUNTED_INPUTS):
            raise ValueError("Mounted input bytes changed")
        receipt["output_sha256"] = sha256(prediction)
        receipt["output_bytes"] = prediction.stat().st_size
        receipt["rehearsal_status"] = "PASS"
        return receipt
    except (OSError, ValueError) as error:
        receipt["error_category"] = type(error).__name__
        receipt["error_detail"] = str(error)
        raise
    finally:
        write_json(output / "stage2_rehearsal.json", receipt)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidate", type=Path, default=DEFAULT_CANDIDATE)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--image", help="Approved cached linux/amd64 official Python digest")
    parser.add_argument(
        "--execute", action="store_true", help="Run the trusted reference in Docker"
    )
    args = parser.parse_args()
    try:
        receipt = rehearse(args.candidate, args.output, image=args.image, execute=args.execute)
    except KeyboardInterrupt:
        print("Stage 2 reference rehearsal interrupted.", file=sys.stderr)
        return 130
    except (OSError, ValueError) as error:
        parser.error(str(error))
    print(f"Stage 2 reference rehearsal {receipt['rehearsal_status']}. D3-Gym creation NOT_RUN.")
    print(args.output / "stage2_rehearsal.json")
    return int(args.execute and receipt["rehearsal_status"] != "PASS")


if __name__ == "__main__":
    raise SystemExit(main())
