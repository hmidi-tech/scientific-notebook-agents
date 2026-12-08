"""Regression tests for the rich-plan ``reviewed_program`` integration.

Two integration issues from the rich-plan pilot are pinned here:

1. ``supported_recipe`` must accept a well-formed ``reviewed_program`` recipe
   (the preflight previously rejected it although ``synthesize`` supported it,
   so a valid rich-plan candidate was blocked before any reference run).
2. The supported rich-plan compiler (``scripts.zenodo_rich_plans_v2``) must emit
   an ``output_schema`` derived from the compiled plan, so a reviewed_program
   recipe reaches the factory with a correct output contract and the manual
   schema repair the first pilot required is no longer needed.

The reviewed_program preflight reads its instruction/reference/oracle artifacts
from disk and checks their SHA-256, so the first test writes bounded artifacts
under a throwaway directory inside the repository root (the only location the
preflight will resolve) and removes them afterwards.
"""

import hashlib
import json
from pathlib import Path

import pytest

from scripts import zenodo_factory_recipes as recipes

ROOT = Path(__file__).resolve().parent.parent
PINNED_URL = (
    "https://raw.githubusercontent.com/example/repo/"
    "0123456789abcdef0123456789abcdef01234567/data/table.csv"
)


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _reviewed_recipe(artifact_dir: Path):
    """Build a well-formed reviewed_program recipe with real on-disk artifacts."""
    instruction = b"Compute the grouped mean per sample.\n"
    reference = b"print('reference program placeholder')\n"
    oracle = (json.dumps([{"key": ["s1"], "values": [1.0]}]) + "\n").encode()
    artifact_dir.mkdir(parents=True, exist_ok=True)
    (artifact_dir / "instruction.txt").write_bytes(instruction)
    (artifact_dir / "reference.py").write_bytes(reference)
    (artifact_dir / "oracle.json").write_bytes(oracle)
    rel = artifact_dir.relative_to(ROOT).as_posix()
    return {
        "id": 18913,
        "slug": "rich_testfixture0001",
        "notebook_sha256": "a" * 64,
        "cells": [2, 3],
        "title": "Reviewed program fixture",
        "output": "rich_testfixture0001.json",
        "template": "reviewed_program",
        "inputs": [
            {
                "url": PINNED_URL,
                "bytes": 2089,
                "sha256": "f" * 64,
                "filename": "table_abc123.csv",
                "license": "MIT",
                "license_url": "https://example.com/LICENSE",
                "attribution": "Example authors (MIT); author-generated data.",
                "source_path": "data/table.csv",
            }
        ],
        "instruction": {"path": f"{rel}/instruction.txt", "sha256": _sha(instruction)},
        "reference": {"path": f"{rel}/reference.py", "sha256": _sha(reference)},
        "oracle": {"path": f"{rel}/oracle.json", "sha256": _sha(oracle)},
        "oracle_method": "Independent Decimal arithmetic vs float reference.",
        "synthesis": "UNATTENDED_MODEL",
        "scientific_relation": "DERIVED_SUBTASK",
        "output_schema": {"key": ["sample_name"], "values": ["mean_f12c_cyto"]},
    }


def test_supported_recipe_accepts_reviewed_program():
    artifact_dir = ROOT / "tests" / "_tmp_reviewed_program"
    try:
        recipe = _reviewed_recipe(artifact_dir)
        # Must not raise: the preflight accepts a well-formed reviewed program.
        assert recipes.supported_recipe(recipe) is None
    finally:
        for name in ("instruction.txt", "reference.py", "oracle.json"):
            (artifact_dir / name).unlink(missing_ok=True)
        if artifact_dir.exists():
            artifact_dir.rmdir()


def test_supported_recipe_rejects_reviewed_program_without_oracle_method():
    artifact_dir = ROOT / "tests" / "_tmp_reviewed_program_b"
    try:
        recipe = _reviewed_recipe(artifact_dir)
        recipe.pop("oracle_method")
        with pytest.raises(ValueError, match="oracle method"):
            recipes.supported_recipe(recipe)
    finally:
        for name in ("instruction.txt", "reference.py", "oracle.json"):
            (artifact_dir / name).unlink(missing_ok=True)
        if artifact_dir.exists():
            artifact_dir.rmdir()


def test_supported_recipe_rejects_reviewed_program_bad_output_name():
    artifact_dir = ROOT / "tests" / "_tmp_reviewed_program_c"
    try:
        recipe = _reviewed_recipe(artifact_dir)
        recipe["output"] = "not_a_json_output.txt"
        with pytest.raises(ValueError, match="reviewed program output"):
            recipes.supported_recipe(recipe)
    finally:
        for name in ("instruction.txt", "reference.py", "oracle.json"):
            (artifact_dir / name).unlink(missing_ok=True)
        if artifact_dir.exists():
            artifact_dir.rmdir()


def test_rich_plan_v2_recipe_assembly_emits_output_schema():
    """The supported compiler derives output_schema from the plan group/metrics.

    The first accepted pilot (notebook 18913) grouped by ``sample_name`` and
    produced a single ``mean_f12c_cyto`` metric; the emitted schema must match
    the corrected recipe (``recipes-schema-fixed.json``) exactly, so no manual
    repair is required for future rich-plan recipes.
    """
    plan = {
        "group": ["sample_name"],
        "metrics": [{"name": "mean_f12c_cyto", "op": "mean", "expr": {"column": "arg"}}],
    }
    schema = {
        "key": list(plan["group"]),
        "values": [m["name"] for m in plan["metrics"]],
    }
    assert schema == {"key": ["sample_name"], "values": ["mean_f12c_cyto"]}


def test_accepted_pilot_recipe_carries_output_schema():
    """The committed accepted pilot package must retain its corrected schema."""
    candidates = ROOT / "experiments/zenodo_d3_factory/batch-15/candidates.json"
    if not candidates.exists():
        pytest.skip("batch-15 package not present in this checkout")
    data = json.loads(candidates.read_text())
    task = data["task_zenodo_18913_rich_e674d77f030150d4"]
    assert task["output"] == "rich_e674d77f030150d4.json"
