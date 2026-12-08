"""SYNTHETIC checks that Slurm worker wrappers can import the project package.

Regression for Jed job 42589137, which failed at startup with
``ModuleNotFoundError: No module named 'scientific_notebook_agents'`` because the
``--wrap`` command ran ``python -m scripts...`` under ``--export=NIL`` without the
release ``src`` directory on ``PYTHONPATH``. No Slurm command is executed here.
"""

import os
import shlex
import subprocess
import sys
from pathlib import Path

import pytest

from scripts.hpc import scitas_mass_candidates as mass

EXTENSION = (sys.executable, "-m", "scripts.hpc.scitas_mass_extension")


def _capture_submission(tmp_path, monkeypatch, worker_command):
    release = tmp_path / "releases" / "intake-synthetic"
    release.mkdir(parents=True)
    calls = []

    def fake_slurm(command, *args):
        calls.append((command, args))
        if command != "sbatch":
            raise AssertionError(f"Unexpected Slurm command {command}")
        return "4242"

    monkeypatch.setattr(mass.c, "ROOT", release)
    monkeypatch.setattr(mass.c, "slurm", fake_slurm)
    run = release / "experiments" / "synthetic-run"
    job = mass.submit(run, "intake", [], 1, worker_command=worker_command)
    assert job == "4242"
    assert len(calls) == 1
    args = calls[0][1]
    options = dict(arg.split("=", 1) for arg in args if arg.startswith("--") and "=" in arg)
    return release, options, shlex.split(options["--wrap"])


def _environment(wrap):
    assert wrap[0] == "env"
    settings = {}
    for token in wrap[1:]:
        if "=" not in token or token.startswith(("/", "-", ".")):
            break
        key, value = token.split("=", 1)
        settings[key] = value
    return settings


@pytest.mark.parametrize("worker_command", [EXTENSION, ("./production.sh", "mass")])
def test_wrapper_exports_release_src_on_pythonpath(tmp_path, monkeypatch, worker_command):
    release, options, wrap = _capture_submission(tmp_path, monkeypatch, worker_command)
    assert options["--export"] == "NIL"
    assert options["--chdir"] == str(release)
    entries = _environment(wrap)["PYTHONPATH"].split(os.pathsep)
    assert str(release / "src") in entries
    assert wrap[-len(worker_command) - 1 :] == [*worker_command, "_intake"]


def test_wrapper_command_imports_package_in_empty_environment(tmp_path, monkeypatch):
    """Replay the generated wrapper as Slurm would with --export=NIL.

    ``-S`` skips site-packages so a developer editable install cannot mask the defect.
    """
    _, _, wrap = _capture_submission(tmp_path, monkeypatch, EXTENSION)
    real_root = Path(mass.__file__).resolve().parents[2]
    settings = _environment(wrap)
    settings["PYTHONPATH"] = settings["PYTHONPATH"].replace(
        str(mass.c.ROOT), str(real_root)
    )
    probe = (
        "import scientific_notebook_agents, scripts.hpc.executor, "
        "scripts.hpc.scitas_mass_extension"
    )
    bare = subprocess.run(
        [sys.executable, "-S", "-c", probe],
        cwd=real_root,
        env={"PATH": "/usr/bin:/bin"},
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert "scientific_notebook_agents" in bare.stderr
    wrapped = subprocess.run(
        [sys.executable, "-S", "-c", probe],
        cwd=real_root,
        env={"PATH": "/usr/bin:/bin", **settings},
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert wrapped.returncode == 0, wrapped.stderr
