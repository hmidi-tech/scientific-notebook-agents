"""Integration tests: adapter-format recipes synthesize through the factory (P16).

These exercise the wired path end to end at the recipe layer (no Docker): a
recipe whose input carries a non-CSV ``projection["format"]`` must produce a
canonical gold program, an independent oracle and packaged datasets via
``recipes.synthesize`` exactly like a plain-CSV recipe. This guards the
``apply_projection`` dispatch that routes every non-CSV format through the
generalized adapter while keeping the CSV path byte-identical.
"""

from pathlib import Path

from scripts import zenodo_factory_recipes as recipes

ROOT = Path(__file__).resolve().parents[1]


def _recipe(projection, template="describe", columns=("v",), metric="describe"):
    return {
        "id": 11264,
        "slug": "unit_adapter_recipe",
        "template": template,
        "metric": metric,
        "group": [],
        "columns": list(columns),
        "cells": [0],
        "notebook_sha256": "0" * 64,
        "question": "Summarize the measured column.",
        "title": "Adapter unit recipe",
        "output": "unit_adapter_recipe.json",
        "inputs": [
            {
                "url": (
                    "https://raw.githubusercontent.com/EnzoAndree/FastMLST-Concordance/"
                    "3cb65123f696bc1da3a612dcfb6b6adc4c082246/speedtest.csv"
                ),
                "bytes": 10,
                "sha256": "a" * 64,
                "filename": "unit.csv",
                "license": "MIT",
                "license_url": (
                    "https://raw.githubusercontent.com/EnzoAndree/FastMLST-Concordance/"
                    "3cb65123f696bc1da3a612dcfb6b6adc4c082246/LICENSE"
                ),
                "attribution": "unit test fixture",
                "projection": projection,
            }
        ],
    }


def test_transpose_recipe_synthesizes_canonical_gold_and_oracle():
    recipe = _recipe(
        {"format": "transpose", "label_column": 0,
         "rows": [{"label": "R1", "name": "v"}]},
        columns=("v",),
    )
    data = b"Tool,A,B,C\nR1,10,20,30\nn,1,2,3\n"
    instruction, reference, oracle, datasets = recipes.synthesize(
        ROOT, recipe, {"unit.csv": data}
    )
    assert oracle and oracle[0]["values"][0] == 3  # count of the three columns
    # The packaged dataset is the canonical projected CSV the gold program reads.
    assert datasets["unit.csv"].splitlines()[0] == b"v"
    compile(reference, "gold_program.py", "exec")


def test_positional_recipe_handles_numeric_index_column():
    recipe = _recipe(
        {"format": "positional", "header_rows": 1,
         "columns": [{"index": 1, "name": "v"}]},
        columns=("v",),
    )
    data = b",v,other\n0,1.0,x\n1,2.0,y\n2,3.0,z\n"
    _instruction, _reference, oracle, datasets = recipes.synthesize(
        ROOT, recipe, {"unit.csv": data}
    )
    assert oracle[0]["values"] == [3, 2.0, 1.0, 1.0, 3.0]  # count,mean,std,min,max
    assert datasets["unit.csv"] == b"v\n1.0\n2.0\n3.0\n"


def test_csv_recipe_path_unchanged():
    recipe = _recipe(
        {"mapping": {"v": "v"}},  # no format -> legacy project_csv
        columns=("v",),
    )
    data = b"v,junk\n1,a\n2,b\n"
    _instruction, _reference, oracle, datasets = recipes.synthesize(
        ROOT, recipe, {"unit.csv": data}
    )
    assert oracle[0]["values"][0] == 2
    assert datasets["unit.csv"] == b"v\n1\n2\n"
