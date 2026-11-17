"""Fixtures are authored locally; no external I/O or production corpus."""

import shutil
from pathlib import Path

import pytest

from scientific_notebook_agents.safety import PROJECT_ROOT


def pytest_configure():
    # pytest does not create the parent of an explicit --basetemp on a clean checkout.
    (PROJECT_ROOT / ".local").mkdir(exist_ok=True)


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    import socket

    def denied(*args, **kwargs):
        raise AssertionError("Offline tests must not access the network")

    monkeypatch.setattr(socket.socket, "connect", denied)
    monkeypatch.setattr(socket, "create_connection", denied)


@pytest.fixture
def task(tmp_path):
    source = PROJECT_ROOT / "tests/fixtures/d3/task_synthetic_mean"
    destination = tmp_path / "task_synthetic_mean"
    shutil.copytree(source, destination)
    return destination


@pytest.fixture
def fixture_root() -> Path:
    return PROJECT_ROOT / "tests/fixtures"
