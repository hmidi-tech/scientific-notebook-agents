"""Python execution adapters for generated references and deterministic Stage G."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory

from scientific_notebook_agents.agents.process import BackendError, run_streamed

PROBE = """
import json, os, socket
from pathlib import Path
assert Path("visible.txt").read_text() == "authorized input"
assert not Path(__import__("sys").argv[1]).exists(), "host sentinel exposed"
try:
    Path("unexpected.txt").write_text("write")
except OSError:
    pass
else:
    raise ValueError("input is writable")
assert not any(name in os.environ for name in (
    "TOKEN_SENTINEL", "OPENAI_API_KEY", "SWISSAI_RESEARCH_API_KEY", "SSH_AUTH_SOCK"
))
assert all(name == "lo" for _, name in socket.if_nameindex())
assert os.readlink("/proc/self/ns/net") != __import__("sys").argv[2]
assert os.readlink("/proc/self/ns/pid") != __import__("sys").argv[3]
assert not Path("/var/run/docker.sock").exists()
assert os.getuid() != 0
print(json.dumps({"read_only_input": True, "network_namespace": True,
                  "pid_namespace": True, "host_sentinel_hidden": True,
                  "credential_environment_absent": True}))
"""


@dataclass(frozen=True)
class Executor:
    backend: str
    image: str
    executable: str
    probe: dict | None = None

    def run(self, task, script, args, *, timeout, writable):
        """Run one stage in a fresh process. Only generated code may use trusted_host."""
        if self.backend == "trusted_host":
            argv = [self.executable, "-I", "-c", script, *args]
            return invoke(argv, task, timeout)
        if self.backend != "apptainer" or not self.probe:
            raise ValueError("Apptainer isolation assessment is required")
        with TemporaryDirectory(prefix=".apptainer-output-", dir=task.parent) as folder:
            argv = apptainer_argv(self.executable, self.image, task)
            if writable:
                argv += ["--bind", f"{folder}:/task/pred_results:rw"]
            return invoke([*argv, self.image, "python", "-I", "-c", script, *args], task, timeout)


def invoke(argv, task, timeout):
    try:
        return run_streamed(argv, cwd=task, timeout=timeout, max_bytes=200_000)
    except BackendError as exc:
        raise ValueError(f"Executor {exc.category}") from exc


def apptainer_argv(executable, image, task):
    if any(c in str(task) + str(image) for c in ",:\n"):
        raise ValueError("Unsupported bind-path characters")
    return [
        executable,
        "exec",
        "--containall",
        "--cleanenv",
        "--no-privs",
        "--no-mount",
        "home,cwd,hostfs,bind-paths",
        "--net",
        "--network",
        "none",
        "--bind",
        f"{task}:/task:ro",
        "--pwd",
        "/task",
    ]


def assessed_apptainer(run, policy):
    """Verify the pinned runtime and exercise the boundary on the allocated node."""
    if not os.environ.get("SLURM_JOB_ID"):
        raise ValueError("Apptainer assessment requires an allocated compute node")
    if not policy.get("isolation_approval_reference"):
        raise ValueError("Missing SCITAS isolation approval reference")
    image = Path(policy["image"]).resolve(strict=True)
    if image.suffix != ".sif" or not image.is_file():
        raise ValueError("A local Apptainer SIF image is required")
    with image.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    if digest != policy["image_sha256"]:
        raise ValueError("Apptainer image checksum mismatch")
    executable = shutil.which(policy.get("executable", "apptainer"))
    if not executable:
        raise ValueError("Apptainer executable unavailable")
    version = subprocess.run(
        [executable, "--version"],
        check=True,
        text=True,
        capture_output=True,
        timeout=10,
        env={"PATH": os.defpath},
    ).stdout.strip()
    if version != policy["runtime_version"]:
        raise ValueError("Apptainer runtime version mismatch")
    with TemporaryDirectory(prefix="isolation-", dir=run) as folder:
        base = Path(folder)
        sentinel = base / "host-sentinel"
        sentinel.write_text("host only")
        task = base / "inputs"
        task.mkdir()
        (task / "visible.txt").write_text("authorized input")
        argv = [
            *apptainer_argv(executable, image, task),
            str(image),
            "python",
            "-I",
            "-c",
            PROBE,
            str(sentinel),
            os.readlink("/proc/self/ns/net"),
            os.readlink("/proc/self/ns/pid"),
        ]
        probe = json.loads(invoke(argv, task, 30).stdout)
    probe.update(version=version, image_sha256=digest, job_id=os.environ["SLURM_JOB_ID"])
    return Executor("apptainer", str(image), executable, probe)


def trusted_python():
    return Executor("trusted_host", "trusted-generated-python", sys.executable)
