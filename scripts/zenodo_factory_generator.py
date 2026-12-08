"""Reusable automatic recipe generator for the Zenodo task factory.

The factory already *discovers* scientific computations in acquired notebooks
(``zenodo_factory_analysis.inspect_notebook`` emits ``automatic_proposals``: a
template, a metric, a group key and the measured columns, all read statically
from the notebook's abstract syntax tree) and it already *executes* a reviewed
recipe end to end (``zenodo_factory_recipes.synthesize`` builds the gold
program, the independent rational oracle and the packaged datasets, and
``zenodo_task_factory.process_batch`` runs the reference in isolated Docker).

The missing link, and the single objective of this module, is the deterministic
step *between* those two: turning an AST proposal plus a checksum-pinned,
rights-reviewed cached input into a complete, schema-valid factory recipe,
without a human authoring it and without any model inference. That is the
"automatic recipe generator" the mission asks for.

What this module does and does not do:

* It reads a cached phase-2 source record and the acquired notebook bytes,
  re-derives the ``automatic_proposals`` (so it works on sources acquired before
  that field existed), and binds each proposal to a real cached asset by the
  authoritative asset index. The asset supplies the pinned raw-GitHub URL, the
  verified SHA-256, the byte size, the SPDX license, the license URL and the
  attribution. None of these are invented: a proposal with no verified-rights
  cached asset is retained as a flagged, non-executable candidate, never a
  recipe and never dropped.
* It assembles the recipe fields the factory requires (a deterministic ``id``,
  ``slug``, ``title``, ``question``, ``output``, the reviewed ``cells``, the
  notebook SHA-256, the template parameters and a projection ``mapping`` from a
  clean canonical column name to the real header the proposal detected), then
  validates the result with the factory's own ``supported_recipe`` and
  ``require_column_arity`` guards before emitting it. An invalid assembly is
  rejected here, so it never reaches dataset download or Docker.
* It emits a plain ``recipes.json``-format list that the existing
  ``process_batch`` pipeline consumes unchanged. It does not re-implement the
  oracle, the gold program, the evaluator, the deduplicator or the solver.

No network, no Docker, no model inference, no fabricated rights. Pure local
inspection and file writing: an interrupted run loses at most the record being
written.
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

from scripts import zenodo_factory_recipes as recipes
from scripts.zenodo_factory_analysis import inspect_notebook

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_STATE = ROOT / "data/raw/zenodo-task-factory-phase2"

# A short, human-readable phrase for each template, used in the authored title
# and question. The text describes the computation the notebook performs; it is
# not copied verbatim from the source.
TEMPLATE_PHRASE = {
    "summary": "the {metric} of {columns}",
    "describe": "the five-number summary (count, mean, sample standard deviation, "
    "minimum and maximum) of {columns}",
    "correlation": "Pearson's correlation between {col0} and {col1}",
    "regression": "the ordinary-least-squares fit of {col1} against {col0}",
    "paired_error": "the paired error statistics of {col0} against {col1}",
    "integration": "the trapezoidal integral of {col1} over {col0}",
    "binary_metrics": "the binary-classification accuracy of {col1} against {col0}",
}

# Deterministic output filename / slug per template family, kept short and
# collision-resistant via the appended proposal fingerprint.
_SLUG_SAFE = re.compile(r"[^a-z0-9]+")


def _read(path: Path):
    return json.loads(path.read_text())


def _canonical_name(header: str) -> str:
    """A clean lowercase slug for a real CSV header, used as the projected name.

    The projected canonical name is what the recipe's ``columns``/``group`` and
    the oracle operate on; the real header stays recorded as the projection
    mapping's source. A header that slugs to the empty string falls back to a
    positional placeholder supplied by the caller.
    """
    slug = _SLUG_SAFE.sub("_", header.strip().lower()).strip("_")
    return slug


def _slugify(text: str) -> str:
    return _SLUG_SAFE.sub("_", text.strip().lower()).strip("_")


def asset_index(state_root: Path) -> dict[tuple[int, str], dict]:
    """Map (notebook_id, notebook-relative data path) -> cached asset metadata.

    ``phase2-assets.json`` is the authoritative record of inputs the factory has
    already downloaded, checksummed and (where applicable) license-reviewed.
    Only an asset recorded here can back a generated recipe, because only here
    do we have a verified SHA-256 and a real license.
    """
    path = state_root / "phase2-assets.json"
    index: dict[tuple[int, str], dict] = {}
    if not path.exists():
        return index
    for key, meta in _read(path).items():
        nid_text, _, data_path = key.partition(":")
        try:
            nid = int(nid_text)
        except ValueError:
            continue
        index[(nid, data_path)] = meta
    return index


def rights_index(state_root: Path) -> dict[tuple[int, str], dict]:
    """Map (notebook_id, source path) -> reviewed data-rights record.

    ``production-rights.json`` is the authoritative, human-reviewed record of
    which cached inputs may be used and under which license. Each record's
    ``asset`` sub-object carries the pinned URL, verified SHA-256, byte size,
    SPDX license, license URL, attribution and (for non-comma formats) the
    delimiter. A proposal can only become an executable recipe if its input has
    such a reviewed record; anything else is flagged, never guessed.
    """
    index: dict[tuple[int, str], dict] = {}
    path = state_root / "production-rights.json"
    if not path.exists():
        return index
    for rec in _read(path):
        for key_path in {
            rec.get("source_path"),
            rec.get("path"),
        }:
            if key_path:
                index[(rec["notebook_id"], key_path)] = rec
    return index


def load_sources(state_root: Path) -> list[dict]:
    sources = [
        _read(p) for p in sorted((state_root / "sources").glob("*.json"))
    ]
    return sorted(
        (s for s in sources if s.get("state") == "SOURCE_ACQUIRED"),
        key=lambda s: s["id"],
    )


def existing_recipe_ids(reviewed_path: Path) -> set[int]:
    """Notebook IDs that already have a hand-reviewed recipe, to avoid overlap."""
    if not reviewed_path.exists():
        return set()
    reviewed = _read(reviewed_path)
    rows = reviewed if isinstance(reviewed, list) else list(reviewed.values())
    return {r["id"] for r in rows if isinstance(r, dict) and "id" in r}


def proposal_fingerprint(proposal: dict) -> str:
    import hashlib

    payload = json.dumps(
        {
            "template": proposal["template"],
            "metric": proposal.get("metric"),
            "group": sorted(proposal["group"]),
            "columns": proposal["columns"],
            "cell": proposal["cell"],
        },
        sort_keys=True,
    ).encode()
    return hashlib.sha256(payload).hexdigest()[:10]


def _author_text(proposal: dict, canonical: list[str], group_canonical: list[str]):
    template = proposal["template"]
    phrase = TEMPLATE_PHRASE.get(template, "the computed statistic of {columns}")
    columns = ", ".join(canonical)
    filled = phrase.format(
        metric=proposal.get("metric", template),
        columns=columns,
        col0=canonical[0] if canonical else "the first column",
        col1=canonical[1] if len(canonical) > 1 else "the second column",
    )
    group_text = (
        f" grouped by {', '.join(group_canonical)}" if group_canonical else ""
    )
    title = f"Reproduce {filled}{group_text}"
    # Keep the title bounded; the factory stores it in the manifest.
    title = title[0].upper() + title[1:]
    question = (
        f"Reproduce {filled}{group_text}, exactly as the source notebook computes "
        "it from the provided table."
    )
    return title[:160], question


def build_recipe(
    source: dict,
    proposal: dict,
    rights: dict,
) -> dict:
    """Assemble one complete, schema-valid factory recipe from a proposal.

    ``rights`` is the authoritative reviewed data-rights record; its ``asset``
    sub-object supplies the pinned URL, verified SHA-256, byte size, SPDX
    license, license URL and attribution. None of these are invented. The
    projection maps a clean canonical column name to the exact header the
    proposal detected, so the oracle and gold program operate on the canonical
    names while the real table is read faithfully (through the reviewed
    delimiter when the source is not comma-separated).
    """
    asset = rights["asset"]
    headers = [*proposal["group"], *proposal["columns"]]
    # Build canonical names, keeping them distinct even if two headers slug
    # identically or to the empty string.
    mapping: dict[str, str] = {}
    canonical_for: dict[str, str] = {}
    used: set[str] = set()
    for position, header in enumerate(headers):
        base = _canonical_name(header) or f"column_{position}"
        name = base
        suffix = 1
        while name in used:
            suffix += 1
            name = f"{base}_{suffix}"
        used.add(name)
        canonical_for[header] = name
        mapping[name] = header
    group_canonical = [canonical_for[h] for h in proposal["group"]]
    column_canonical = [canonical_for[h] for h in proposal["columns"]]

    title, question = _author_text(proposal, column_canonical, group_canonical)
    fingerprint = proposal_fingerprint(proposal)
    metric = proposal.get("metric", proposal["template"])
    slug = _slugify(f"gen_{metric}_{'_'.join(column_canonical)}_{fingerprint}")[:48]
    output = f"{slug}.json"

    projection: dict = {"mapping": mapping}
    # Carry a reviewed non-comma delimiter / skip so the canonical projection
    # reproduces the real table exactly (the factory's project_csv honours both).
    if asset.get("delimiter") and asset["delimiter"] != ",":
        projection["delimiter"] = asset["delimiter"]
    if asset.get("skip_rows"):
        projection["skip_rows"] = asset["skip_rows"]

    input_item = {
        "url": asset["url"],
        "sha256": asset["sha256"],
        "bytes": asset["bytes"],
        "filename": asset.get("filename") or Path(proposal["data_path"]).name,
        "license": asset["license"],
        "license_url": asset["license_url"],
        "attribution": asset["attribution"],
        "projection": projection,
    }
    if asset.get("git_blob_sha1_computed"):
        input_item["git_blob_sha1_computed"] = asset["git_blob_sha1_computed"]

    recipe = {
        "id": source["id"],
        "notebook_sha256": source["sha256"],
        "cells": sorted(proposal["slice"]),
        "title": title,
        "output": output,
        "inputs": [input_item],
        "slug": slug,
        "template": proposal["template"],
        "group": group_canonical,
        "columns": column_canonical,
        "question": question,
        "oracle_method": (
            "Automatically generated recipe: independent rational moments on the "
            "projected published table; identical to the curator-authored "
            "deterministic templates."
        ),
        "synthesis": "AUTOMATIC_RECIPE_GENERATOR",
        "data_rights": rights.get("data_rights", "UNREVIEWED"),
        "automatic_provenance": {
            "anchor_cell": proposal["cell"],
            "detected_metric": metric,
            "detected_columns": proposal["columns"],
            "detected_group": proposal["group"],
            "notebook_data_path": proposal["data_path"],
            "proposal_fingerprint": fingerprint,
        },
    }
    if proposal["template"] == "summary":
        recipe["metric"] = metric
    return recipe


def generate(
    state_root: Path,
    run_dir: Path,
    *,
    limit: int | None = None,
    only_ids: set[int] | None = None,
    skip_reviewed: bool = True,
) -> dict:
    """Generate recipes for every bindable AST proposal across acquired sources.

    Returns a summary. Writes ``recipes.json`` (executable, factory-format) with
    only the fully bound, schema-valid recipes, and ``candidates.jsonl`` with one
    record per proposal (bound or flagged) for full auditability.
    """
    run_dir.mkdir(parents=True, exist_ok=True)
    rights = rights_index(state_root)
    cached = asset_index(state_root)
    reviewed_ids = (
        existing_recipe_ids(ROOT / "experiments/zenodo_d3_factory/recipes.json")
        if skip_reviewed
        else set()
    )

    seen_content: set[str] = set()
    emitted: list[dict] = []
    audit: list[dict] = []
    reason_counts: dict[str, int] = {}
    template_counts: dict[str, int] = {}
    seen_slug: set[str] = set()
    notebooks_inspected = 0
    proposals_total = 0

    for source in load_sources(state_root):
        if only_ids is not None and source["id"] not in only_ids:
            continue
        if "duplicate_content_of" in source:
            continue
        if source["sha256"] in seen_content:
            continue
        seen_content.add(source["sha256"])
        if skip_reviewed and source["id"] in reviewed_ids:
            # A hand-reviewed recipe already covers this notebook; do not shadow it.
            audit.append(
                {"notebook_id": source["id"], "outcome": "SKIPPED_REVIEWED"}
            )
            reason_counts["SKIPPED_REVIEWED"] = (
                reason_counts.get("SKIPPED_REVIEWED", 0) + 1
            )
            continue
        notebook = (state_root / "notebooks" / f"{source['sha256']}.ipynb")
        if not notebook.exists():
            continue
        try:
            analysis = inspect_notebook(notebook.read_bytes())
        except ValueError:
            continue
        notebooks_inspected += 1
        for proposal in analysis.get("automatic_proposals", []):
            proposals_total += 1
            record = {
                "notebook_id": source["id"],
                "template": proposal["template"],
                "metric": proposal.get("metric"),
                "columns": proposal["columns"],
                "group": proposal["group"],
                "anchor_cell": proposal["cell"],
                "notebook_data_path": proposal["data_path"],
            }
            asset = cached.get((source["id"], proposal["data_path"]))
            rights_rec = rights.get((source["id"], proposal["data_path"]))
            if rights_rec is None or not rights_rec.get("asset"):
                # No reviewed data-rights record: the input bytes may be cached,
                # but using them would require inventing a license. Retain the
                # proposal as a flagged candidate; never guess rights.
                record["outcome"] = (
                    "FLAGGED_RIGHTS_PENDING"
                    if asset is not None
                    else "FLAGGED_DATA_NOT_CACHED"
                )
                audit.append(record)
                reason_counts[record["outcome"]] = (
                    reason_counts.get(record["outcome"], 0) + 1
                )
                continue
            recipe = build_recipe(source, proposal, rights_rec)
            try:
                recipes.supported_recipe(recipe)
            except (ValueError, KeyError, TypeError) as exc:
                record["outcome"] = "REJECTED_UNSUPPORTED"
                record["reason"] = f"{type(exc).__name__}: {exc}"
                audit.append(record)
                reason_counts["REJECTED_UNSUPPORTED"] = (
                    reason_counts.get("REJECTED_UNSUPPORTED", 0) + 1
                )
                continue
            if recipe["slug"] in seen_slug:
                record["outcome"] = "SKIPPED_DUPLICATE_SLUG"
                audit.append(record)
                reason_counts["SKIPPED_DUPLICATE_SLUG"] = (
                    reason_counts.get("SKIPPED_DUPLICATE_SLUG", 0) + 1
                )
                continue
            seen_slug.add(recipe["slug"])
            emitted.append(recipe)
            record["outcome"] = "RECIPE_GENERATED"
            record["task_id"] = recipes.task_identity(recipe)
            audit.append(record)
            reason_counts["RECIPE_GENERATED"] = (
                reason_counts.get("RECIPE_GENERATED", 0) + 1
            )
            template_counts[recipe["template"]] = (
                template_counts.get(recipe["template"], 0) + 1
            )
            if limit and len(emitted) >= limit:
                break
        if limit and len(emitted) >= limit:
            break

    recipes_path = run_dir / "recipes.json"
    recipes_path.write_text(json.dumps(emitted, indent=2) + "\n")
    audit_path = run_dir / "candidates.jsonl"
    with audit_path.open("w") as stream:
        for record in audit:
            stream.write(json.dumps(record) + "\n")

    summary = {
        "state_root": str(state_root),
        "notebooks_inspected": notebooks_inspected,
        "proposals_detected": proposals_total,
        "recipes_generated": len(emitted),
        "outcome_counts": reason_counts,
        "template_counts": template_counts,
        "recipes_path": str(recipes_path),
        "audit_path": str(audit_path),
    }
    (run_dir / "generation-summary.json").write_text(
        json.dumps(summary, indent=2) + "\n"
    )
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--state", type=Path, default=DEFAULT_STATE)
    parser.add_argument(
        "--output",
        type=Path,
        default=ROOT / "experiments/runs/automatic_recipe_generation",
    )
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument(
        "--id",
        type=int,
        action="append",
        help="Restrict generation to these notebook IDs (repeatable).",
    )
    parser.add_argument(
        "--include-reviewed",
        action="store_true",
        help="Also generate for notebooks that already have a hand-reviewed recipe.",
    )
    args = parser.parse_args()
    output = args.output.resolve()
    if ROOT not in output.parents and output != ROOT:
        raise SystemExit("Output directory must be inside this checkout")
    summary = generate(
        args.state,
        output,
        limit=args.limit,
        only_ids=set(args.id) if args.id else None,
        skip_reviewed=not args.include_reviewed,
    )
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
