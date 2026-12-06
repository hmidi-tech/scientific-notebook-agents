#!/usr/bin/env python3
"""Autonomous, resumable production orchestrator for the Zenodo task factory.

This chains the *existing* factory stages into one command so the operator does
not relaunch a tool after every small batch. It re-implements nothing: each
phase shells out to, or imports, the module that already owns that stage, and
records honest per-phase progress in a resumable ``production-state.json``.

Pipeline (each phase idempotent and resumable):

  0 inventory   (offline, free)  zenodo_factory_rights + source analysis
                                  -> eligible/promising/exploited source map
  1 gate        (offline, free)  rights-record validity, supported-template
                                  arity, duplicate detection -- BEFORE any
                                  inference, so bad candidates never cost tokens
  2 synthesize  (inference)      zenodo_task_factory synthesize (cache-first)
  3 reference   (Docker, free)   zenodo_task_factory batch -> REFERENCE_VALIDATED
  4 export      (free)           zenodo_task_factory export (arity + INVALIDATED
                                  guards already enforced there)
  5 evaluate    (Docker, free)   zenodo_factory_evaluator  (Stage G, 8 controls)
  6 solve       (inference)      zenodo_factory_solver     (Stage H, blinded)
  7 ledger      (free)           zenodo_factory_final      (Stage I, dedup)

Cost discipline:
  * Phases 0,1,3,4,5,7 never contact a model. They always run.
  * Phases 2 and 6 only run with --execute and a positive budget. Without
    --execute the command still produces the inventory, the pre-inference
    gate report and the exact command the authenticated operator should run.
  * Cached proposals and existing REFERENCE_VALIDATED / evaluator / solver
    evidence are reused; invalidated or version-incompatible receipts are
    never reused (the export and ledger guards enforce this).

One invalid candidate never stops the batch: every per-source and per-task
step is wrapped, its failure recorded with a category, and the run continues.

This session constraint: the orchestrator is offline-testable. Running it
without --execute performs no inference and is safe to run anywhere. The Swiss
AI key is never read here; it is read only inside the synthesis transport at
call time when the operator runs with --execute.
"""

import argparse
import json
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts import zenodo_factory_recipes as recipes  # noqa: E402
from scripts import zenodo_task_factory as factory  # noqa: E402

FACTORY_DIR = ROOT / "experiments/zenodo_d3_factory"


def _python(module, *extra):
    """Run a factory stage module as a subprocess; return (code, stdout)."""
    proc = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / module), *[str(x) for x in extra]],
        capture_output=True,
        text=True,
    )
    return proc.returncode, proc.stdout, proc.stderr


def _load(path):
    return json.loads(Path(path).read_text()) if Path(path).exists() else None


def already_tasked_notebooks(state_root):
    """Notebook IDs that already have any factory task state (exploited)."""
    tasked = set()
    for st in (state_root / "tasks").glob("*/state.json"):
        try:
            tasked.add(json.loads(st.read_text()).get("notebook_id"))
        except (ValueError, OSError):
            continue
    return {n for n in tasked if n}


def accepted_notebooks(ledger_path):
    """Notebook IDs that already reached FINAL_ACCEPTED in the ledger."""
    ledger = _load(ledger_path)
    if not ledger:
        return set()
    return {
        row.get("notebook_id")
        for row in ledger.get("tasks", [])
        if row.get("status") == "FINAL_ACCEPTED" and row.get("notebook_id")
    }


# Human-verified, file-level rights records committed to the delivery tree.
# These include CODE-licensed data cleared by an explicit author-generated
# exception (e.g. fingeRNAt Apache, carboxecoli MIT, CSDL MIT) that the
# automatic extractor leaves PENDING. Reusing them means a source already
# cleared by review is not re-blocked, while rights stay per file: a notebook
# is eligible only for the specific files that carry a verified record.
VERIFIED_RIGHTS_FILES = (
    "experiments/zenodo_d3_factory/phase2-rights.json",
    "experiments/zenodo_d3_factory/production-five-rights.json",
)

# Third-party published body-segment-parameter tables (Dempster/Winter; de Leva
# 1996 from Zatsiorsky-Seluyanov) distributed in the CC-BY-4.0 demotu/BMC repo.
# The repository cannot relicense them, so they are permanently rights-blocked
# (see docs/STATUS.md). Some were mis-listed as eligible in a stale
# acquire_only_01/inventory.json. Exclude them by filename so they can never be
# recognized as verified-eligible or reach synthesis, even if a future record
# or batch candidate mistakenly references them. The author-derived
# dempster.tsv / female.tsv / male.tsv tables are NOT on this list and stay
# eligible on their own verified records.
RIGHTS_BLOCKED_FILENAMES = frozenset(
    {
        "BSP_DempsterWinter.txt",
        "BSPfemale_ZdeLeva.txt",
        "BSPmale_ZdeLeva.txt",
        "BSPlandmarks_Dempster.txt",
        "BSPlandmarks_ZdeLeva.txt",
    }
)


def verified_rights_index(state_root):
    """(notebook_id, filename) -> verified rights record, from committed sources.

    Merges two provenance-preserving sources of truth that predate any fresh
    extraction: the reviewed rights files, and the data blocks of already
    delivered batch candidates (delivery implies the rights were accepted).
    The record is kept only when its asset bytes are cached, so the file is
    actually usable offline. Rights are never inferred from a code license
    here; every record carried its own reviewed license and attribution.
    """
    import glob

    index = {}

    def consider(nid, asset, record):
        if not isinstance(asset, dict):
            return
        sha = asset.get("sha256")
        filename = asset.get("filename")
        if not sha or not filename:
            return
        if filename in RIGHTS_BLOCKED_FILENAMES:
            return  # third-party published table; never eligible
        if not (state_root / "inputs" / sha).exists():
            return
        try:
            recipes.valid_input(asset)
        except (ValueError, KeyError, TypeError):
            return
        # Keep the full original record (top-level measure/unit/group/path and
        # the reviewed asset) so the gate can hand synthesis the SAME verified
        # record it validated here: identical asset bytes, checksum, filename
        # and notebook-relative source path, with its scientific schema intact.
        synthesis_record = {
            key: value for key, value in record.items() if key not in {"asset", "notebook_id"}
        }
        synthesis_record["notebook_id"] = nid
        synthesis_record["asset"] = asset
        # ``approved_assets`` keys on the top-level ``path``; synthesis matches
        # it against the notebook-relative data paths found in the notebook, so
        # use the reviewed source path, falling back to the filename.
        synthesis_record.setdefault("path", asset.get("source_path") or filename)
        synthesis_record["verified"] = True
        index[(nid, filename)] = {
            "asset": asset,
            "rights_scope": record.get("rights_scope"),
            "verified": True,
            "synthesis_record": synthesis_record,
        }

    for rel in VERIFIED_RIGHTS_FILES:
        for rec in _load(ROOT / rel) or []:
            consider(rec.get("notebook_id"), rec.get("asset"), rec)
    for cj in glob.glob(str(ROOT / "experiments/zenodo_d3_factory/batch-*/candidates.json")):
        for cfg in (_load(cj) or {}).values():
            nid = cfg.get("notebook_id")
            for data in cfg.get("source", {}).get("data", []):
                consider(
                    nid,
                    data,
                    {"notebook_id": nid, "asset": data, "rights_scope": data.get("rights_scope")},
                )
    return index


def accepted_task_signatures(ledger_path):
    """Set of (notebook_id, dataset_hashes, oracle_fingerprint) already accepted.

    This lets the inventory judge exhaustion at the computation level, not the
    notebook level: a notebook with one accepted describe can still offer a new
    correlation on other columns. Falls back to notebook+dataset when a finer
    fingerprint is unavailable.
    """
    ledger = _load(ledger_path)
    sigs = set()
    if not ledger:
        return sigs
    for row in ledger.get("tasks", []):
        if row.get("status") != "FINAL_ACCEPTED":
            continue
        sigs.add(
            (
                row.get("notebook_id"),
                tuple(row.get("dataset_hashes") or ()),
                row.get("oracle_fingerprint"),
            )
        )
    return sigs


# --- Phase 0: inventory -----------------------------------------------------


def inventory(state_root, run_dir):
    """Offline source inventory: eligibility, exploitation, promise.

    Eligibility is per *file*, from two merged sources of truth:
      * human-verified, committed file-level rights records (reused, not
        re-derived) -- this is how code-licensed data cleared by an explicit
        author-generated exception stays eligible; and
      * freshly extracted records where a Creative-Commons repository license
        covers its own data AND the bytes are cached.
    A code license alone never grants data rights.

    A notebook is *promising* when it has an eligible file and at least one
    scientific signal. It is counted *genuinely new* only when it still has an
    eligible file whose computation is not already FINAL_ACCEPTED -- so a
    notebook is never treated as exhausted merely because it already produced
    one accepted task.
    """
    rights_path = state_root / "production-rights.json"
    # Resume-friendly: if a rights file already exists (e.g. produced by the
    # acquisition phase with --fetch-data), reuse it rather than overwriting
    # fetched asset bytes with a cache-only pass. Only generate when absent.
    if not rights_path.exists():
        _python("zenodo_factory_rights.py", "--state", state_root, "--output", rights_path)
    decisions = _load(rights_path.with_suffix(".decisions.json")) or {}
    out = json.dumps(decisions.get("summary", {})) if isinstance(decisions, dict) else ""
    rights_records = _load(rights_path) or []
    sources = {s["id"]: s for s in factory.load_sources(state_root)}
    acquired = {
        i: s
        for i, s in sources.items()
        if s["state"] == "SOURCE_ACQUIRED" and "duplicate_content_of" not in s
    }

    # Verified, committed file-level rights take precedence (reused as-is).
    verified = verified_rights_index(state_root)
    eligible_files = {}  # notebook_id -> set(filename)
    verified_eligible = set()
    for nid, filename in verified:
        eligible_files.setdefault(nid, set()).add(filename)
        verified_eligible.add(nid)

    # Freshly extracted content-license records whose bytes are cached.
    fresh_eligible, pending_fetch = set(), set()
    for rec in rights_records:
        nid = rec["notebook_id"]
        status = rec.get("data_rights")
        asset = rec.get("asset") or {}
        if status == "CONTENT_LICENSE_COVERS_DATA" and asset.get("sha256"):
            if asset.get("filename") in RIGHTS_BLOCKED_FILENAMES:
                continue  # third-party published table; never eligible
            if (state_root / "inputs" / asset["sha256"]).exists():
                eligible_files.setdefault(nid, set()).add(asset.get("filename"))
                fresh_eligible.add(nid)
        elif status == "CONTENT_LICENSE_PENDING_FETCH":
            pending_fetch.add(nid)

    def signals(nid):
        return len(acquired.get(nid, {}).get("analysis", {}).get("subtasks", []))

    tasked = already_tasked_notebooks(state_root)
    accepted = accepted_notebooks(ROOT / "reports/final-acceptance.json")

    eligible = sorted(eligible_files)
    promising = sorted(n for n in eligible if signals(n) > 0)
    # A notebook stays a *candidate* for new work while it has more AST subtask
    # signals than it has accepted tasks: one accepted task never exhausts a
    # notebook. ``signals`` is a loose upper bound (recognized slices), so this
    # is a pool to attempt, not a count of guaranteed-new tasks; synthesis and
    # the three-level ledger dedup confirm actual novelty downstream.
    accepted_count = {}
    ledger = _load(ROOT / "reports/final-acceptance.json") or {}
    for row in ledger.get("tasks", []):
        if row.get("status") == "FINAL_ACCEPTED":
            nid = row.get("notebook_id")
            accepted_count[nid] = accepted_count.get(nid, 0) + 1
    # A notebook with no accepted task yet is the most likely to yield genuinely
    # new work, so order the pool to attempt those before partially-exploited
    # notebooks. This spends a bounded synthesis/solve budget where novelty is
    # most probable and is why the earlier pilot, which re-fed already-accepted
    # sources, retained nothing. Ordering only; it weakens no gate and the
    # three-level ledger dedup still confirms actual novelty downstream.
    candidate_pool = sorted(
        (n for n in promising if n not in accepted or signals(n) > accepted_count.get(n, 0)),
        key=lambda n: (accepted_count.get(n, 0), -signals(n), n),
    )
    exploited_fully = sorted(
        n for n in eligible if n in accepted and signals(n) <= accepted_count.get(n, 0)
    )

    report = {
        "acquired_unique_sources": len(acquired),
        "rights": {
            "eligible_notebooks": eligible,
            "verified_file_level_eligible": sorted(verified_eligible),
            "fresh_content_license_eligible": sorted(fresh_eligible),
            "content_license_pending_fetch": sorted(pending_fetch),
            "eligible_files_by_notebook": {
                str(n): sorted(f for f in fs if f) for n, fs in sorted(eligible_files.items())
            },
        },
        "exploitation": {
            "notebooks_with_task_state": sorted(tasked),
            "notebooks_final_accepted": sorted(accepted),
            "accepted_task_count_by_notebook": {
                str(k): v for k, v in sorted(accepted_count.items())
            },
            "eligible_fully_exploited": exploited_fully,
        },
        "pilot_pool": {
            "eligible_with_scientific_signals": promising,
            # Candidate pool to attempt (rights-eligible, signals beyond
            # accepted count). Novelty is confirmed only after synthesis + dedup.
            "candidate_pool_for_new_work": candidate_pool,
            "candidate_pool_count": len(candidate_pool),
        },
        "rights_summary_stdout": out.strip(),
    }
    (run_dir / "inventory.json").write_text(json.dumps(report, indent=2) + "\n")
    return report


# --- Phase 1: pre-inference gate -------------------------------------------


def gate(state_root, inventory_report, target, run_dir):
    """Decide which eligible sources enter synthesis, before spending tokens.

    Front-loads the cheap rejections: a source must have (1) a usable rights
    record -- verified+committed OR a cached content-license asset that passes
    ``recipes.valid_input`` -- and (2) survive the inventory's genuinely-new
    test (eligible, has signals, not fully accepted). Returns the selected
    notebook IDs (bounded by ``target``) and a per-source decision list. No
    model is contacted. A code license alone is never accepted as a grant.
    """
    verified = verified_rights_index(state_root)
    verified_by_nb = {}
    for (nid, _filename), rec in verified.items():
        verified_by_nb.setdefault(nid, []).append(rec)
    fresh_by_nb = {}
    for rec in _load(state_root / "production-rights.json") or []:
        # Only an actually cached content-license grant is a usable rights
        # record here. CONTENT_LICENSE_PENDING_FETCH (e.g. the third-party BSP
        # tables in 22606/22662) and any other status are explicitly excluded,
        # so a rights-blocked file can never reach synthesis.
        if rec.get("data_rights") != "CONTENT_LICENSE_COVERS_DATA":
            continue
        asset = rec.get("asset") or {}
        sha = asset.get("sha256")
        if not sha or not (state_root / "inputs" / sha).exists():
            continue
        if asset.get("filename") in RIGHTS_BLOCKED_FILENAMES:
            continue  # third-party published table; never eligible
        fresh_by_nb.setdefault(rec["notebook_id"], []).append(rec)

    candidates = inventory_report["pilot_pool"]["candidate_pool_for_new_work"]
    decisions, selected = [], []
    # The exact rights records the selected sources will be synthesized from.
    # Writing them here, from the records this gate validated, guarantees gate
    # and synthesis share one source of truth: same asset bytes, checksums,
    # filenames, notebook-relative paths and scientific schema.
    selected_rights = []
    for nid in candidates:
        decision = {"notebook_id": nid}
        try:
            verified_records = [rec["synthesis_record"] for rec in verified_by_nb.get(nid, [])]
            fresh_records = fresh_by_nb.get(nid, [])
            records = verified_records + fresh_records
            if not records:
                raise ValueError("no verified or cached content-licensed asset")
            for rec in records:
                recipes.valid_input(rec["asset"])  # rights/asset shape gate
            decision["state"] = "SELECTED"
            decision["rights_basis"] = (
                "VERIFIED" if nid in verified_by_nb else "FRESH_CONTENT_LICENSE"
            )
            selected.append(nid)
            selected_rights.extend(records)
        except (ValueError, KeyError, TypeError) as exc:
            decision["state"] = "REJECTED_PREINFERENCE"
            decision["reason"] = f"{type(exc).__name__}: {exc}"
        decisions.append(decision)
        if len(selected) >= target:
            break

    # Persist the selected rights records so phase 2 consumes exactly these.
    rights_out = run_dir / "synthesis-rights.json"
    rights_out.write_text(json.dumps(selected_rights, indent=2) + "\n")

    report = {
        "target": target,
        "selected_count": len(selected),
        "selected_notebooks": selected,
        "synthesis_rights_path": str(rights_out),
        "synthesis_rights_records": len(selected_rights),
        "decisions": decisions,
        "shortage": max(0, target - len(selected)),
    }
    (run_dir / "gate.json").write_text(json.dumps(report, indent=2) + "\n")
    return report


# --- orchestration ----------------------------------------------------------


def _synthesis_rejection_reasons(state_root, selected_ids):
    """Explicit per-source reason why synthesis produced no proposal.

    Reads the factory's synthesis-decisions.json (written by ``synthesize``),
    so an empty synthesis reports the real cause per selected notebook (e.g.
    "No supported computation with approved data provenance", a cache miss
    without authorization, or a notebook cache-hash mismatch) instead of a
    silent zero.
    """
    decisions = _load(state_root / "synthesis-decisions.json") or []
    by_id = {d.get("id"): d for d in decisions if isinstance(d, dict)}
    reasons = {}
    for nid in selected_ids:
        d = by_id.get(nid)
        if d is None:
            reasons[str(nid)] = "source not examined by synthesis"
        else:
            reasons[str(nid)] = d.get("reason") or f"state={d.get('state')}"
    return reasons


def _counts_from_ledger(ledger):
    summary = ledger.get("summary", {})
    return {
        "reference_validated": summary.get("reference_validated"),
        "evaluator_validated": summary.get("evaluator_validated"),
        "independently_solved_unique": summary.get("independently_solved_unique"),
        "final_accepted": summary.get("final_accepted"),
        "unique_after_dedup": summary.get("unique_after_dedup"),
        "duplicates": summary.get("duplicates"),
        "status_counts": summary.get("status_counts"),
    }


def _solver_rejection_categories(solver_out_dir):
    cats = Counter()
    tokens = 0
    seconds = 0.0
    root = factory.private_root(solver_out_dir) if solver_out_dir.exists() else None
    if root and root.exists():
        for rec in root.glob("*/solver-state.json"):
            data = json.loads(rec.read_text())
            for attempt in data.get("attempts", []):
                cats[attempt.get("category", "NONE")] += 1
                call = attempt.get("solve_call", {})
                tokens += call.get("tokens_used") or 0
                seconds += call.get("elapsed_seconds") or 0.0
    return dict(cats), tokens, round(seconds, 1)


def produce(args):
    state_root = factory.private_root(args.state)
    run_dir = Path(args.output).resolve()
    if ROOT not in run_dir.parents:
        raise ValueError("Production run dir must be inside this checkout")
    run_dir.mkdir(parents=True, exist_ok=True)
    pstate_path = run_dir / "production-state.json"
    pstate = _load(pstate_path) or {"phases": {}, "started": time.strftime("%Y-%m-%dT%H:%M:%SZ")}

    def checkpoint(phase, payload):
        pstate["phases"][phase] = payload
        pstate_path.write_text(json.dumps(pstate, indent=2) + "\n")

    started = time.monotonic()

    # Phase -1 — acquisition (downloads; only with --acquire). Pulls the
    # top-ranked, CC-license-preselected, not-yet-acquired sources and fetches
    # their content-licensed data into the cache, so inventory can find new
    # eligible sources. This is a bounded network step the authenticated
    # operator opts into; it performs no inference.
    if args.acquire:
        acode, aout, aerr = _python(
            "zenodo_task_factory.py",
            "acquire",
            "--state",
            state_root,
            "--limit",
            args.acquire,
            "--download-workers",
            args.workers,
        )
        rcode, rout, rerr = _python(
            "zenodo_factory_rights.py",
            "--state",
            state_root,
            "--output",
            state_root / "production-rights.json",
            "--fetch-data",
        )
        checkpoint(
            "-1_acquire",
            {
                "acquire": aout.strip(),
                "rights_fetch": rout.strip(),
                "acquire_exit": acode,
                "rights_exit": rcode,
            },
        )

    # Phase 0 — inventory (always).
    inv = inventory(state_root, run_dir)
    checkpoint("0_inventory", {k: inv[k] for k in ("acquired_unique_sources", "pilot_pool")})

    # Phase 1 — pre-inference gate (always).
    gated = gate(state_root, inv, args.target, run_dir)
    checkpoint("1_gate", {"selected": gated["selected_count"], "shortage": gated["shortage"]})

    package = (FACTORY_DIR / args.batch).resolve()
    proposals = run_dir / "proposals.json"
    selected_ids = gated["selected_notebooks"]

    if not selected_ids:
        checkpoint(
            "shortage",
            {
                "message": (
                    "No genuinely new, rights-cleared, cached-eligible source is available "
                    "for synthesis. Fetch and review more Creative-Commons sources "
                    "(rights --fetch-data) before a new pilot. Not inventing tasks."
                ),
                "content_license_pending_fetch": inv["rights"]["content_license_pending_fetch"],
            },
        )

    # Phase 2 — synthesis (inference; only with --execute and a budget).
    if args.execute and selected_ids:
        if not 1 <= args.synthesis_budget <= 200:
            raise ValueError("Synthesis needs a 1..200 call budget under --execute")
        # Use the SAME verified rights records the gate selected and persisted,
        # not the raw production-rights.json. This is the integration contract:
        # synthesis sees exactly the assets (paths, checksums, schema) that
        # inventory/gate recognized as verified file-level eligible. Using the
        # stale production-rights.json here made approved_assets empty for every
        # selected source, so synthesis produced 0 proposals with 0 model calls.
        rights_path = Path(gated["synthesis_rights_path"])
        code, out, err = _python(
            "zenodo_task_factory.py",
            "synthesize",
            "--state",
            state_root,
            "--rights",
            rights_path,
            "--model-synthesis",
            "--execute-models",
            "--inference-budget",
            args.synthesis_budget,
            "--backend-provider",
            args.provider,
            *(["--model", args.model] if args.model else []),
            "--id",
            *selected_ids,
            "--output",
            proposals,
        )
        checkpoint("2_synthesize", {"exit": code, "summary": out.strip(), "stderr": err[-400:]})
        if code != 0:
            return _finish(run_dir, pstate, started, "SYNTHESIS_FAILED")
        # Distinguish a genuinely productive synthesis from an empty one. When
        # selected, rights-cleared sources yield zero proposals, surface the
        # explicit per-source rejection reasons instead of silently finishing
        # COMPLETE with nothing produced.
        produced = _load(proposals) or []
        if not produced:
            reasons = _synthesis_rejection_reasons(state_root, selected_ids)
            checkpoint(
                "2_synthesize_empty",
                {
                    "selected_notebooks": selected_ids,
                    "proposals": 0,
                    "rejection_reasons": reasons,
                },
            )
            return _finish(run_dir, pstate, started, "NO_PROPOSALS")
    elif proposals.exists():
        checkpoint("2_synthesize", {"reused_cached_proposals": True})

    # Phase 3 — reference validation (Docker; free). Failures recorded, skipped.
    if proposals.exists() and selected_ids:
        code, out, err = _python(
            "zenodo_task_factory.py",
            "batch",
            "--state",
            state_root,
            "--recipes",
            proposals,
            "--id",
            *selected_ids,
            "--cached-only",
            "--attempts",
            args.attempts,
            "--execution-seconds",
            args.execution_seconds,
            "--execution-workers",
            args.workers,
        )
        per_task = []
        for line in out.splitlines():
            line = line.strip()
            if line.startswith("{"):
                try:
                    per_task.append(json.loads(line))
                except ValueError:
                    pass
        states = Counter(r.get("state") for r in per_task if "state" in r)
        checkpoint("3_reference", {"exit": code, "task_states": dict(states)})

        # Phase 4 — export every REFERENCE_VALIDATED candidate (guards apply).
        exported, skipped = [], []
        for recipe in _load(proposals) or []:
            task_id = recipes.task_identity(recipe)
            st = _load(state_root / "tasks" / task_id / "state.json")
            if not st or st.get("state") != "REFERENCE_VALIDATED":
                skipped.append((task_id, st.get("state") if st else "NO_STATE"))
                continue
            ecode, eo, ee = _python(
                "zenodo_task_factory.py",
                "export",
                "--state",
                state_root,
                "--output",
                package,
                "--task",
                task_id,
                "--incremental",
            )
            target_list = exported if ecode == 0 else skipped
            target_list.append((task_id, "EXPORTED" if ecode == 0 else ee[-200:]))
        checkpoint(
            "4_export",
            {
                "exported": len(exported),
                "skipped": len(skipped),
                "detail": {"exported": exported, "skipped": skipped},
            },
        )

    # Phase 5 — Stage G evaluator (Docker; free) if the package exists.
    if package.exists() and (package / "candidates.json").exists():
        eval_dir = ROOT / "experiments/runs" / f"evaluator_stageG_{args.batch}"
        code, out, err = _python(
            "zenodo_factory_evaluator.py", "--package", package, "--output", eval_dir
        )
        checkpoint("5_evaluate", {"exit": code, "summary": out.strip().splitlines()[-4:]})

    # Phase 6 — Stage H blinded solver (inference; only with --execute).
    solver_dir = ROOT / "experiments/runs" / f"solver_stageH_{args.batch.replace('-', '')}"
    if args.execute and package.exists() and (package / "candidates.json").exists():
        if not 1 <= args.solve_budget <= 500:
            raise ValueError("Solving needs a 1..500 call budget under --execute")
        code, out, err = _python(
            "zenodo_factory_solver.py",
            "--package",
            package,
            "--output",
            solver_dir,
            "--execute",
            "--budget",
            args.solve_budget,
            "--max-attempts",
            args.max_attempts,
            "--reasoning",
            args.reasoning,
        )
        checkpoint("6_solve", {"exit": code, "summary": out.strip().splitlines()[-8:]})

    # Phase 7 — honest final ledger (free, always).
    code, out, err = _python("zenodo_factory_final.py")
    ledger = _load(ROOT / "reports/final-acceptance.json") or {}
    checkpoint("7_ledger", _counts_from_ledger(ledger))

    # Distinguish a run that actually produced/validated new candidates from one
    # that selected sources but produced nothing new. A COMPLETE with zero
    # cached proposals this run is reported as NO_PROPOSALS so the pilot is never
    # read as productive when it produced nothing.
    this_run_proposals = _load(proposals) or [] if proposals.exists() else []
    if selected_ids and not this_run_proposals:
        return _finish(run_dir, pstate, started, "NO_PROPOSALS", solver_dir, ledger)
    return _finish(run_dir, pstate, started, "COMPLETE", solver_dir, ledger)


def _finish(run_dir, pstate, started, status, solver_dir=None, ledger=None):
    reject_cats, tokens, seconds = ({}, 0, 0.0)
    if solver_dir is not None:
        reject_cats, tokens, seconds = _solver_rejection_categories(solver_dir)
    report = {
        "status": status,
        "elapsed_seconds": round(time.monotonic() - started, 1),
        "counts": _counts_from_ledger(ledger) if ledger else None,
        "solver": {
            "rejection_categories": reject_cats,
            "tokens_used": tokens,
            "solve_seconds": seconds,
        },
        "phases": pstate["phases"],
    }
    (run_dir / "production-report.json").write_text(json.dumps(report, indent=2) + "\n")
    headline = {k: report[k] for k in ("status", "counts", "solver", "elapsed_seconds")}
    print(json.dumps(headline, indent=2))
    return 0


def main():
    p = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    p.add_argument("--state", type=Path, default=factory.DEFAULT)
    p.add_argument("--output", required=True, help="Production run dir (in-checkout)")
    p.add_argument("--batch", required=True, help="Delivery package name, e.g. batch-07")
    p.add_argument("--target", type=int, default=30, help="Pilot size target (20-50 typical)")
    p.add_argument(
        "--acquire",
        type=int,
        default=0,
        choices=range(0, 41),
        metavar="0-40",
        help="Download N top-ranked CC-preselected sources + fetch their data first",
    )
    p.add_argument("--execute", action="store_true", help="Allow inference (phases 2 and 6)")
    p.add_argument("--provider", choices=("cli", "swissai"), default="swissai")
    p.add_argument("--model", default=None)
    p.add_argument("--synthesis-budget", type=int, default=0)
    p.add_argument("--solve-budget", type=int, default=0)
    p.add_argument("--attempts", type=int, default=2, choices=range(1, 5), metavar="1-4")
    p.add_argument("--max-attempts", type=int, default=1, choices=range(1, 4), metavar="1-3")
    p.add_argument("--workers", type=int, default=2, choices=range(1, 5), metavar="1-4")
    p.add_argument(
        "--execution-seconds", type=int, default=40, choices=range(1, 61), metavar="1-60"
    )
    p.add_argument("--reasoning", default="medium", choices=("minimal", "low", "medium", "high"))
    args = p.parse_args()
    return produce(args)


if __name__ == "__main__":
    raise SystemExit(main())
