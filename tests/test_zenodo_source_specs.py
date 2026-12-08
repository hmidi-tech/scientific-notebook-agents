"""SYNTHETIC evidence and deduplication checks for scientific specifications."""

import json

from scripts.hpc.scitas_full_catalog import classify_license
from scripts.zenodo_source_specs import specifications


def source_specifications(lines):
    raw = json.dumps({"nbformat": 4, "cells": [{"cell_type": "code", "source": lines}]}).encode()
    source = {
        "id": 1,
        "sha256": "a" * 64,
        "repo": "synthetic/fixture",
        "path": "n.ipynb",
        "commit": "b" * 40,
    }
    return specifications(raw, source)[0]


def test_observed_and_extension_have_real_inputs_and_distinct_outputs():
    rows = source_specifications(
        [
            "import pandas as pd\n",
            "import matplotlib.pyplot as plt\n",
            "a = pd.read_csv('observations.csv')\n",
            "result = a['rain'].mean()\n",
            "result = a['rain'].mean()\n",
            "plt.scatter(a['day'], a['rain'])\n",
        ]
    )
    assert len(rows) == 2
    assert {v["scientific_relation"] for v in rows} == {
        "OBSERVED_OPERATION",
        "SOURCE_GROUNDED_EXTENSION",
    }
    assert all(v["input_dependencies"] == ["observations.csv"] for v in rows)
    assert all(v["evaluator"] == "NOT_RUN" for v in rows)


def test_dynamic_inputs_are_flagged_and_output_writes_are_not_loads():
    rows = source_specifications(
        [
            "from pandas import read_csv\n",
            "a = read_csv(config['path'])\n",
            "result = a['rain'].mean()\n",
            "b = open('output.csv', 'w')\n",
            "b.mean()\n",
        ]
    )
    assert len(rows) == 1
    assert rows[0]["input_dependencies"] == []
    assert "DYNAMIC_INPUT_REVIEW" in rows[0]["flags"]


def test_notice_classification_preserves_the_pinned_license_family():
    text = b"GNU LESSER GENERAL PUBLIC LICENSE\nVersion 2.1, February 1999\n"
    assert classify_license(text, "other") == "lgpl-2.1"
    assert classify_license(text, "gpl-3.0") is None
    assert classify_license(b"See another repository for the license details", None) is None
