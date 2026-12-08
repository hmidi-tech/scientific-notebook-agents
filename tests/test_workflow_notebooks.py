import json

import pytest

from scientific_notebook_agents.d3.docker import docker_availability, docker_plan
from scientific_notebook_agents.d3.workflow import (
    parse_filter_response,
    parse_judge_response,
    workflow_plan,
)
from scientific_notebook_agents.notebooks.audit import audit_notebook


def test_filter_contract():
    raw = "#### dummy_data: 0\n#### has_mock: 0\n#### valid: 1\n#### response: fixture"
    assert parse_filter_response(raw)["valid"] == 1
    with pytest.raises(ValueError):
        parse_filter_response(raw.replace("valid: 1", "valid: 0"))
    with pytest.raises(ValueError):
        parse_filter_response(raw + "\n#### valid: 1")
    with pytest.raises(ValueError):
        parse_filter_response("#### has_mock: nonsense\n" + raw)
    with pytest.raises(ValueError):
        parse_filter_response(raw.replace("response: fixture", "response:   "))
    with pytest.raises(ValueError):
        parse_filter_response(raw + "\u2028#### valid: 0")


@pytest.mark.parametrize(
    ("dummy_data", "has_mock", "valid", "expected"),
    [
        (0, 0, 0, None),  # Conservative rejection is outside the pinned prompt's grammar.
        (0, 0, 1, 1),
        (0, 1, 0, 0),
        (0, 1, 1, None),
        (1, 0, 0, 0),
        (1, 0, 1, None),
        (1, 1, 0, 0),
        (1, 1, 1, None),
    ],
)
def test_pinned_filter_truth_table(dummy_data, has_mock, valid, expected):
    response = (
        f"#### dummy_data: {dummy_data}\n#### has_mock: {has_mock}\n"
        f"#### valid: {valid}\n#### response: SYNTHETIC recorded judgement"
    )
    if expected is None:
        with pytest.raises(ValueError, match="Contradictory filter verdict"):
            parse_filter_response(response)
    else:
        assert parse_filter_response(response)["valid"] == expected


def test_workflow_plan_preassembled_only(task, tmp_path):
    upstream = tmp_path / "upstream"
    (upstream / "workflow").mkdir(parents=True)
    (upstream / "workflow/run_d3_creation_workflow.py").write_text("# planning fixture only")
    plan = workflow_plan(upstream, task.parent, tmp_path / "results")
    assert plan["prepared_tasks"] == 1
    assert all(s["input_count"] is None for s in plan["stages"])
    assert plan["argv"][plan["argv"].index("--exec-workers") + 1] == "1"
    empty = tmp_path / "raw_repo"
    empty.mkdir()
    with pytest.raises(ValueError, match="preassembled"):
        workflow_plan(upstream, empty, tmp_path / "results")


@pytest.mark.parametrize(
    "raw",
    [
        '{"valid":"false","reason":"x","confidence":0.9}',
        '{"valid":true,"reason":"x","confidence":NaN}',
        "{}",
    ],
)
def test_judge_must_be_structured(raw):
    with pytest.raises(ValueError):
        parse_judge_response(raw)


def test_judge_valid():
    assert (
        parse_judge_response('{"valid":false,"reason":"fixture","confidence":0.9}')["valid"]
        is False
    )


def test_docker_dry_run(tmp_path, monkeypatch):
    solution = tmp_path / "solution.py"
    solution.write_text("# synthetic fixture, never run by this test")
    plan = docker_plan("hananemoussa/d3-gym:task_1", solution)
    assert plan["status"] == "NOT_RUN" and plan["attempted"] is None
    assert "--pull=never" in plan["evaluate_argv"] and "--network=none" in plan["evaluate_argv"]
    assert "run_and_eval" == plan["evaluate_argv"][-1]
    monkeypatch.setattr("shutil.which", lambda _: None)
    assert docker_availability(plan["image"], tmp_path)["cli"] == "MISSING"
    with pytest.raises(ValueError):
        docker_plan("arbitrary:latest", solution)


def test_notebook_static_only(fixture_root):
    audit = audit_notebook(fixture_root / "notebooks/dependencies.ipynb")
    assert audit["execution_status"] == "NOT_RUN"
    assert audit["cells"][2]["depends_on_cells"] == [1]
    assert "RANDOMNESS_REQUIRES_RUN_TO_RUN_CHECK" in audit["cells"][3]["flags"]
    assert audit["cells"][4]["literal_open_paths"] == ["missing.csv"]
    assert "RAISE_PRESENT" in audit["cells"][5]["flags"]
    assert all(c["independence"] == "UNPROVEN" for c in audit["cells"])


def test_augmented_assignment_and_magic(tmp_path):
    path = tmp_path / "synthetic.ipynb"
    path.write_text(
        json.dumps(
            {
                "nbformat": 4,
                "cells": [
                    {"cell_type": "code", "source": "x = 1"},
                    {"cell_type": "code", "source": "x += 1"},
                    {"cell_type": "code", "source": "%matplotlib inline"},
                ],
            }
        )
    )
    cells = audit_notebook(path)["cells"]
    assert cells[1]["depends_on_cells"] == [0]
    assert cells[2]["parse_status"] == "UNSUPPORTED_SYNTAX_OR_MAGIC"
