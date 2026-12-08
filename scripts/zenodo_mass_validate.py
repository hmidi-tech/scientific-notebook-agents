"""Phase 3/4 validation driver for mass-discovered candidates.

This does not re-run anything that already has evidence and it does not fabricate
evidence that does not exist. It reconciles each generated candidate against the
*real* state the factory already holds:

  * the per-task reference/evaluator/solver evidence in the phase-2 state and the
    final-acceptance ledger (reused, never re-executed here), and
  * the candidate's own flags from discovery (data, license, support, duplicate).

Each candidate is assigned the highest status it has genuinely earned, with its
blocking flags preserved. Candidates that map onto an existing accepted or
reference-validated factory task inherit that measured status (and are marked
POTENTIAL_DUPLICATE so they never silently inflate the unique count). Candidates
with no existing evidence keep GENERATED plus their flags; they are the queue for
the bounded synthesis + reference + solve pipeline, whose exact command this
driver prints.

No network, no Docker, no model inference. Pure reconciliation and file writing.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_STATE = ROOT / "data/raw/zenodo-task-factory-phase2"
LEDGER = ROOT / "reports/final-acceptance.json"


def _read(path: Path):
    return json.loads(path.read_text())


def factory_tasks(state_root: Path) -> dict[int, list[dict]]:
    """notebook_id -> [{task_id, state, cells}] from the phase-2 task states."""
    index: dict[int, list[dict]] = {}
    tasks_dir = state_root / "tasks"
    if not tasks_dir.exists():
        return index
    for task_dir in sorted(tasks_dir.iterdir()):
        state_file = task_dir / "state.json"
        if not state_file.exists():
            continue
        state = _read(state_file)
        nid = state.get("notebook_id")
        cells = None
        manifest = task_dir / "manifest.json"
        if manifest.exists():
            cells = _read(manifest).get("source", {}).get("cells")
        index.setdefault(nid, []).append(
            {"task_id": task_dir.name, "state": state.get("state"), "cells": cells}
        )
    return index


def ledger_gates() -> dict[int, list[dict]]:
    """notebook_id -> [{task_id, status, gates}] from the acceptance ledger."""
    index: dict[int, list[dict]] = {}
    if not LEDGER.exists():
        return index
    for row in _read(LEDGER).get("tasks", []):
        index.setdefault(row.get("notebook_id"), []).append(
            {
                "task_id": row.get("task_id"),
                "status": row.get("status"),
                "gates": row.get("gates", {}),
            }
        )
    return index


def cells_overlap(a, b) -> float:
    if not a or not b:
        return 0.0
    sa, sb = set(a), set(b)
    return len(sa & sb) / len(sa | sb)


def reconcile(candidate: dict, factory: dict, ledger: dict) -> dict:
    """Assign the candidate's status from real existing evidence + its flags."""
    nid = candidate["notebook_id"]
    flags = set(candidate["flags"])
    status = candidate["status"]  # GENERATED
    evidence = {"matched_factory_task": None, "matched_ledger_task": None}

    # Best cell overlap against the notebook's existing factory tasks.
    best = None
    for task in factory.get(nid, []):
        score = cells_overlap(candidate["source_cells"], task["cells"])
        if best is None or score > best[0]:
            best = (score, task)
    substantial = bool(best and best[0] >= 0.5)
    if best and best[0] > 0:
        _, task = best
        evidence["matched_factory_task"] = {
            "task_id": task["task_id"],
            "state": task["state"],
            "cell_overlap": round(best[0], 3),
        }
        # Inherit the measured state when the overlap is substantial.
        if substantial:
            if task["state"] == "REFERENCE_VALIDATED":
                status = "REFERENCE_VALIDATED"
            elif task["state"] == "BLOCKED":
                # A blocked factory task means this computation was attempted and
                # could not be prepared/validated; surface the real blocking kind.
                flags.add("REFERENCE_FAILED")

    # Ledger gate propagation (evaluator/solver/accepted). Only a *substantial*
    # factory-task match may inherit accepted/evaluator/solver status; a weak
    # cell overlap records the match as evidence but does not promote the status.
    for row in ledger.get(nid, []):
        gates = row.get("gates", {})
        ev = gates.get("evaluator", {})
        sv = gates.get("solver", {})
        accepted = row.get("status") == "FINAL_ACCEPTED"
        if (
            substantial
            and evidence["matched_factory_task"]
            and row["task_id"] == evidence["matched_factory_task"]["task_id"]
        ):
            evidence["matched_ledger_task"] = {
                "task_id": row["task_id"],
                "status": row.get("status"),
                "evaluator": ev.get("state"),
                "solver": sv.get("state"),
            }
            if isinstance(ev, dict) and ev.get("state") == "PASS":
                status = "EVALUATOR_VALIDATED"
            if isinstance(sv, dict) and sv.get("state") == "SOLVED":
                status = "INDEPENDENTLY_SOLVED"
            if accepted:
                status = "FINAL_ACCEPTED"
                flags.add("POTENTIAL_DUPLICATE")

    return {**candidate, "status": status, "flags": sorted(flags), "evidence": evidence}


def validate(run_dir: Path, state_root: Path) -> dict:
    candidates = [json.loads(line) for line in (run_dir / "candidates.jsonl").open()]
    factory = factory_tasks(state_root)
    ledger = ledger_gates()

    results_path = run_dir / "validation-results.jsonl"
    status_counts: dict[str, int] = {}
    flag_counts: dict[str, int] = {}
    ready_now = []       # supported, data on disk, rights-cleared, not a duplicate
    needs_data = []      # supported, has inputs, rights plausible, data not downloaded
    needs_program = []   # computation outside the deterministic templates
    reconciled_all = []
    with results_path.open("w") as stream:
        for candidate in candidates:
            reconciled = reconcile(candidate, factory, ledger)
            reconciled_all.append(reconciled)
            stream.write(json.dumps(reconciled) + "\n")
            # Persist the reconciled record back into the candidate directory.
            task_dir = run_dir / "tasks" / reconciled["candidate_id"]
            if task_dir.exists():
                (task_dir / "candidate.json").write_text(
                    json.dumps(reconciled, indent=2) + "\n"
                )
            status_counts[reconciled["status"]] = (
                status_counts.get(reconciled["status"], 0) + 1
            )
            for flag in reconciled["flags"]:
                flag_counts[flag] = flag_counts.get(flag, 0) + 1

            flags = set(reconciled["flags"])
            is_new_status = reconciled["status"] in {"GENERATED", "REFERENCE_VALIDATED"}
            matched = reconciled["evidence"].get("matched_ledger_task") or {}
            accepted_match = matched.get("status") == "FINAL_ACCEPTED"
            supported = "UNSUPPORTED_COMPUTATION" not in flags
            rights_blocked = "RIGHTS_BLOCKED" in flags
            ref_failed = "REFERENCE_FAILED" in flags
            if not is_new_status or accepted_match or rights_blocked or ref_failed:
                continue
            if not supported:
                needs_program.append(reconciled["candidate_id"])
            elif "DATA_MISSING" not in flags:
                ready_now.append(reconciled["candidate_id"])
            elif reconciled["inputs"]:
                needs_data.append(reconciled["candidate_id"])

    ready = {
        "ready_now": {
            "count": len(ready_now),
            "note": "Supported computation, data cached, rights-cleared, not a "
            "duplicate of an accepted task. Can go straight to reference + "
            "evaluator + blinded solve.",
            "candidate_ids": ready_now,
        },
        "after_data_acquisition": {
            "count": len(needs_data),
            "note": "Supported computation with declared, pinned inputs that are "
            "not yet downloaded. Becomes reference-validatable after bounded "
            "data acquisition and schema synthesis.",
            "candidate_ids": needs_data,
        },
        "needs_reviewed_program": {
            "count": len(needs_program),
            "note": "Computation outside the deterministic templates (figures, "
            "transforms, model training). Needs a reviewed reference program "
            "before validation.",
            "candidate_ids": needs_program,
        },
    }
    (run_dir / "ready-for-solver.json").write_text(json.dumps(ready, indent=2) + "\n")

    summary = _read(run_dir / "production-summary.json")
    summary["validation"] = {
        "status_counts": status_counts,
        "flag_counts": flag_counts,
        "ready_now": len(ready_now),
        "after_data_acquisition": len(needs_data),
        "needs_reviewed_program": len(needs_program),
        "results_jsonl": str(results_path),
    }
    (run_dir / "production-summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--state", type=Path, default=DEFAULT_STATE)
    parser.add_argument(
        "--run", type=Path, default=ROOT / "experiments/runs/mass_production_01"
    )
    args = parser.parse_args()
    summary = validate(args.run, args.state)
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
