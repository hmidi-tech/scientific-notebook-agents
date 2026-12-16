"""Build the authoritative accepted-task inventory for the D3-Gym handoff.

This reads the final acceptance ledger (``reports/final-acceptance.json``, the
source of truth produced by ``scripts/zenodo_factory_final.py``) and joins each
``FINAL_ACCEPTED`` task with the committable provenance recorded in its delivery
package's ``candidates.json``. It emits:

* ``reports/zenodo-accepted-tasks.json`` — one rich record per accepted task.
* ``reports/zenodo-accepted-tasks.tsv`` — a compact flat index for analysis.

It never duplicates datasets or gold outputs: it records checksums, filenames,
relative package paths and the gitignored evidence-receipt paths, not their
contents. It never modifies the ledger and runs no model inference.

Usage::

    python -m scripts.zenodo_accepted_inventory
    python -m scripts.zenodo_accepted_inventory --check   # verify, write nothing
"""

from __future__ import annotations

import argparse
import csv
import io
import json
from pathlib import Path

from scripts.zenodo_factory_final import discover_packages

ROOT = Path(__file__).resolve().parent.parent
LEDGER = ROOT / "reports" / "final-acceptance.json"
JSON_OUT = ROOT / "reports" / "zenodo-accepted-tasks.json"
TSV_OUT = ROOT / "reports" / "zenodo-accepted-tasks.tsv"

# Packages whose candidates.json carries the committable provenance, by name.
PACKAGES = discover_packages()


def _package_rel(path: Path) -> str:
    return path.relative_to(ROOT).as_posix()


def _candidate_provenance(
    batch_name: str, task_id: str, packages: dict | None = None
) -> tuple[dict, Path]:
    """Return the committable provenance record for a task from its package."""
    package = (PACKAGES if packages is None else packages)[batch_name]
    candidates = json.loads((package / "candidates.json").read_text())
    if task_id not in candidates:
        raise LookupError(f"{task_id} is not listed in {batch_name}/candidates.json")
    return candidates[task_id], package


def _dataset_summary(prov: dict, source: dict) -> list[dict]:
    out = []
    # Factory-batch schema: source.data[] with filename/sha256/license.
    for item in source.get("data", []) or []:
        out.append(
            {
                "filename": item.get("filename"),
                "sha256": item.get("sha256"),
                "bytes": item.get("bytes"),
                "source_path": item.get("source_path"),
                "data_license": item.get("license"),
                "license_url": item.get("license_url"),
                "attribution": item.get("attribution"),
                "pinned_url": item.get("url"),
            }
        )
    # Pilot schema A: source.original_input_files{} keyed by filename.
    for name, item in (source.get("original_input_files") or {}).items():
        out.append(
            {
                "filename": name,
                "sha256": item.get("sha256"),
                "bytes": item.get("bytes"),
                "source_path": None,
                "data_license": source.get("license_spdx"),
                "license_url": source.get("code_license_url"),
                "attribution": source.get("repository"),
                "pinned_url": item.get("url"),
            }
        )
    # Pilot schema B: prov.files{} with packaged benchmark/datasets/* entries.
    if not out:
        for rel, item in (prov.get("files") or {}).items():
            if not rel.startswith("benchmark/datasets/"):
                continue
            out.append(
                {
                    "filename": rel.split("/")[-1],
                    "sha256": item.get("sha256"),
                    "bytes": item.get("bytes"),
                    "source_path": None,
                    "data_license": source.get("data_license") or source.get("license_spdx"),
                    "license_url": source.get("data_license_url") or source.get("code_license_url"),
                    "attribution": source.get("data_attribution") or source.get("repository"),
                    "pinned_url": None,
                }
            )
    return out


def _normalize_source(source: dict, notebook_sha256: str) -> dict:
    """Return a uniform source view across the factory and pilot candidate schemas."""
    notebook_url = source.get("notebook") or source.get("source_url")
    return {
        "repository_notebook_url": notebook_url,
        "repository": source.get("repository"),
        "commit": source.get("commit"),
        "notebook_path": _source_notebook_path({"notebook": notebook_url}),
        "notebook_sha256": notebook_sha256,
        "article_doi": source.get("article_doi"),
        "repository_doi": source.get("repository_doi"),
        "source_cells": source.get("cells"),
        "code_license": source.get("code_license")
        or (
            {
                "spdx": source.get("license_spdx"),
                "url": source.get("code_license_url"),
                "sha256": source.get("license_sha256"),
            }
            if source.get("license_spdx")
            else None
        ),
    }


def build_inventory(packages: dict | None = None) -> dict:
    """Join ledger ``FINAL_ACCEPTED`` tasks with their committed packages.

    A ledger task whose delivery package is absent from this checkout is not
    silently dropped and does not raise: it is listed under
    ``packages_not_in_checkout`` with its batch and the reason. Its provenance
    cannot be reconstructed from Git, so it is not counted in
    ``accepted_task_count``, which therefore counts *available* accepted
    tasks. A package that exists but does not list the task is reported with
    reason ``TASK_NOT_IN_PACKAGE``. When anything is missing, the ledger's own
    accepted count is emitted as ``ledger_accepted_count`` so that accepted
    status and artifact availability are never conflated. ``packages``
    overrides the discovered packages (used by tests).
    """
    packages = PACKAGES if packages is None else packages
    ledger = json.loads(LEDGER.read_text())
    accepted = [t for t in ledger["tasks"] if t["status"] == "FINAL_ACCEPTED"]

    records = []
    not_in_checkout = []
    for task in accepted:
        task_id = task["task_id"]
        batch_name = task["batch"]
        if batch_name not in packages:
            not_in_checkout.append(
                {
                    "task_id": task_id,
                    "batch": batch_name,
                    "reason": "PACKAGE_NOT_IN_CHECKOUT",
                }
            )
            continue
        try:
            prov, package = _candidate_provenance(batch_name, task_id, packages)
        except LookupError:
            not_in_checkout.append(
                {"task_id": task_id, "batch": batch_name, "reason": "TASK_NOT_IN_PACKAGE"}
            )
            continue
        source = prov.get("source", {})
        gates = task.get("gates", {})
        evaluator = gates.get("evaluator", {})
        solver = gates.get("solver", {})
        task_dir = package / "matched_tasks" / task_id

        records.append(
            {
                "task_id": task_id,
                "notebook_id": task["notebook_id"],
                "batch": batch_name,
                "title": prov.get("title"),
                "domain": task.get("domain"),
                "synthesis": task.get("synthesis"),
                "scientific_relation": prov.get("scientific_relation"),
                "source": _normalize_source(source, task["notebook_sha256"]),
                "datasets": _dataset_summary(prov, source),
                "output": {
                    "filename": prov.get("output"),
                    "output_schema": prov.get("output_schema"),
                    "group_keys_count": len(task.get("group_keys", []) or []),
                    "value_width": task.get("value_width"),
                },
                "paths": {
                    "package": _package_rel(package),
                    "task_instruction": _package_rel(task_dir / "task_instruction.txt"),
                    "datasets_dir": _package_rel(task_dir / "benchmark" / "datasets"),
                    "gold_program": _package_rel(task_dir / "gold_program.py"),
                    "verification": _package_rel(package / "verification" / f"{task_id}.json"),
                    "evidence": _package_rel(package / "evidence" / f"{task_id}.json"),
                },
                "validation": {
                    "provenance_gate": gates.get("provenance"),
                    "reference_gate": gates.get("reference"),
                    "evaluator_gate": evaluator.get("state"),
                    "evaluator_kind": evaluator.get("kind"),
                    "evaluator_controls": evaluator.get("controls"),
                    "evaluator_receipt": evaluator.get("receipt"),
                    "solver_state": solver.get("state"),
                    "solver_attempts": solver.get("attempts"),
                    "isolation_verified": solver.get("isolation_verified"),
                    "solver_receipt": solver.get("receipt"),
                    "oracle_fingerprint": task.get("oracle_fingerprint"),
                    "semantic_fingerprint": task.get("semantic_fingerprint"),
                },
                "dedup": task.get("dedup"),
                "acceptance_status": task["status"],
                "training_permission_status": task["training_permission_status"],
            }
        )

    records.sort(key=lambda r: (r["batch"], r["task_id"]))
    not_in_checkout.sort(key=lambda r: (r["batch"], r["task_id"]))
    inventory = {
        "generated_from": "reports/final-acceptance.json",
        "source_of_truth": "scripts/zenodo_factory_final.py",
        "accepted_task_count": len(records),
        "note": (
            "Checksums and relative paths only; datasets and gold outputs are not "
            "duplicated here. Evaluator/solver receipts under experiments/runs/ are "
            "gitignored local evidence; see docs/ZENODO_D3GYM_HANDOFF.md for how to "
            "reconstruct or import them."
        ),
        "summary": json.loads(LEDGER.read_text())["summary"],
        "tasks": records,
    }
    # Only emitted when non-empty, so a complete checkout reproduces the
    # committed inventory byte for byte.
    if not_in_checkout:
        inventory["ledger_accepted_count"] = len(accepted)
        inventory["packages_not_in_checkout"] = not_in_checkout
    return inventory


def _source_notebook_path(source: dict) -> str | None:
    url = source.get("notebook") or ""
    # raw.githubusercontent.com/<owner>/<repo>/<commit>/<path>
    parts = url.split("/")
    if len(parts) > 6:
        return "/".join(parts[6:])
    return None


def to_tsv(inventory: dict) -> str:
    buf = io.StringIO()
    cols = [
        "task_id",
        "notebook_id",
        "batch",
        "domain",
        "synthesis",
        "title",
        "repository_notebook_url",
        "commit",
        "article_doi",
        "notebook_sha256",
        "dataset_count",
        "output_filename",
        "evaluator_kind",
        "evaluator_controls",
        "solver_state",
        "isolation_verified",
        "acceptance_status",
        "training_permission_status",
    ]
    w = csv.writer(buf, delimiter="\t", lineterminator="\n")
    w.writerow(cols)
    for r in inventory["tasks"]:
        w.writerow(
            [
                r["task_id"],
                r["notebook_id"],
                r["batch"],
                r["domain"],
                r["synthesis"],
                (r["title"] or "").replace("\t", " "),
                r["source"]["repository_notebook_url"],
                r["source"]["commit"],
                r["source"]["article_doi"],
                r["source"]["notebook_sha256"],
                len(r["datasets"]),
                r["output"]["filename"],
                r["validation"]["evaluator_kind"],
                r["validation"]["evaluator_controls"],
                r["validation"]["solver_state"],
                r["validation"]["isolation_verified"],
                r["acceptance_status"],
                r["training_permission_status"],
            ]
        )
    return buf.getvalue()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check",
        action="store_true",
        help="Build and validate in memory; write nothing.",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Fail if any ledger-accepted task has no package in this checkout.",
    )
    args = parser.parse_args()

    inventory = build_inventory()
    missing = inventory.get("packages_not_in_checkout", [])
    if missing:
        print(
            f"WARNING: {len(missing)} ledger FINAL_ACCEPTED task(s) have no package "
            "in this checkout: " + ", ".join(f"{m['batch']}/{m['task_id']}" for m in missing)
        )
        if args.strict:
            raise SystemExit(1)

    ids = [r["task_id"] for r in inventory["tasks"]]
    assert len(ids) == len(set(ids)), "Duplicate accepted task id in inventory"
    expected = json.loads(LEDGER.read_text())["summary"]["final_accepted"]
    assert len(ids) + len(missing) == expected, (
        f"Inventory has {len(ids)} tasks plus {len(missing)} without a package, "
        f"but ledger reports {expected} accepted"
    )

    if args.check:
        print(f"OK: inventory reconstructs {len(ids)} accepted tasks (write skipped)")
        return

    JSON_OUT.write_text(json.dumps(inventory, indent=2) + "\n")
    TSV_OUT.write_text(to_tsv(inventory))
    print(f"Wrote {JSON_OUT.relative_to(ROOT)} ({len(ids)} accepted tasks)")
    print(f"Wrote {TSV_OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
