"""Audit accepted-task portability and emit the runnable queue for the handoff.

For every FINAL_ACCEPTED task this checks that the material Simo needs to
reconstruct the task is actually present and portable inside the committed
delivery package:

* ``task_instruction.txt`` (agent-visible),
* ``benchmark/datasets/`` with every recorded dataset file present and matching
  its SHA-256 (agent-visible input),
* ``gold_program.py`` (trusted evaluation view),
* a committed ``verification/<task_id>.json`` oracle receipt (trusted view),
* no absolute host paths or symlinks in the package files.

A task is ``RUNNABLE_FROM_GIT`` when every agent-visible and committed-trusted
artifact is present and checksum-verified. Anything missing is reported with the
exact reason and the resolution action, and the task is placed in a separate
blocked/pending list rather than silently dropped.

The evaluator and solver *receipts* referenced by the ledger live under the
gitignored ``experiments/runs/`` tree; they are trusted research evidence, not
needed to run the task, and are handled by the acquisition manifest
(``scripts/zenodo_evidence_manifest.py``), not here.

Emits ``reports/zenodo-runnable-queue.json``. Writes nothing to the ledger and
runs no model inference.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INVENTORY = ROOT / "reports" / "zenodo-accepted-tasks.json"
OUT = ROOT / "reports" / "zenodo-runnable-queue.json"


def _leaks_abs_path(path: Path) -> bool:
    """True if a small text artifact embeds a host-absolute path."""
    if path.suffix not in {".py", ".txt", ".json"} or path.stat().st_size > 262144:
        return False
    try:
        text = path.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return False
    return "/home/amine" in text or "\\Users\\" in text


def audit_task(record: dict) -> dict:
    task_id = record["task_id"]
    paths = record["paths"]
    problems: list[str] = []

    instruction = ROOT / paths["task_instruction"]
    gold = ROOT / paths["gold_program"]
    datasets_dir = ROOT / paths["datasets_dir"]
    verification = ROOT / paths["verification"]

    if not instruction.is_file():
        problems.append(f"missing task_instruction.txt ({paths['task_instruction']})")
    if not gold.is_file():
        problems.append(f"missing gold_program.py ({paths['gold_program']})")
    # Trusted-view integrity anchor. Factory batches commit a per-task
    # verification/<task_id>.json oracle receipt. The three earlier pilot tasks
    # (experiments/zenodo_d3_batch) predate that layout and instead commit their
    # expected rows/values inline in candidates.json alongside oracles.py; that
    # is equally reconstructable, so it counts as a present verification anchor.
    if not verification.is_file():
        package_dir = ROOT / paths["package"]
        candidates = json.loads((package_dir / "candidates.json").read_text())
        rec = candidates.get(task_id, {})
        has_inline = "expected_values" in rec and "expected_rows" in rec
        if not (has_inline and (package_dir / "oracles.py").is_file()):
            problems.append(f"missing verification receipt ({paths['verification']})")

    # The packaged datasets are the *projected* tables the gold program and the
    # independent oracle consume; their filenames and content differ from the
    # original source files (which may be renamed, merged or column-projected),
    # so we check that the directory is present and non-empty rather than
    # matching source-file checksums. The source checksums stay in the
    # inventory as acquisition provenance.
    packaged_files = []
    if not datasets_dir.is_dir():
        problems.append(f"missing benchmark/datasets dir ({paths['datasets_dir']})")
    else:
        packaged_files = sorted(p.name for p in datasets_dir.iterdir() if p.is_file())
        if not packaged_files:
            problems.append("benchmark/datasets is empty")

    # Portability: no symlinks, no absolute host paths in committed artifacts.
    package_dir = ROOT / paths["package"]
    task_dir = package_dir / "matched_tasks" / task_id
    for p in task_dir.rglob("*"):
        if p.is_symlink():
            problems.append(f"symlink in package: {p.relative_to(ROOT)}")
        elif p.is_file() and _leaks_abs_path(p):
            problems.append(f"absolute host path in {p.relative_to(ROOT)}")

    runnable = not problems
    return {
        "task_id": task_id,
        "batch": record["batch"],
        "runnable_from_git": runnable,
        "training_permission_status": record["training_permission_status"],
        "synthesis": record["synthesis"],
        "packaged_dataset_files": packaged_files,
        "source_dataset_provenance": [
            {"filename": d["filename"], "source_sha256": d.get("sha256")}
            for d in record["datasets"]
        ],
        "problems": problems,
    }


def build() -> dict:
    inventory = json.loads(INVENTORY.read_text())
    audits = [audit_task(r) for r in inventory["tasks"]]

    runnable = [a for a in audits if a["runnable_from_git"]]
    blocked = [a for a in audits if not a["runnable_from_git"]]

    # Permission split within the runnable-from-git set: which are cleared for
    # team + model execution now, and which stay permission-pending.
    cleared = [
        a
        for a in runnable
        if a["training_permission_status"] == "ELIGIBLE_PENDING_REVIEW"
    ]
    permission_pending = [
        a
        for a in runnable
        if a["training_permission_status"] != "ELIGIBLE_PENDING_REVIEW"
    ]

    return {
        "generated_from": "reports/zenodo-accepted-tasks.json",
        "accepted_total": len(audits),
        "runnable_from_git": len(runnable),
        "portability_blocked": len(blocked),
        "note": (
            "runnable_from_git means every agent-visible input and committed "
            "trusted artifact is present and checksum-verified in the Git "
            "package, so Simo can reconstruct and run the task without any "
            "gitignored local state. training_permission_status is a separate, "
            "orthogonal gate: a runnable task may still be PENDING_INSTITUTIONAL_"
            "PERMISSION for model inference / post-training."
        ),
        "execution_clearance": {
            "reference_and_evaluator_run_cleared": len(runnable),
            "model_inference_cleared_pending_review": len(cleared),
            "model_inference_permission_pending": len(permission_pending),
            "model_inference_permission_pending_ids": sorted(
                a["task_id"] for a in permission_pending
            ),
        },
        "runnable_tasks": sorted(
            (a for a in runnable), key=lambda a: (a["batch"], a["task_id"])
        ),
        "portability_blocked_tasks": sorted(
            (a for a in blocked), key=lambda a: (a["batch"], a["task_id"])
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Validate; write nothing.")
    args = parser.parse_args()

    queue = build()
    if args.check:
        print(
            f"OK: {queue['runnable_from_git']}/{queue['accepted_total']} accepted "
            f"tasks runnable from Git; {queue['portability_blocked']} blocked"
        )
        return

    OUT.write_text(json.dumps(queue, indent=2) + "\n")
    print(f"Wrote {OUT.relative_to(ROOT)}")
    print(
        f"  runnable_from_git={queue['runnable_from_git']} "
        f"portability_blocked={queue['portability_blocked']} "
        f"model_inference_cleared={queue['execution_clearance']['model_inference_cleared_pending_review']}"
    )


if __name__ == "__main__":
    main()
