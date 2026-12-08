"""Regression tests for the batch-05 describe-ambiguity repair.

A ``describe``/``summary`` recipe reduces one column to scalar moments; a
relational template reads exactly two columns. Before the repair a describe
recipe could name two columns and the oracle silently summarized only the
first, which a blinded solver could not reproduce. These tests pin the fix.
"""

import pytest

from scripts import zenodo_factory_recipes as recipes

TWO_COL = b"a,b\n1,2\n3,4\n5,6\n7,8\n"
ONE_COL_SPEC = {"template": "describe", "group": [], "columns": ["a"], "output": "x.json"}


def test_describe_rejects_two_columns():
    spec = {"template": "describe", "group": [], "columns": ["a", "b"], "output": "x.json"}
    with pytest.raises(ValueError, match="exactly 1 column"):
        recipes.deterministic_oracle(TWO_COL, spec)


def test_summary_rejects_two_columns():
    spec = {
        "template": "summary",
        "metric": "mean",
        "group": [],
        "columns": ["a", "b"],
        "output": "x.json",
    }
    with pytest.raises(ValueError, match="exactly 1 column"):
        recipes.deterministic_oracle(TWO_COL, spec)


def test_correlation_requires_two_columns():
    spec = {"template": "correlation", "group": [], "columns": ["a"], "output": "x.json"}
    with pytest.raises(ValueError, match="exactly 2 column"):
        recipes.deterministic_oracle(TWO_COL, spec)


def test_describe_one_column_is_accepted():
    oracle = recipes.deterministic_oracle(TWO_COL, ONE_COL_SPEC)
    assert oracle == [{"key": [], "values": [4, 4.0, pytest.approx(2.5819889), 1.0, 7.0]}]


def test_describe_instruction_names_single_column_and_width():
    recipe = {
        "id": 1,
        "slug": "demo_describe",
        "template": "describe",
        "metric": "describe",
        "group": [],
        "columns": ["a"],
        "output": "demo.json",
        "question": "Summarize a.",
        "title": "Describe of a",
        "inputs": [{"filename": "t.csv"}],
    }
    instruction, _, oracle, _ = recipes.deterministic_files(recipe, {"t.csv": TWO_COL})
    text = instruction.decode()
    assert "single column a" in text
    assert "exactly five values" in text
    assert len(oracle[0]["values"]) == 5
