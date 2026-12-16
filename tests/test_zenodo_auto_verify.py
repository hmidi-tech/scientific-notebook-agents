"""Tests for the automated scientific-fidelity verification protocol.

These exercise the metamorphic data-dependence check that distinguishes a
genuine data-dependent computation from a constant/hardcoded answer, plus the
perturbation helper. No network, no Docker, no model inference.
"""

from scripts import zenodo_auto_verify as av
from scripts import zenodo_rich_plans_v2 as richv2

DATA = b"g,x\na,1\na,2\nb,3\nb,4\n"


def _plan(metrics, filters=None, group=("g",)):
    return {
        "title": "t",
        "objective": "o",
        "asset": "a",
        "cells": [1, 2],
        "filters": filters or [],
        "group": list(group),
        "metrics": metrics,
    }


def test_perturb_finds_numeric_column():
    plan = _plan([{"name": "m", "op": "mean", "expr": {"column": "x"}}])
    perturbed, col = av._perturb_value_column(DATA, plan)
    assert col == "x"
    assert perturbed is not None
    # Baseline differs from perturbed (2x the column).
    assert richv2.oracle(DATA, plan) != richv2.oracle(perturbed, plan)


def test_perturb_skips_constant_metric():
    plan = _plan([{"name": "c", "op": "mean", "expr": {"const": 5}}])
    perturbed, col = av._perturb_value_column(DATA, plan)
    assert perturbed is None and col is None


def test_verify_batch_handles_missing_plan(tmp_path):
    # A recipe with no artifacts/plan.json -> PENDING_REVIEW, never crashes.
    recipe = {
        "id": 18913,
        "slug": "rich_missing",
        "template": "reviewed_program",
        "output_schema": {"key": ["g"], "values": ["m"]},
        "inputs": [
            {
                "filename": "f.csv",
                "sha256": "0" * 64,
                "bytes": 1,
                "url": "https://example/f.csv",
                "license": "MIT",
                "license_url": "https://example/L",
                "attribution": "x",
            }
        ],
    }
    report = av.verify_batch([recipe], tmp_path)
    assert report["pending_review"] == ["task_zenodo_18913_rich_missing"]
    assert report["auto_verified"] == []


def test_schema_incomplete_is_pending(tmp_path):
    recipe = {
        "id": 1,
        "slug": "rich_s",
        "template": "reviewed_program",
        "output_schema": {"key": ["g"], "values": []},
        "inputs": [{}],
    }
    v = av.verify_candidate(recipe, tmp_path)
    assert v["verdict"] == "PENDING_REVIEW"
    assert v["checks"]["V1_SCHEMA_COMPLETE"] is False
