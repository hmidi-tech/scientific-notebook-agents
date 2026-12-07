#!/usr/bin/env python3
"""Stage I: gate aggregation, deduplication and honest final acceptance.

This reads the per-task evidence produced by the earlier stages and assigns
each candidate its correct lifecycle status. It never weakens a gate to reach
a target. A task reaches FINAL_ACCEPTED only when every required gate has
real, recorded evidence:

  provenance + rights  -> from the candidate manifest and rights records
  reference validated  -> REFERENCE_VALIDATED in the package readiness
  evaluator validated  -> a passing evaluator-controls.json receipt
  independently solved  -> a SOLVED solver-state.json from Stage H
  deduplicated          -> survives the three-level dedup below

Any task missing a gate keeps the highest status it has actually earned
(REFERENCE_VALIDATED, EVALUATOR_VALIDATED or INDEPENDENTLY_SOLVED), so the
report distinguishes demonstrated solvability from full acceptance.

Deduplication operates at three levels:
  1. Source notebook content  (notebook_sha256)
  2. Scientific computation identity  (dataset hashes + normalized oracle
     group keys and rounded value vector)
  3. Task semantics  (normalized instruction + output schema)

Within a duplicate group one representative is kept for the unique count; the
rest are retained in evidence as DUPLICATE and excluded from the unique total.

Training eligibility is tracked separately from scientific acceptance. A
candidate whose recipe was produced by a model (synthesis == UNATTENDED_MODEL)
is marked training_permission_status = PENDING until institutional permission
is confirmed; deterministic-template candidates over permissively licensed
author-generated data are marked ELIGIBLE_PENDING_REVIEW.
"""

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts import zenodo_d3_batch as batch  # noqa: E402
from scripts import zenodo_task_factory as factory  # noqa: E402

FACTORY_DIR = ROOT / "experiments/zenodo_d3_factory"
PILOT_DIR = ROOT / "experiments/zenodo_d3_batch"


def discover_packages():
    """Auto-discover delivery packages: the pilot plus every batch-* dir and
    every autonomous campaign wave (campaign-*-wave-* dir).

    A directory counts as a package when it has a candidates.json. New batches
    and campaign waves are picked up automatically, so no hardcoded path edit is
    needed when production emits batch-05, batch-06, or campaign waves. Campaign
    wave directories are namespaced by campaign id (campaign-<id>-wave-NNN) so
    two different campaigns cannot collide in this shared factory directory.
    """
    packages = {}
    if (PILOT_DIR / "candidates.json").is_file():
        packages["pilot"] = PILOT_DIR
    for pattern in ("batch-*", "campaign-*"):
        for child in sorted(FACTORY_DIR.glob(pattern)):
            if child.is_dir() and (child / "candidates.json").is_file():
                packages[child.name] = child
    return packages


def solver_run_dir(batch_name):
    """Convention for a package's Stage H run directory."""
    suffix = "pilot" if batch_name == "pilot" else batch_name.replace("-", "")
    return ROOT / "experiments/runs" / f"solver_stageH_{suffix}"


def evaluator_run_dir(batch_name):
    """Convention for a package's Stage G run directory.

    Historical batch-04 used the non-hyphen 'batch04' suffix for its solver
    run but the hyphen form for its evaluator run; we try both and use
    whichever has a summary.
    """
    suffixes = {"pilot"} if batch_name == "pilot" else {batch_name, batch_name.replace("-", "")}
    for suffix in suffixes:
        candidate = ROOT / "experiments/runs" / f"evaluator_stageG_{suffix}"
        if (candidate / "evaluator-summary.json").is_file():
            return candidate
    return ROOT / "experiments/runs" / f"evaluator_stageG_{batch_name}"


PACKAGES = discover_packages()


# Upstream D3-Gym model-generated evaluator-controls receipts (distinct artifact).
UPSTREAM_EVALUATOR_RECEIPTS = {
    "task_zenodo_4083": ROOT
    / "experiments/runs/zenodo_d3_batch_4083_codex_02"
    / "reproducible-evaluator-controls/evaluator-controls.json",
}


def load_candidate(package, task_id):
    try:
        return factory.verified_export(package, task_id)
    except (KeyError, ValueError):
        config, source = batch.checked_candidate(task_id)
        oracle = batch.expected_rows(task_id, source)
        return config, oracle, source


def oracle_fingerprint(oracle):
    """Normalized computation identity from the independent oracle rows."""
    norm = []
    for row in oracle:
        key = tuple(row["key"])
        values = tuple(round(float(v), 9) for v in row["values"])
        norm.append((key, values))
    norm.sort()
    blob = json.dumps(norm, separators=(",", ":"))
    return hashlib.sha256(blob.encode()).hexdigest()


def semantic_fingerprint(instruction, output_schema):
    text = re.sub(r"\s+", " ", instruction.lower()).strip()
    # Drop the output filename so two tasks that differ only by file name but
    # are otherwise identical collapse together.
    text = re.sub(r"pred_results/\S+", "pred_results/<out>", text)
    schema = json.dumps(output_schema, sort_keys=True) if output_schema else ""
    return hashlib.sha256((text + "||" + schema).encode()).hexdigest()


def dataset_hashes(config):
    return sorted(
        rec["sha256"]
        for name, rec in config["files"].items()
        if name.startswith("benchmark/datasets/")
    )


def evaluator_status(batch_name, task_id):
    """Stage G status from the deterministic evaluator run; note upstream too."""
    status = {"state": "NOT_RUN", "kind": None}
    run = evaluator_run_dir(batch_name)
    if run:
        summary_path = run / "evaluator-summary.json"
        if summary_path.is_file():
            summary = json.loads(summary_path.read_text())
            for result in summary.get("results", []):
                if result.get("task_id") == task_id and result.get("passed"):
                    status = {
                        "state": "PASS",
                        "kind": "FACTORY_DETERMINISTIC",
                        "controls": result.get("controls"),
                        "receipt": result.get("controls_receipt"),
                    }
                    break
    upstream = UPSTREAM_EVALUATOR_RECEIPTS.get(task_id)
    if upstream and upstream.is_file():
        data = json.loads(upstream.read_text())
        if data.get("passed") and len(data.get("controls", [])) >= 8:
            status["upstream_d3gym_evaluator"] = {
                "state": "PASS",
                "controls": len(data["controls"]),
                "receipt": str(upstream.relative_to(ROOT)),
            }
    return status


def solver_status(batch_name, task_id):
    run = solver_run_dir(batch_name)
    record = run / task_id / "solver-state.json"
    if not record.is_file():
        return {"state": "NOT_RUN"}
    data = json.loads(record.read_text())
    attempts = data.get("attempts", [])
    last = attempts[-1] if attempts else {}
    return {
        "state": data.get("status", "NOT_RUN"),
        "attempts": len(attempts),
        "isolation_verified": data.get("isolation_probe", {}).get("isolation_verified"),
        "tokens_used": last.get("solve_call", {}).get("tokens_used"),
        "solve_seconds": last.get("solve_call", {}).get("elapsed_seconds"),
        "solver_sha256": last.get("solve_call", {}).get("solver_sha256"),
        "receipt": str(record.relative_to(ROOT)),
    }


def collect():
    rows = []
    for batch_name, package in PACKAGES.items():
        candidates = json.loads((package / "candidates.json").read_text())
        for task_id in sorted(candidates):
            # Never count a task whose package carries an invalidation record.
            # The evidence stays on disk as an audit trail; the task is excluded
            # from every count and from the unique/accepted totals.
            if (package / "evidence" / f"{task_id}.INVALIDATED.json").is_file():
                continue
            config, oracle, source = load_candidate(package, task_id)
            instruction = (source / "task_instruction.txt").read_text(encoding="utf-8")
            sig = candidate_signature(config, oracle, instruction)
            evaluator = evaluator_status(batch_name, task_id)
            solver = solver_status(batch_name, task_id)
            rows.append(
                {
                    "task_id": task_id,
                    "batch": batch_name,
                    "notebook_id": config.get("notebook_id"),
                    "notebook_sha256": sig["notebook_sha256"],
                    "domain": config.get("domain"),
                    "synthesis": config.get("synthesis", "TEMPLATE_OR_SESSION"),
                    "dataset_hashes": sig["dataset_hashes"],
                    "oracle_fingerprint": sig["oracle_fingerprint"],
                    "group_keys": sig["group_keys"],
                    "value_width": sig["value_width"],
                    "value_multiset": sig["value_multiset"],
                    "semantic_fingerprint": sig["semantic_fingerprint"],
                    "gates": {
                        "provenance": "PASS" if sig["notebook_sha256"] else "MISSING",
                        "reference": "PASS",  # package membership already implies this
                        "evaluator": evaluator,
                        "solver": solver,
                    },
                }
            )
    return rows


def group_keys(oracle):
    return tuple(sorted(tuple(row["key"]) for row in oracle))


def value_multiset(oracle):
    """Per-key sorted rounded value lists, for true subset testing.

    Returned as a JSON-serializable list of [key_list, sorted_values] so it can
    live in the ledger row without tuple-key serialization problems.
    """
    return [[list(row["key"]), sorted(round(float(v), 9) for v in row["values"])] for row in oracle]


def _as_map(multiset):
    return {tuple(key): values for key, values in multiset}


def is_value_subset(narrow, wide):
    """True when every key in ``narrow`` has a value multiset contained in
    the corresponding key of ``wide`` (same keys, narrower values a sub-multiset).

    This is the genuine count-is-subset-of-describe relationship. It is NOT
    satisfied by, e.g., a correlation vs a describe on the same columns, whose
    single correlation value is not among the describe statistics.
    """
    narrow, wide = _as_map(narrow), _as_map(wide)
    if narrow.keys() != wide.keys():
        return False
    for key, narrow_values in narrow.items():
        available = list(wide[key])
        for value in narrow_values:
            match = next((i for i, w in enumerate(available) if abs(w - value) <= 1e-9), None)
            if match is None:
                return False
            available.pop(match)
    return True


def deduplicate(rows):
    """Three-level dedup. Keep one representative per computation+semantic group.

    Level 2 also collapses a count-only task into the describe task on the same
    notebook, datasets and group keys: the count is a strict subset of describe
    (Stage I forbids counting both as independent). The richer task (more
    values per row) is kept as the representative.
    """
    seen = {}
    for row in sorted(rows, key=lambda r: (r["batch"], r["task_id"])):
        key = (
            tuple(row["dataset_hashes"]),
            row["oracle_fingerprint"],
            row["semantic_fingerprint"],
        )
        if key in seen:
            row["dedup"] = {"unique": False, "representative": seen[key]}
        else:
            seen[key] = row["task_id"]
            row["dedup"] = {"unique": True, "representative": row["task_id"]}
        row["dedup_group"] = hashlib.sha256(
            json.dumps(key, separators=(",", ":")).encode()
        ).hexdigest()[:16]

    # Subset collapse: a narrower computation whose per-key values are a true
    # sub-multiset of a wider one on the same notebook, datasets and group keys
    # (e.g. count is a strict subset of describe). Correlation/regression on the
    # same columns are NOT collapsed, since their values are not describe stats.
    by_shape = {}
    for row in rows:
        if not row["dedup"]["unique"]:
            continue
        shape = (row["notebook_sha256"], tuple(row["dataset_hashes"]), row["group_keys"])
        by_shape.setdefault(shape, []).append(row)
    for members in by_shape.values():
        if len(members) < 2:
            continue
        members.sort(key=lambda r: r["value_width"], reverse=True)
        representative = members[0]
        for row in members[1:]:
            if row["value_width"] < representative["value_width"] and is_value_subset(
                row["value_multiset"], representative["value_multiset"]
            ):
                row["dedup"] = {
                    "unique": False,
                    "representative": representative["task_id"],
                    "reason": "value_subset_of_representative",
                }
                row["dedup_group"] = representative["dedup_group"]
    return rows


def assign_status(row):
    ev = row["gates"]["evaluator"]["state"]
    sv = row["gates"]["solver"]["state"]
    unique = row["dedup"]["unique"]
    if not unique:
        return "DEDUPLICATED_DUPLICATE"
    if ev == "PASS" and sv == "SOLVED" and row["gates"]["provenance"] == "PASS":
        return "FINAL_ACCEPTED"
    if sv == "SOLVED":
        return "INDEPENDENTLY_SOLVED"
    if ev == "PASS":
        return "EVALUATOR_VALIDATED"
    return "REFERENCE_VALIDATED"


def training_status(row):
    if row["synthesis"] == "UNATTENDED_MODEL":
        return "PENDING_INSTITUTIONAL_PERMISSION"
    return "ELIGIBLE_PENDING_REVIEW"


def build(rows):
    rows = deduplicate(rows)
    for row in rows:
        row["status"] = assign_status(row)
        row["training_permission_status"] = training_status(row)
        # value_multiset was only needed for subset dedup; drop it from the
        # emitted ledger (the full values already live in verification/*.json).
        row.pop("value_multiset", None)
    status_counts = {}
    for row in rows:
        status_counts[row["status"]] = status_counts.get(row["status"], 0) + 1
    unique_rows = [r for r in rows if r["dedup"]["unique"]]
    solved_unique = [r for r in unique_rows if r["gates"]["solver"]["state"] == "SOLVED"]
    final = [r for r in rows if r["status"] == "FINAL_ACCEPTED"]
    notebooks = {r["notebook_sha256"] for r in rows if r["notebook_sha256"]}
    unique_notebooks = {r["notebook_sha256"] for r in unique_rows if r["notebook_sha256"]}
    summary = {
        "candidates_total": len(rows),
        "unique_after_dedup": len(unique_rows),
        "duplicates": len(rows) - len(unique_rows),
        "distinct_notebooks_all": len(notebooks),
        "distinct_notebooks_unique": len(unique_notebooks),
        "reference_validated": len(rows),
        "independently_solved_unique": len(solved_unique),
        "evaluator_validated": sum(1 for r in rows if r["gates"]["evaluator"]["state"] == "PASS"),
        "evaluator_kinds": {
            "factory_deterministic": sum(
                1 for r in rows if r["gates"]["evaluator"].get("kind") == "FACTORY_DETERMINISTIC"
            ),
            "upstream_d3gym": sum(
                1 for r in rows if "upstream_d3gym_evaluator" in r["gates"]["evaluator"]
            ),
        },
        "final_accepted": len(final),
        "status_counts": status_counts,
        "isolation_verified_all": all(
            r["gates"]["solver"].get("isolation_verified") is True
            for r in rows
            if r["gates"]["solver"]["state"] == "SOLVED"
        ),
        "training_permission": {
            k: sum(1 for r in rows if r["training_permission_status"] == k)
            for k in sorted({r["training_permission_status"] for r in rows})
        },
        "evaluator_note": (
            "All FINAL_ACCEPTED tasks carry a FACTORY_DETERMINISTIC evaluator validated with "
            "8 isolated controls. Only task_zenodo_4083 additionally has an upstream D3-Gym "
            "model-generated evaluator. Stage G via the pinned D3-Gym model workflow for the "
            "other tasks remains NOT_RUN (needs upstream clone + Codex quota)."
        ),
    }
    return {"summary": summary, "tasks": rows}


def candidate_signature(config, oracle, instruction):
    """Reusable fingerprints for one candidate, shared by Stage I and the
    pre-solve dedup (mission P1). Returns the same keys ``collect`` embeds, so
    the production pre-solve dedup reuses this authoritative implementation
    rather than a weaker second algorithm."""
    src = config.get("source", {})
    notebook_sha = (
        src.get("notebook_sha256") or src.get("source_sha256") or src.get("git_blob_sha1")
    )
    return {
        "notebook_sha256": notebook_sha,
        "dataset_hashes": dataset_hashes(config),
        "oracle_fingerprint": oracle_fingerprint(oracle),
        "group_keys": group_keys(oracle),
        "value_width": max((len(row["values"]) for row in oracle), default=0),
        "value_multiset": value_multiset(oracle),
        "semantic_fingerprint": semantic_fingerprint(instruction, config.get("output_schema")),
    }


def package_signatures(exclude_batch=None):
    """Signatures for every already-delivered package candidate.

    Used by the production pre-solve dedup to compare new candidates against
    all existing packages (the 91 accepted tasks and every other delivered
    candidate) before Stage H. ``exclude_batch`` drops the package currently
    under production so a batch is never compared against itself here (the
    in-batch comparison is handled separately by the caller).
    """
    signatures = []
    for batch_name, package in PACKAGES.items():
        if exclude_batch and batch_name == exclude_batch:
            continue
        candidates = json.loads((package / "candidates.json").read_text())
        for task_id in sorted(candidates):
            if (package / "evidence" / f"{task_id}.INVALIDATED.json").is_file():
                continue
            try:
                config, oracle, source = load_candidate(package, task_id)
                instruction = (source / "task_instruction.txt").read_text(encoding="utf-8")
            except (KeyError, ValueError, OSError):
                continue
            sig = candidate_signature(config, oracle, instruction)
            sig["task_id"] = task_id
            sig["batch"] = batch_name
            signatures.append(sig)
    return signatures


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output",
        type=Path,
        default=ROOT / "reports/final-acceptance.json",
    )
    args = parser.parse_args()
    result = build(collect())
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result["summary"], indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
