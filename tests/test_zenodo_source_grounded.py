"""Unit tests for the source-grounded extraction route (``zenodo_source_grounded``).

These cover the route's scientific core without Docker, network or model
inference:

* each registered seed's reviewed reference program extracts via the factory's
  own ``selected_program`` function-selection path and compiles;
* the standard-library reference reproduces the original computation and agrees
  byte-for-byte (within factory tolerance) with the independent pandas/scipy
  oracle, so acceptance never rests on oracle sensitivity alone;
* ``generate`` emits a schema-valid ``reviewed_program`` recipe accepted by the
  factory's ``supported_recipe`` and ``synthesize`` contracts;
* the emitted task identities are distinct from the prior single-metric tasks
  for the same notebooks (no duplicate of a previous projection-only task).

The pinned original datasets live in the phase-2 cache; tests that need them
skip cleanly when that cache is absent (fresh checkout / CI).
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from scripts import zenodo_factory_recipes as recipes
from scripts import zenodo_source_grounded as seeded

ROOT = Path(__file__).resolve().parents[1]
STATE = ROOT / "data/raw/zenodo-task-factory-phase2"
RIGHTS = ROOT / "experiments/runs/automated_mass_production_v2/rights_v2.json"


def _cache_available(seed: seeded.Seed) -> bool:
    if not RIGHTS.exists():
        return False
    try:
        record = seeded._rights_for(seed, [RIGHTS])
    except (ValueError, OSError):
        return False
    asset = record["asset"]
    return (STATE / "inputs" / asset["sha256"]).exists() and (
        STATE / "sources" / f"{seed.notebook_id}.json"
    ).exists()


@pytest.mark.parametrize("notebook_id", sorted(seeded.SEEDS))
def test_reference_extracts_and_compiles(notebook_id):
    seed = seeded.SEEDS[notebook_id]
    source = (seeded.SEED_DIR / seed.reference_module).read_text(encoding="utf-8")
    extracted = recipes.selected_program(source, seed.reference_function)
    # Self-contained: compiles with no module-level constants left dangling.
    compile(extracted, "gold_program.py", "exec")
    assert f"def {seed.reference_function}(" in extracted


@pytest.mark.parametrize("notebook_id", sorted(seeded.SEEDS))
def test_generate_cross_checks_against_independent_oracle(tmp_path, notebook_id):
    seed = seeded.SEEDS[notebook_id]
    if not _cache_available(seed):
        pytest.skip("pinned original dataset not cached in this checkout")
    run = tmp_path / "run"
    recipe, oracle = seeded.build_recipe(seed, [RIGHTS], run)

    # The recipe is a schema-valid reviewed_program the factory accepts.
    assert recipe["template"] == "reviewed_program"
    assert recipe["synthesis"] == "SOURCE_GROUNDED_EXTRACTION"
    assert recipe["inputs"][0]["sha256"]
    # No projection: the full original dataset is shipped, which is the fix for
    # the measured failure (narrow historical projections).
    assert "projection" not in recipe["inputs"][0]
    recipes.supported_recipe(recipe)

    # The oracle is nonempty and byte-consistent with the reference the Docker
    # stage will run (checked inside build_recipe; re-assert the contract here).
    assert oracle
    assert all(row["values"] for row in oracle)

    # Task identity is distinct from the prior projection-only tasks.
    task_id = recipes.task_identity(recipe)
    assert task_id == f"task_zenodo_{notebook_id}_{recipe['slug']}"
    assert "source" in recipe["slug"]


def test_11264_reference_reproduces_source_values(tmp_path):
    """The throughput/fold-change seed matches known original-notebook values."""
    seed = seeded.SEEDS[11264]
    if not _cache_available(seed):
        pytest.skip("pinned speedtest.csv not cached in this checkout")
    record = seeded._rights_for(seed, [RIGHTS])
    _, raw = seeded._cached_input(seed, record)
    base = tmp_path / "benchmark/datasets"
    base.mkdir(parents=True)
    (base / seed.input_filename).write_bytes(raw)

    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "ref11264", seeded.SEED_DIR / seed.reference_module
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    rows = module.compute(tmp_path / "benchmark/datasets")

    # 207 melted records (69 measurement columns x 3 replicates).
    assert len(rows) == 207
    # First record: 1 CPU / PubMLST / B. cepacia / S1, throughput n/R1*60.
    key, values = rows[0]
    assert key == ["1 CPU", "PubMLST", "B. cepacia", "S1"]
    assert values[0] == pytest.approx(186 / 1988.597 * 60.0, rel=1e-12)
    # The mlst baseline row (iloc[3]) has fold-change exactly 1.0.
    baseline_rows = [v[1] for _, v in rows if abs(v[1] - 1.0) < 1e-12]
    assert baseline_rows  # at least one group's baseline normalizes to 1.0


def test_18923_reference_preserves_zero_behavior(tmp_path):
    """The joint-group gmean seed keeps a zero group's geometric mean at 0.0."""
    seed = seeded.SEEDS[18923]
    if not _cache_available(seed):
        pytest.skip("pinned colony spreadsheet not cached in this checkout")
    record = seeded._rights_for(seed, [RIGHTS])
    _, raw = seeded._cached_input(seed, record)
    base = tmp_path / "benchmark/datasets"
    base.mkdir(parents=True)
    (base / seed.input_filename).write_bytes(raw)

    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "ref18923", seeded.SEED_DIR / seed.reference_module
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    rows = module.compute(tmp_path / "benchmark/datasets")

    # 24 joint (cond, short_name) groups; sorted lexicographically.
    assert len(rows) == 24
    keys = [tuple(k) for k, _ in rows]
    assert keys == sorted(keys)
    # The source maps zero-containing groups to 0.0 (then NaN for display).
    assert any(v[0] == 0.0 for _, v in rows)
    assert all(v[0] >= 0.0 for _, v in rows)


def test_generate_writes_report(tmp_path):
    """generate always writes a report even when the cache is unavailable."""
    from types import SimpleNamespace

    run = tmp_path / "run"
    rights = [RIGHTS] if RIGHTS.exists() else [tmp_path / "none.json"]
    args = SimpleNamespace(run=run, rights=rights, id=sorted(seeded.SEEDS))
    seeded.generate(args)
    report = json.loads((run / "generate-report.json").read_text())
    assert "seeds" in report and "errors" in report
    assert (run / "recipes.json").exists()
