"""End-to-end empirical demonstration of the automatic recipe generator.

This proves the generator (``zenodo_factory_generator``) produces recipes that
the *existing, unmodified* factory reference pipeline executes and validates in
isolated Docker against the independent rational oracle, using genuine
rights-cleared published data.

Why a dedicated demonstration source is needed, honestly stated. The factory's
static AST proposal detector (``zenodo_factory_analysis.proposal``) is
deliberately conservative: it only emits a computation when the measured column
is named unambiguously in the notebook (``df['col'].mean()``-style). Across all
237 acquired phase-2 notebooks it currently binds zero such computations,
because the real notebooks compute via ``np.loadtxt``/``np.mean``/chained
``groupby`` forms whose measured column cannot be identified without guessing,
and guessing is forbidden (no fabricated science). That is a true empirical
finding and the reason every prior batch recipe was hand-authored.

To demonstrate the generator end to end against a real reference run without
fabricating notebook provenance, this script pairs genuine, rights-cleared
CC-BY-4.0 published data (``demotu/bmc`` ``3dPendulum.txt``, notebook 22662,
already acquired, checksum-pinned and reviewed in the production rights ledger)
with a small, explicitly ``GENERATOR_DEMONSTRATION``-labelled driver notebook
that faithfully computes a column statistic over that data in the exact
unambiguous form the detector supports. The generator then produces the recipe
automatically; the recipe is synthesized and executed by the unchanged factory
pipeline. The resulting task is a labelled generator demonstration, not a
FINAL_ACCEPTED scientific task, and is written to a private run directory.

No model inference. One real Docker reference run (two executions) over a tiny
local file. Network is disabled inside the container.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import nbformat

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts import zenodo_factory_generator as generator  # noqa: E402
from scripts import zenodo_task_factory as factory  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
PHASE2 = ROOT / "data/raw/zenodo-task-factory-phase2"
DEMO_NOTEBOOK_ID = 922662  # 9-prefixed: a demonstration id, not the real 22662


def rights_record(state_root: Path, notebook_id: int, filename: str) -> dict:
    for rec in json.loads((state_root / "production-rights.json").read_text()):
        if rec["notebook_id"] == notebook_id and rec["asset"]["filename"] == filename:
            return rec
    raise SystemExit(f"No reviewed rights record for {notebook_id}/{filename}")


def driver_notebook(data_path: str, column: str) -> bytes:
    """A faithful, minimal notebook computing a describe over one real column.

    It is labelled a generator demonstration in its first markdown cell. The
    computation is expressed in the exact unambiguous form the AST detector
    supports, over the genuine published column name.
    """
    notebook = nbformat.v4.new_notebook()
    notebook.cells = [
        nbformat.v4.new_markdown_cell(
            "# GENERATOR_DEMONSTRATION\n"
            "Faithful column statistic over genuine CC-BY-4.0 published data, "
            "used only to exercise the automatic recipe generator end to end."
        ),
        nbformat.v4.new_code_cell("import pandas as pd"),
        nbformat.v4.new_code_cell(f"df = pd.read_csv({data_path!r})"),
        nbformat.v4.new_code_cell(f"df[{column!r}].describe()"),
    ]
    return nbformat.writes(notebook).encode("utf-8")


def build_demo_state(run_dir: Path) -> tuple[Path, dict]:
    """Create a private phase-2-shaped state binding the real data to a driver."""
    rec = rights_record(PHASE2, 22662, "3dPendulum.txt")
    asset = rec["asset"]
    # The genuine data bytes, verified against the reviewed checksum.
    data = (PHASE2 / "inputs" / asset["sha256"]).read_bytes()
    if hashlib.sha256(data).hexdigest() != asset["sha256"]:
        raise SystemExit("Cached demonstration input differs from the reviewed checksum")

    data_path = "data/3dPendulum.csv"  # .csv triggers the detector's read_csv binding
    column = "m1_Y (m)"  # a real named column in the published header
    notebook = driver_notebook(data_path, column)
    nb_sha = hashlib.sha256(notebook).hexdigest()

    state = run_dir / "state"
    (state / "sources").mkdir(parents=True, exist_ok=True)
    (state / "notebooks").mkdir(parents=True, exist_ok=True)
    (state / "inputs").mkdir(parents=True, exist_ok=True)
    (state / "notebooks" / f"{nb_sha}.ipynb").write_bytes(notebook)
    (state / "inputs" / asset["sha256"]).write_bytes(data)

    source = {
        "id": DEMO_NOTEBOOK_ID,
        "sha256": nb_sha,
        "state": "SOURCE_ACQUIRED",
        "repo": "demotu/bmc",
        "commit": asset["url"].split("/")[5],
        "path": "demonstration/driver.ipynb",
        "article_doi": None,
        "origin": "GENERATOR_DEMONSTRATION",
        "source_url": asset["url"],
        "analysis": generator.inspect_notebook(notebook),
        "code_license": {
            "status": "NOTICE_ACQUIRED",
            "archived_spdx": "CC-BY-4.0",
            "url": asset["license_url"],
            "sha256": asset["sha256"],
        },
    }
    (state / "sources" / f"{DEMO_NOTEBOOK_ID}.json").write_text(json.dumps(source))

    # Rebind the reviewed rights record to the demonstration notebook id and the
    # driver's declared data path, preserving the genuine asset provenance.
    demo_rights = {
        **rec,
        "notebook_id": DEMO_NOTEBOOK_ID,
        "path": data_path,
        "source_path": data_path,
    }
    (state / "production-rights.json").write_text(json.dumps([demo_rights]))
    return state, source


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output",
        type=Path,
        default=ROOT / "experiments/runs/automatic_recipe_generation/demo",
    )
    parser.add_argument("--execution-seconds", type=int, default=20)
    args = parser.parse_args()
    run_dir = args.output.resolve()
    if ROOT not in run_dir.parents:
        raise SystemExit("Demonstration output must be inside this checkout")
    run_dir.mkdir(parents=True, exist_ok=True)

    state, source = build_demo_state(run_dir)

    # 1. Generate the recipe automatically from the driver notebook's AST.
    gen_summary = generator.generate(state, run_dir / "generation", skip_reviewed=False)
    recipes_out = json.loads((run_dir / "generation" / "recipes.json").read_text())
    if not recipes_out:
        raise SystemExit(
            "Generator produced no recipe; the demonstration cannot proceed. "
            f"Summary: {json.dumps(gen_summary)}"
        )
    recipe = recipes_out[0]

    # 2. Run the generated recipe through the UNCHANGED factory reference
    #    pipeline (prepare_task + process_task => Docker reference + oracle).
    args_ns = SimpleNamespace(
        attempts=1,
        retry_failed=False,
        cached_only=True,
        execution_seconds=args.execution_seconds,
        auto_repair=False,
    )
    receipt = factory.process_task(source, recipe, state, args_ns)

    result = {
        "label": "GENERATOR_DEMONSTRATION",
        "data_provenance": {
            "notebook_id": 22662,
            "input": recipe["inputs"][0]["url"],
            "sha256": recipe["inputs"][0]["sha256"],
            "license": recipe["inputs"][0]["license"],
            "attribution": recipe["inputs"][0]["attribution"],
        },
        "generation_summary": gen_summary,
        "generated_recipe": recipe,
        "reference_state": receipt.get("state"),
        "reference_reason": receipt.get("reason"),
        "task_id": receipt.get("task_id"),
    }
    (run_dir / "demonstration.json").write_text(json.dumps(result, indent=2) + "\n")
    print(
        json.dumps(
            {
                "generated_recipe_slug": recipe["slug"],
                "reference_state": receipt.get("state"),
                "reference_reason": receipt.get("reason"),
                "task_id": receipt.get("task_id"),
                "demonstration_record": str(run_dir / "demonstration.json"),
            },
            indent=2,
        )
    )
    return 0 if receipt.get("state") == "REFERENCE_VALIDATED" else 1


if __name__ == "__main__":
    raise SystemExit(main())
