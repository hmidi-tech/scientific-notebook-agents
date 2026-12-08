"""Checksum-pinned manifest of the trusted evaluation evidence for accepted tasks.

The Stage G (evaluator-control) and Stage H (blinded-solver) receipts that
substantiate acceptance live under ``experiments/runs/``, which is gitignored:
the solver run directories alone hold tens of thousands of files (full isolated
workspaces and trajectories) and must not be pushed to GitHub. This tool records,
for every FINAL_ACCEPTED task, the exact receipt path, size and SHA-256 so the
evidence can be transferred through an approved institutional sharing mechanism
and verified byte-for-byte after import.

It only reads files and computes checksums. It transfers nothing and uploads
nothing. A receipt that is absent locally is reported as ``MISSING`` with its
expected path, never fabricated.

Emits ``reports/zenodo-evidence-manifest.json``.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LEDGER = ROOT / "reports" / "final-acceptance.json"
OUT = ROOT / "reports" / "zenodo-evidence-manifest.json"


def _file_record(rel_path: str) -> dict:
    path = ROOT / rel_path
    if not path.is_file():
        return {"path": rel_path, "status": "MISSING"}
    data = path.read_bytes()
    return {
        "path": rel_path,
        "status": "PRESENT",
        "bytes": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
    }


def build() -> dict:
    ledger = json.loads(LEDGER.read_text())
    accepted = [t for t in ledger["tasks"] if t["status"] == "FINAL_ACCEPTED"]

    records = []
    present = missing = 0
    for task in accepted:
        gates = task["gates"]
        ev = gates.get("evaluator", {}).get("receipt")
        sv = gates.get("solver", {}).get("receipt")
        entry = {"task_id": task["task_id"], "batch": task["batch"], "receipts": {}}
        for kind, rel in (("evaluator_controls", ev), ("solver_state", sv)):
            if not rel:
                continue
            rec = _file_record(rel)
            entry["receipts"][kind] = rec
            if rec["status"] == "PRESENT":
                present += 1
            else:
                missing += 1
        records.append(entry)

    run_roots = sorted(
        {
            rel.split("/")[2]
            for task in accepted
            for rel in (
                task["gates"].get("evaluator", {}).get("receipt"),
                task["gates"].get("solver", {}).get("receipt"),
            )
            if rel
            and rel.startswith("experiments/runs/")
            and len(rel.split("/")) > 2
        }
    )

    return {
        "generated_from": "reports/final-acceptance.json",
        "gitignored_root": "experiments/runs/",
        "accepted_task_count": len(records),
        "receipts_present": present,
        "receipts_missing": missing,
        "run_roots": run_roots,
        "note": (
            "These receipts are trusted RESEARCH evidence (Stage G evaluator "
            "controls, Stage H blinded-solver state and isolation proofs). They "
            "are NOT agent-visible and are NOT committed to Git (experiments/runs/ "
            "is gitignored and includes full solver workspaces). Transfer them to "
            "collaborators only through an approved institutional mechanism, then "
            "verify each SHA-256 below. See docs/ZENODO_D3GYM_HANDOFF.md, section "
            "'Trusted evaluation evidence (restricted transfer)'."
        ),
        "tasks": sorted(records, key=lambda r: (r["batch"], r["task_id"])),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Validate; write nothing.")
    args = parser.parse_args()

    manifest = build()
    if args.check:
        print(
            f"OK: {manifest['receipts_present']} receipts present, "
            f"{manifest['receipts_missing']} missing across "
            f"{manifest['accepted_task_count']} accepted tasks"
        )
        return

    OUT.write_text(json.dumps(manifest, indent=2) + "\n")
    print(f"Wrote {OUT.relative_to(ROOT)}")
    print(
        f"  receipts_present={manifest['receipts_present']} "
        f"receipts_missing={manifest['receipts_missing']} "
        f"run_roots={len(manifest['run_roots'])}"
    )


if __name__ == "__main__":
    main()
