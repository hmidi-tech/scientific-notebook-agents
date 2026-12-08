"""SYNTHETIC checks for statically grounded tabular drafts."""

import json

from scripts.zenodo_tabular_candidates import drafts


def test_literal_path_grouped_statistic_is_retained_once():
    raw = json.dumps(
        {
            "nbformat": 4,
            "cells": [
                {
                    "cell_type": "code",
                    "source": [
                        "import pandas as pd\n",
                        "table = 'observations.csv'\n",
                        "data = pd.read_csv(table)\n",
                        "data.head()\n",
                        "display(data.groupby('site')['temperature'].mean())\n",
                        "answer = data.groupby('site')['temperature'].mean()\n",
                        "data = load_arbitrary_data()\n",
                        "display(data.groupby('site')['salinity'].mean())\n",
                    ],
                }
            ],
        }
    ).encode()
    source = {
        "id": 111,
        "notebook_sha256": "a" * 64,
        "commit": "b" * 40,
        "path": "SYNTHETIC.ipynb",
        "repo": "synthetic/example",
    }
    (result,) = drafts(raw, source)
    assert result["scientific_objective"]["path"] == "observations.csv"
    assert result["scientific_objective"]["groups"] == ["site"]
    assert result["output_schema"] == {"key": ["site"], "values": ["temperature"]}
    assert result["reference"] == "NOT_RUN"
