"""Opt-in read-only integration checks; no model call or Docker pull/run."""

import os

import pytest

from scientific_notebook_agents.corpus.sqlite import inspect_schema
from scientific_notebook_agents.d3.docker import docker_availability
from scientific_notebook_agents.safety import PROJECT_ROOT

pytestmark = pytest.mark.integration


@pytest.mark.skipif(
    os.environ.get("SNA_CHECK_DOCKER") != "1",
    reason="Opt-in: SNA_CHECK_DOCKER=1; Docker CLI/daemon required",
)
def test_local_docker_readiness():
    result = docker_availability("hananemoussa/d3-gym:task_1", PROJECT_ROOT)
    assert result["cli"] == result["daemon"] == "AVAILABLE"


@pytest.mark.skipif(
    os.environ.get("SNA_CHECK_REAL_DB") != "1",
    reason="Opt-in: verified real db.sqlite and SNA_CHECK_REAL_DB=1 required",
)
def test_real_database_introspection():
    result = inspect_schema(PROJECT_ROOT / "data/raw/db.sqlite")
    assert any(obj["type"] == "table" for obj in result["objects"])
