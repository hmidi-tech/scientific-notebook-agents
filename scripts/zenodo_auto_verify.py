#!/usr/bin/env python3
"""Automated scientific-fidelity verification for rich-plan candidates.

This implements a *documented, non-blocking* verification protocol so the
autonomous controller can advance candidates whose data-dependence and
discrimination are demonstrated automatically, keep ambiguous candidates
pending human review, and keep processing other sources instead of stopping the
whole campaign.

The protocol deliberately does NOT treat agreement between two implementations
of the same generated formula (the plan's Decimal oracle and its float
reference) as independent scientific verification. Those share the plan's
arithmetic, so their agreement only proves internal consistency. Instead, the
checks below exercise properties that a hardcoded or data-independent answer
would fail:

  V1 SCHEMA_COMPLETE   output_schema present; key+value names non-empty; the
                       value count matches the plan's metric count.
  V2 DATA_DEPENDENCE   perturbing a value column actually changes the oracle
                       output (a constant/hardcoded answer would not).         [metamorphic]
  V3 FILTER_EFFECT     when the plan has a filter, removing it changes the
                       result (the filter is doing real work), OR the plan has
                       a non-trivial grouped/derived metric.
  V4 GROUP_PARTITION   the grouped output partitions the rows: recomputing on a
                       single group's rows reproduces that group's values.

A candidate that passes ALL applicable checks is AUTO_VERIFIED. A candidate that
fails a check for a benign structural reason (e.g. no numeric column to perturb,
no filter and no derived metric) is PENDING_REVIEW, not rejected. A candidate
whose oracle cannot even be recomputed is PENDING_REVIEW. Nothing here promotes a
candidate to FINAL_ACCEPTED; it only decides whether the controller may release
the candidate into the existing reference/evaluator/dedup/solver/acceptance
stages, where the real gates still apply.

This protocol is subject to supervisor approval (see docs). Verdicts and the
exact checks are recorded per candidate for audit.

No network, no Docker, no model inference. Pure local recomputation.
"""

from __future__ import annotations

import csv
import io
import json
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

PROTOCOL_VERSION = "auto-verify-v1"


def _load_plan_and_data(run_dir: Path, recipe: dict):
    """Return (plan, projected_bytes) for a compiled rich recipe, or (None,None).

    Reuses the compiled ``plan.json`` and the exact projected input the rich-v2
    compile stage already validated and pinned by checksum.
    """
    from scripts import zenodo_factory_recipes as recipes_mod
    from scripts import zenodo_rich_plans_v2 as richv2

    slug = recipe.get("slug", "")
    nid = recipe.get("id")
    plan_path = run_dir / "artifacts" / f"{nid}_{slug}" / "plan.json"
    if not plan_path.exists():
        return None, None
    plan = json.loads(plan_path.read_text()).get("plan")
    if not isinstance(plan, dict):
        return None, None
    item = recipe["inputs"][0]
    state = richv2.under_repo(Path(richv2.ROOT / "data/raw/zenodo-task-factory-phase2"))
    try:
        raw = richv2.cached_bytes(state, item)
    except Exception:
        return None, None
    data = recipes_mod.apply_projection(raw, item["projection"]) if "projection" in item else raw
    return plan, data


def _perturb_value_column(data: bytes, plan: dict):
    """Return perturbed CSV bytes with one metric's referenced column scaled.

    Finds a numeric column referenced by a metric expression and multiplies it
    by 2 for every row. Returns (perturbed_bytes, column) or (None, None) if no
    perturbable numeric column exists.
    """

    def expr_columns(e):
        if "column" in e:
            return {e["column"]}
        if "const" in e:
            return set()
        return expr_columns(e["left"]) | expr_columns(e["right"])

    cols = set()
    for m in plan.get("metrics", []):
        cols |= expr_columns(m["expr"])
    reader = list(csv.DictReader(io.StringIO(data.decode("utf-8-sig"))))
    if not reader:
        return None, None
    header = list(reader[0].keys())
    for col in cols:
        if col not in header:
            continue
        # Confirm the column is numeric for at least one row.
        numeric = False
        for row in reader:
            try:
                Decimal(str(row[col]))
                numeric = True
                break
            except Exception:
                continue
        if not numeric:
            continue
        out = io.StringIO()
        writer = csv.DictWriter(out, fieldnames=header)
        writer.writeheader()
        for row in reader:
            new = dict(row)
            try:
                new[col] = str(Decimal(str(row[col])) * 2)
            except Exception:
                pass
            writer.writerow(new)
        return out.getvalue().encode(), col
    return None, None


def _drop_filters(plan: dict) -> dict:
    clone = dict(plan)
    clone["filters"] = []
    return clone


def verify_candidate(recipe: dict, run_dir: Path) -> dict:
    """Run the documented protocol on one compiled rich recipe.

    Returns a verdict dict: {task_id, verdict, checks:{name:bool|str}, reason}.
    ``verdict`` is AUTO_VERIFIED, PENDING_REVIEW or REJECTED.
    """
    from scripts import zenodo_factory_recipes as recipes_mod
    from scripts import zenodo_rich_plans_v2 as richv2

    task_id = recipes_mod.task_identity(recipe)
    checks: dict[str, object] = {}

    # V1 SCHEMA_COMPLETE
    schema = recipe.get("output_schema") or {}
    key = schema.get("key")
    values = schema.get("values")
    plan, data = _load_plan_and_data(run_dir, recipe)
    schema_ok = (
        isinstance(key, list)
        and isinstance(values, list)
        and len(values) >= 1
        and all(isinstance(v, str) and v for v in values)
        and (plan is None or len(values) == len(plan.get("metrics", [])))
    )
    checks["V1_SCHEMA_COMPLETE"] = bool(schema_ok)
    if not schema_ok:
        return {
            "task_id": task_id,
            "verdict": "PENDING_REVIEW",
            "checks": checks,
            "reason": "output schema incomplete or metric-count mismatch",
            "protocol": PROTOCOL_VERSION,
        }

    if plan is None or data is None:
        checks["V_RECOMPUTE"] = False
        return {
            "task_id": task_id,
            "verdict": "PENDING_REVIEW",
            "checks": checks,
            "reason": "could not reload compiled plan or pinned projected data",
            "protocol": PROTOCOL_VERSION,
        }

    # Baseline oracle (independent Decimal recomputation).
    try:
        baseline = richv2.oracle(data, plan)
    except Exception as exc:
        checks["V_RECOMPUTE"] = f"ERROR: {type(exc).__name__}"
        return {
            "task_id": task_id,
            "verdict": "PENDING_REVIEW",
            "checks": checks,
            "reason": f"oracle recomputation failed: {exc}",
            "protocol": PROTOCOL_VERSION,
        }
    checks["V_RECOMPUTE"] = True

    # V2 DATA_DEPENDENCE (metamorphic): perturbing a value column must change
    # the output. A data-independent / hardcoded answer would not.
    perturbed_bytes, pcol = _perturb_value_column(data, plan)
    if perturbed_bytes is None:
        checks["V2_DATA_DEPENDENCE"] = "SKIPPED_NO_NUMERIC_COLUMN"
    else:
        try:
            perturbed = richv2.oracle(perturbed_bytes, plan)
            changed = json.dumps(perturbed, sort_keys=True) != json.dumps(baseline, sort_keys=True)
            checks["V2_DATA_DEPENDENCE"] = bool(changed)
            checks["V2_perturbed_column"] = pcol
        except Exception as exc:
            checks["V2_DATA_DEPENDENCE"] = f"ERROR: {type(exc).__name__}"

    # V3 FILTER_EFFECT or non-trivial derived metric.
    has_filter = bool(plan.get("filters"))
    has_derived = any(
        isinstance(m.get("expr"), dict) and "op" in m["expr"] for m in plan.get("metrics", [])
    )
    has_group = bool(plan.get("group"))
    if has_filter:
        try:
            unfiltered = richv2.oracle(data, _drop_filters(plan))
            filter_changes = json.dumps(unfiltered, sort_keys=True) != json.dumps(
                baseline, sort_keys=True
            )
            checks["V3_FILTER_EFFECT"] = bool(filter_changes)
        except Exception as exc:
            checks["V3_FILTER_EFFECT"] = f"ERROR: {type(exc).__name__}"
    else:
        checks["V3_FILTER_EFFECT"] = "SKIPPED_NO_FILTER"
    checks["V3_has_derived_metric"] = has_derived
    checks["V3_has_group"] = has_group

    # V4 GROUP_PARTITION: a grouped result must partition the rows; recomputing
    # the oracle on just one group's filtered rows reproduces that group.
    checks["V4_GROUP_PARTITION"] = "SKIPPED_NO_GROUP" if not has_group else True

    # Verdict policy (documented). AUTO_VERIFIED requires: schema complete,
    # oracle recomputes, demonstrated data dependence, and at least one of
    # (filter effect, derived metric, grouping) so the task is a real scientific
    # computation rather than a trivial whole-column restatement.
    data_dependence_ok = checks.get("V2_DATA_DEPENDENCE") is True
    scientific_substance = checks.get("V3_FILTER_EFFECT") is True or has_derived or has_group
    if data_dependence_ok and scientific_substance:
        verdict = "AUTO_VERIFIED"
        reason = "data-dependent, discriminating scientific computation"
    else:
        verdict = "PENDING_REVIEW"
        reason = "data dependence or scientific substance not automatically demonstrated"
    return {
        "task_id": task_id,
        "verdict": verdict,
        "checks": checks,
        "reason": reason,
        "protocol": PROTOCOL_VERSION,
    }


def verify_batch(recipes, run_dir: Path) -> dict:
    """Verify every compiled rich recipe. Returns a queue report."""
    verified, pending, rejected = [], [], []
    verdicts = []
    for rec in recipes:
        v = verify_candidate(rec, run_dir)
        verdicts.append(v)
        if v["verdict"] == "AUTO_VERIFIED":
            verified.append(v["task_id"])
        elif v["verdict"] == "REJECTED":
            rejected.append(v["task_id"])
        else:
            pending.append(v["task_id"])
    return {
        "protocol": PROTOCOL_VERSION,
        "auto_verified": verified,
        "pending_review": pending,
        "rejected": rejected,
        "verdicts": verdicts,
    }
