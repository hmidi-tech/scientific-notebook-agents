"""SYNTHETIC checks for separate grants and source-derived quantile profiles."""

import hashlib
import json
import math

import pytest

from scripts import zenodo_factory_compute as reference
from scripts import zenodo_factory_recipes as recipe
from scripts.hpc import scitas_record_intake as intake
from scripts.hpc import scitas_supply as supply


def test_record_grant_rejects_conflicting_attachment_licenses():
    record = {
        "id": 123,
        "metadata": {
            "doi": "10.5281/zenodo.123",
            "access_right": "open",
            "license": {"id": "cc-by-4.0"},
            "creators": [{"name": "SYNTHETIC Author"}],
            "title": "SYNTHETIC measurements",
        },
    }
    assert intake.grant(record, 123)["license"] == "CC-BY-4.0"
    record["metadata"]["rights"] = [{"id": "mit"}]
    with pytest.raises(ValueError, match="conflicting"):
        intake.grant(record, 123)


def test_repository_data_notice_distinguishes_content_grants():
    assert supply.scoped_content_license(b"Data released under CC BY 4.0.") == "CC-BY-4.0"
    with pytest.raises(ValueError, match="No single"):
        supply.scoped_content_license(b"The software is under the MIT License.")


def test_record_input_is_bound_to_published_version_and_archive_path(tmp_path):
    raw = b"signal\n1\n2\n"
    record_id = 123
    claim = intake.data_claim(
        {"zenodo_record_id": record_id, "id": 2026, "sha256": "a" * 64},
        "data.csv",
        {
            "filename": "data.csv",
            "published_checksum": "md5:" + hashlib.md5(raw, usedforsecurity=False).hexdigest(),
            "url": "https://zenodo.org/records/123/files/data.csv?download=1",
        },
        raw,
        {
            "license": "CC-BY-4.0",
            "license_url": "https://zenodo.org/records/123#rights",
            "attribution": "SYNTHETIC file",
        },
        "b" * 64,
        tmp_path,
    )
    asset = claim["asset"]
    recipe.valid_input(asset)
    with pytest.raises(ValueError, match="checksum-pinned"):
        recipe.valid_input({**asset, "url": asset["url"].replace("/123/", "/124/")})
    with pytest.raises(ValueError, match="checksum-pinned"):
        recipe.valid_input(
            {**asset, "zenodo": {**asset["zenodo"], "archive_member": "../outside.csv"}}
        )


def test_source_profile_requires_original_loop_and_quantiles():
    code = """
for sensor in datasets_preprocessed:
    frame = pd.read_csv(f"{sensor}_preprocessed.csv", sep=";")
    minimum = frame[['Temperature', 'Humidity']].min()
    maximum = frame[['Temperature', 'Humidity']].max()
    mean = frame[['Temperature', 'Humidity']].mean()
    sd = frame[['Temperature', 'Humidity']].std()
    middle = frame[['Temperature', 'Humidity']].median()
    qs = frame[['Temperature', 'Humidity']].quantile([0.25, 0.75])
"""

    def notebook(lines):
        return json.dumps(
            {"nbformat": 4, "cells": [{"cell_type": "code", "source": lines}]}
        ).encode()

    assert intake.two_column_profile(notebook(code)) == 0
    assert intake.two_column_profile(notebook(code.replace("0.25", "0.2"))) is None
    assert (
        intake.two_column_profile(notebook(code.replace("datasets_preprocessed", "unknown")))
        is None
    )


def test_quantile_profile_uses_independent_linear_interpolation(tmp_path):
    data = b"signal;other\n1;x\n2;y\nNaN;z\n4;x\n7;y\n"
    projected = recipe.project_csv(
        data, {"delimiter": ";", "mapping": {"signal": "signal"}, "pandas_default_na": True}
    )
    spec = {"template": "quantile_profile", "columns": ["signal"], "group": []}
    file = tmp_path / "synthetic.csv"
    file.write_bytes(projected)
    result = recipe.deterministic_oracle(projected, spec)
    assert result[0]["values"] == pytest.approx([1, 7, 3.5, math.sqrt(7), 1.75, 3, 4.75])
    assert reference.calculate(file, spec)[0]["values"] == pytest.approx(result[0]["values"])
