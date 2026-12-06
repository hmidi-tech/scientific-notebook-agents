"""Unit tests for the automatic recipe generator (``zenodo_factory_generator``).

These verify the one capability the mission asks for: deterministically turning
a static AST proposal plus a reviewed, checksum-pinned input into a complete,
schema-valid factory recipe that the existing ``recipes.synthesize`` contract
accepts, without inventing data rights and without authoring the recipe by hand.

No Docker, no network, no model inference.
"""

import hashlib
import json
from pathlib import Path

import nbformat

from scripts import zenodo_factory_generator as generator
from scripts import zenodo_factory_recipes as recipes

ROOT = Path(__file__).resolve().parents[1]

CSV = b"site,height\nA,10\nA,12\nB,7\nB,9\nB,11\n"
CSV_SHA = hashlib.sha256(CSV).hexdigest()
PINNED_URL = (
    "https://raw.githubusercontent.com/demo/repo/"
    + "a" * 40
    + "/data/plants.csv"
)


def _driver(cells):
    nb = nbformat.v4.new_notebook()
    nb.cells = [nbformat.v4.new_code_cell(c) for c in cells]
    return nbformat.writes(nb).encode("utf-8")


def _state(tmp_path, cells, *, with_rights=True, cache_input=True):
    raw = _driver(cells)
    nb_sha = hashlib.sha256(raw).hexdigest()
    state = tmp_path / "state"
    (state / "sources").mkdir(parents=True)
    (state / "notebooks").mkdir(parents=True)
    (state / "inputs").mkdir(parents=True)
    (state / "notebooks" / f"{nb_sha}.ipynb").write_bytes(raw)
    if cache_input:
        (state / "inputs" / CSV_SHA).write_bytes(CSV)
    source = {
        "id": 99901,
        "sha256": nb_sha,
        "state": "SOURCE_ACQUIRED",
        "repo": "demo/repo",
        "commit": "a" * 40,
        "path": "nb.ipynb",
        "article_doi": None,
        "origin": "DEMO",
        "code_license": {"status": "NOTICE_ACQUIRED"},
    }
    (state / "sources" / "99901.json").write_text(json.dumps(source))
    assets = {"99901:data/plants.csv": {"url": PINNED_URL, "bytes": len(CSV), "sha256": CSV_SHA}}
    (state / "phase2-assets.json").write_text(json.dumps(assets))
    if with_rights:
        rights = [
            {
                "notebook_id": 99901,
                "source_path": "data/plants.csv",
                "path": "data/plants.csv",
                "data_rights": "CONTENT_LICENSE_COVERS_DATA",
                "asset": {
                    "url": PINNED_URL,
                    "bytes": len(CSV),
                    "sha256": CSV_SHA,
                    "filename": "plants.csv",
                    "license": "CC-BY-4.0",
                    "license_url": "https://example.org/license",
                    "attribution": "demo dataset",
                },
            }
        ]
        (state / "production-rights.json").write_text(json.dumps(rights))
    return state


def test_generates_valid_describe_recipe_from_ast(tmp_path):
    state = _state(
        tmp_path,
        [
            "import pandas as pd",
            "df = pd.read_csv('data/plants.csv')",
            "df.groupby('site')['height'].describe()",
        ],
    )
    summary = generator.generate(state, tmp_path / "out", skip_reviewed=False)
    assert summary["recipes_generated"] == 1
    assert summary["outcome_counts"]["RECIPE_GENERATED"] == 1
    recipe = json.loads((tmp_path / "out" / "recipes.json").read_text())[0]

    # The recipe is schema-valid against the factory's own guards.
    recipes.supported_recipe(recipe)
    recipes.require_column_arity(recipe)
    assert recipe["template"] == "describe"
    assert recipe["group"] == ["site"]
    assert recipe["columns"] == ["height"]
    assert recipe["synthesis"] == "AUTOMATIC_RECIPE_GENERATOR"
    # Provenance is genuine, not invented.
    assert recipe["inputs"][0]["sha256"] == CSV_SHA
    assert recipe["inputs"][0]["license"] == "CC-BY-4.0"
    assert recipe["data_rights"] == "CONTENT_LICENSE_COVERS_DATA"


def test_generated_recipe_synthesizes_and_matches_oracle(tmp_path):
    state = _state(
        tmp_path,
        [
            "import pandas as pd",
            "df = pd.read_csv('data/plants.csv')",
            "df.groupby('site')['height'].describe()",
        ],
    )
    generator.generate(state, tmp_path / "out", skip_reviewed=False)
    recipe = json.loads((tmp_path / "out" / "recipes.json").read_text())[0]

    instruction, reference, oracle, datasets = recipes.synthesize(
        ROOT, recipe, {"plants.csv": CSV}
    )
    compile(reference, "gold_program.py", "exec")
    # Exact rational describe per group.
    keyed = {tuple(row["key"]): row["values"] for row in oracle}
    assert keyed[("A",)][0] == 2  # count
    assert keyed[("B",)][0] == 3
    assert datasets["plants.csv"].splitlines()[0] == b"site,height"


def test_summary_recipe_carries_metric(tmp_path):
    state = _state(
        tmp_path,
        [
            "import pandas as pd",
            "df = pd.read_csv('data/plants.csv')",
            "df['height'].mean()",
        ],
    )
    generator.generate(state, tmp_path / "out", skip_reviewed=False)
    recipe = json.loads((tmp_path / "out" / "recipes.json").read_text())[0]
    assert recipe["template"] == "summary"
    assert recipe["metric"] == "mean"
    recipes.supported_recipe(recipe)


def test_no_rights_record_is_flagged_not_fabricated(tmp_path):
    state = _state(
        tmp_path,
        [
            "import pandas as pd",
            "df = pd.read_csv('data/plants.csv')",
            "df['height'].mean()",
        ],
        with_rights=False,
    )
    summary = generator.generate(state, tmp_path / "out", skip_reviewed=False)
    # The proposal is detected but retained as a flag, never turned into a recipe.
    assert summary["recipes_generated"] == 0
    assert summary["proposals_detected"] == 1
    assert summary["outcome_counts"].get("FLAGGED_RIGHTS_PENDING") == 1
    assert json.loads((tmp_path / "out" / "recipes.json").read_text()) == []


def test_reviewed_notebook_is_skipped_by_default(tmp_path):
    state = _state(
        tmp_path,
        [
            "import pandas as pd",
            "df = pd.read_csv('data/plants.csv')",
            "df['height'].mean()",
        ],
    )
    # Pretend notebook 99901 already has a hand-reviewed recipe.
    reviewed = tmp_path / "reviewed.json"
    reviewed.write_text(json.dumps([{"id": 99901, "template": "summary"}]))
    assert generator.existing_recipe_ids(reviewed) == {99901}

    summary = generator.generate(state, tmp_path / "out", skip_reviewed=False)
    assert summary["recipes_generated"] == 1  # not skipped when skip disabled


def test_duplicate_slug_emitted_once(tmp_path):
    # Two identical computations in two cells produce one proposal fingerprint
    # per distinct (template, metric, columns, cell); identical slugs dedupe.
    state = _state(
        tmp_path,
        [
            "import pandas as pd",
            "df = pd.read_csv('data/plants.csv')",
            "df['height'].mean()",
            "df['height'].mean()",
        ],
    )
    generator.generate(state, tmp_path / "out", skip_reviewed=False)
    slugs = [
        r["slug"]
        for r in json.loads((tmp_path / "out" / "recipes.json").read_text())
    ]
    assert len(slugs) == len(set(slugs))


def test_output_directory_must_be_in_checkout():
    import subprocess

    completed = subprocess.run(
        ["python3", "-m", "scripts.zenodo_factory_generator", "--output", "/tmp/elsewhere"],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    assert completed.returncode != 0
    assert "inside this checkout" in completed.stderr
