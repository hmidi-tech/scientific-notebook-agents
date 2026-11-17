"""Read-only host diagnostics without credentials or full environment dumps."""

import importlib.metadata
import os
import platform
import shutil
import sys
from pathlib import Path

from .agents.process import BackendError, run_bounded


def collect_preflight(root: Path) -> dict:
    commands = {
        "git_status": ["git", "status", "--short", "--branch"],
        "git_root": ["git", "rev-parse", "--show-toplevel"],
        "conda": ["conda", "--version"],
        "docker_version": ["docker", "--version"],
        "docker_daemon": ["docker", "info", "--format", "{{.ServerVersion}}"],
        "codex": ["codex", "--version"],
        "claude": ["claude", "--version"],
        "ruff": ["ruff", "--version"],
    }
    checks = {}
    for name, argv in commands.items():
        binary = shutil.which(argv[0])
        if binary is None:
            checks[name] = {"status": "MISSING", "output": None}
            continue
        try:
            response = run_bounded([binary, *argv[1:]], cwd=root, timeout=5)
            checks[name] = {
                "status": "AVAILABLE",
                "output": response.stdout.strip(),
                "stderr": response.stderr.strip(),
            }
        except BackendError as exc:
            checks[name] = {"status": exc.category, "output": None}
    identity = {}
    for key in ("user.name", "user.email"):
        try:
            value = run_bounded(["/usr/bin/git", "config", "--get", key], cwd=root, timeout=3)
            identity[key] = bool(value.stdout.strip())
        except BackendError:
            identity[key] = False
    packages = {}
    for name in ("pytest", "ruff", "nbformat", "numpy", "pandas", "matplotlib", "setuptools"):
        try:
            packages[name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            packages[name] = None
    return {
        "project_root": str(root.resolve()),
        "python": platform.python_version(),
        "python_executable": sys.executable,
        "conda_env": os.environ.get("CONDA_DEFAULT_ENV"),
        "platform": platform.system(),
        "kernel": platform.release(),
        "wsl": "microsoft" in platform.release().lower(),
        "disk_free_bytes": shutil.disk_usage(root).free,
        "cpu_count": os.cpu_count(),
        "packages": packages,
        "git_identity_present": identity,
        "checks": checks,
    }
