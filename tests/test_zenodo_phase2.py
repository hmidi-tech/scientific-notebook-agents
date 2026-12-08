"""Targeted regressions for Phase 2 task synthesis and isolation."""

import json

from scripts import zenodo_task_factory as factory


def test_slice_resolves_alias_path_mutation_and_helper():
    code = [
        "from pandas import read_csv as load\nfrom os.path import join as path_join",
        "folder = '../inputs'\npath = path_join(folder, 'observations.csv')",
        "data = load(path)",
        "def to_metres(series):\n    return series / 100",
        "data.loc[:, 'height'] = to_metres(data['height'])",
        "unrelated = [",
        "%matplotlib inline\nmean = data.groupby('station')['height'].mean()",
    ]
    raw = json.dumps(
        {
            "nbformat": 4,
            "nbformat_minor": 5,
            "metadata": {},
            "cells": [
                {
                    "cell_type": "code",
                    "metadata": {},
                    "source": c,
                    "outputs": [],
                    "execution_count": None,
                }
                for c in code
            ],
        }
    ).encode()
    info = factory.inspect_notebook(raw)
    assert info["data_paths"] == ["../inputs/observations.csv"]
    assert info["subtasks"][-1]["slice"] == [0, 1, 2, 3, 4, 6]
