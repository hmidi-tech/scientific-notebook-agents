#!/usr/bin/env python3
"""Persistent, resumable campaign controller for the Zenodo task factory.

This is the *multi-wave* driver the mission asks for. It does not re-implement
any stage and it does not duplicate the single-wave orchestrator: it imports
``zenodo_production.produce`` (which itself chains the existing acquisition,
rights, synthesis, reference, evaluator, dedup, solver and ledger stages) and
runs it wave after wave toward a cumulative FINAL_ACCEPTED target, under hard
resource ceilings, with an atomic, resumable campaign checkpoint.

What it adds over ``zenodo_production.py`` (one wave):

* A cumulative target read from the authoritative ledger
  (``reports/final-acceptance.json``), never a per-wave count and never a
  fabricated number.
* Hard campaign ceilings: wall-clock, combined NEW synthesis API requests and
  NEW independent solver attempts. A wave is only launched if its budget fits
  under the remaining ceiling; otherwise the campaign stops cleanly.
* Capability preflight: Swiss AI key, Codex login and Docker are probed once
  per wave. If external synthesis/solving is unavailable or unauthorized, the
  wave runs the *offline* stages only (inventory, gate, reference on any cached
  proposals, evaluator, dedup, ledger) and the campaign records a precise
  BLOCKED reason and a blocked queue instead of pretending to produce.
* Auto-scaling wave sizes (10 -> 25 -> 50 -> 100, bounded) with a zero-progress
  stop rule, so a route that cannot produce is abandoned rather than looped.
* An atomic campaign checkpoint (``campaign-state.json`` written via a temp
  file + os.replace) plus an append-only ``campaign-log.jsonl`` event stream,
  so the campaign resumes after a crash or a closed Kiro session without any
  conversation history, and never double-spends a completed wave.
* Read-only ``status`` and a ``--dry-run`` planner that spend nothing.

Nothing here contacts a model. Real inference happens only inside ``produce``
when a wave is launched with ``--execute`` and a positive budget that fits the
ceiling. Without ``--execute`` the controller plans and reports honestly and
performs zero inference, exactly like the single-wave tool.

Exact resume command (printed at every exit) re-runs this same controller
against the same ``--campaign-dir``; completed waves are skipped by checkpoint.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts import zenodo_auto_verify as auto_verify  # noqa: E402
from scripts import zenodo_production as prod  # noqa: E402

LEDGER = ROOT / "reports" / "final-acceptance.json"

# Default local ceilings. These are *proposed* local limits, not proof of
# provider quota or authorization to incur paid charges. Lower them freely.
DEFAULTS = {
    "target": 1000,
    "wall_clock_seconds": 12 * 3600,
    "max_synthesis_requests": 400,
    "max_solver_attempts": 1200,
    "repair_attempts_per_candidate": 2,
    "workers": 4,
    "model_concurrency": 1,
    "codex_concurrency": 1,
    "max_plans_per_response": 4,
    "wave_sizes": [10, 25, 50, 100],
}


# --------------------------------------------------------------------------- #
# Atomic checkpoint helpers
# --------------------------------------------------------------------------- #
def _atomic_write_json(path: Path, obj: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, indent=2, sort_keys=True) + "\n")
    os.replace(tmp, path)


def _append_jsonl(path: Path, event: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a") as fh:
        fh.write(json.dumps(event, sort_keys=True) + "\n")


def _load_json(path: Path):
    try:
        return json.loads(path.read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        return None


class CampaignLockError(RuntimeError):
    """Raised when another controller already holds the campaign lock."""


class _CampaignLock:
    """Single-controller lock over a campaign directory (fix #3).

    Uses an exclusive ``flock`` on ``campaign.lock`` plus a PID stamp, so two
    ``run`` invocations against the same ``--campaign-dir`` cannot spend budget
    concurrently. A crashed controller's lock is released by the OS when its
    file handle closes, so a resume after a crash is never falsely blocked.
    """

    def __init__(self, campaign_dir: Path):
        self.path = campaign_dir / "campaign.lock"
        self._fh = None

    def __enter__(self):
        import fcntl

        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._fh = self.path.open("a+")
        try:
            fcntl.flock(self._fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            self._fh.close()
            self._fh = None
            raise CampaignLockError(
                f"Another controller holds {self.path}. Stop it before resuming."
            ) from exc
        self._fh.seek(0)
        self._fh.truncate()
        self._fh.write(json.dumps({"pid": os.getpid(), "ts": time.time()}))
        self._fh.flush()
        return self

    def __exit__(self, *exc):
        if self._fh is not None:
            import fcntl

            fcntl.flock(self._fh, fcntl.LOCK_UN)
            self._fh.close()
            self._fh = None
        return False


# --------------------------------------------------------------------------- #
# Authoritative cumulative count (never fabricated)
# --------------------------------------------------------------------------- #
def accepted_total(ledger_path: Path | None = None) -> int:
    """Read FINAL_ACCEPTED from the authoritative ledger. 0 if absent.

    ``ledger_path`` defaults to the module-level ``LEDGER`` resolved at call
    time, so tests (and a relocated checkout) can repoint it.
    """
    if ledger_path is None:
        ledger_path = LEDGER
    ledger = _load_json(ledger_path) or {}
    summary = ledger.get("summary", {})
    value = summary.get("final_accepted")
    if isinstance(value, int):
        return value
    # Fall back to counting FINAL_ACCEPTED tasks if the summary is missing.
    tasks = ledger.get("tasks", [])
    return sum(
        1 for t in tasks if isinstance(t, dict) and t.get("acceptance_status") == "FINAL_ACCEPTED"
    )


# --------------------------------------------------------------------------- #
# Capability preflight (what the environment actually permits this session)
# --------------------------------------------------------------------------- #
@dataclass
class Capabilities:
    docker: bool = False
    swissai_key: bool = False
    swissai_base_url: bool = False
    codex_login: bool = False
    notes: list[str] = field(default_factory=list)

    @property
    def can_synthesize_swissai(self) -> bool:
        return self.swissai_key and self.swissai_base_url

    @property
    def can_solve_codex(self) -> bool:
        return self.codex_login


def probe_capabilities(*, probe_codex: bool = True) -> Capabilities:
    cap = Capabilities()
    cap.docker = shutil.which("docker") is not None
    cap.swissai_key = bool(os.environ.get("SWISSAI_RESEARCH_API_KEY"))
    cap.swissai_base_url = bool(os.environ.get("SWISSAI_BASE_URL"))
    if probe_codex and shutil.which("codex") is not None:
        try:
            res = subprocess.run(
                ["codex", "login", "status"],
                capture_output=True,
                text=True,
                timeout=25,
            )
            combined = (res.stdout or "") + (res.stderr or "")
            cap.codex_login = res.returncode == 0 and "Logged in" in combined
        except (subprocess.TimeoutExpired, OSError) as exc:  # pragma: no cover
            cap.notes.append(f"codex probe failed: {type(exc).__name__}")
    if not cap.docker:
        cap.notes.append("docker not found: reference/evaluator Docker stages blocked")
    if not cap.can_synthesize_swissai:
        cap.notes.append(
            "Swiss AI synthesis unavailable (SWISSAI_RESEARCH_API_KEY or "
            "SWISSAI_BASE_URL not set): Route B inference blocked this session"
        )
    if not cap.codex_login:
        cap.notes.append("Codex not logged in: Stage H independent solving blocked")
    return cap


# --------------------------------------------------------------------------- #
# Campaign state
# --------------------------------------------------------------------------- #
def _fresh_state(args) -> dict:
    return {
        "campaign_id": args.campaign_dir.name,
        "target": args.target,
        "started_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "ceilings": {
            "wall_clock_seconds": args.wall_clock_seconds,
            "max_synthesis_requests": args.max_synthesis_requests,
            "max_solver_attempts": args.max_solver_attempts,
        },
        "accepted_at_start": accepted_total(),
        "spent": {"synthesis_requests": 0, "solver_attempts": 0, "wall_clock_seconds": 0.0},
        "waves": [],  # one record per launched wave (idempotent key = batch name)
        "status": "RUNNING",
        "blocked": None,
    }


def _load_state(args) -> dict:
    existing = _load_json(args.campaign_dir / "campaign-state.json")
    if existing is None:
        return _fresh_state(args)
    # Resume: keep the ceilings/target the campaign was created with, but refresh
    # the live accepted count so progress is read from the authoritative ledger.
    existing.setdefault("blocked", None)
    return existing


def _completed_batches(state: dict) -> set[str]:
    return {w["batch"] for w in state["waves"] if w.get("completed")}


# --------------------------------------------------------------------------- #
# Wave planning
# --------------------------------------------------------------------------- #
def _next_wave_size(state: dict, wave_sizes: list[int]) -> int:
    launched = len(state["waves"])
    if launched < len(wave_sizes):
        return wave_sizes[launched]
    return wave_sizes[-1]


def _wave_batch_name(campaign_id: str, index: int) -> str:
    # Campaign waves are delivered under a campaign-namespaced package name so
    # they (a) never overwrite the committed batch-01..15 packages and (b) never
    # collide with waves from a different campaign directory. The final ledger's
    # discover_packages() matches the ``campaign-*`` glob.
    safe = "".join(c if c.isalnum() else "-" for c in campaign_id).strip("-") or "run"
    return f"campaign-{safe}-wave-{index:03d}"


def _build_produce_args(
    args,
    *,
    batch: str,
    output: Path,
    target: int,
    synthesis_budget: int,
    solve_budget: int,
    execute: bool,
    acquire: int = 0,
) -> SimpleNamespace:
    """Construct the exact argument object ``zenodo_production.produce`` expects."""
    return SimpleNamespace(
        state=args.state,
        output=str(output),
        batch=batch,
        target=target,
        acquire=acquire,
        execute=execute,
        repair=args.repair,
        provider=args.provider,
        model=args.model,
        synthesis_budget=synthesis_budget,
        solve_budget=solve_budget,
        attempts=args.repair_attempts_per_candidate,
        max_attempts=min(args.repair_attempts_per_candidate, 3),
        workers=args.workers,
        execution_seconds=args.execution_seconds,
        reasoning=args.reasoning,
    )


# --------------------------------------------------------------------------- #
# Blocked-queue emission (the honest fallback when inference is unavailable)
# --------------------------------------------------------------------------- #
def write_blocked_queue(args, cap: Capabilities, wave_dir: Path) -> dict:
    """Emit a precise blocked queue from the offline inventory/gate outputs.

    This runs the single-wave orchestrator WITHOUT ``--execute`` so it performs
    zero inference, then reads the inventory it produced to report exactly which
    sources are rights-cleared, which are pending data-rights review and why the
    campaign cannot proceed to synthesis in this environment.
    """
    produce_args = _build_produce_args(
        args,
        batch="offline-inventory-probe",
        output=wave_dir,
        target=args.target,
        synthesis_budget=0,
        solve_budget=0,
        execute=False,
    )
    prod.produce(produce_args)
    inv = _load_json(wave_dir / "inventory.json") or {}
    gate = _load_json(wave_dir / "gate.json") or {}
    queue = {
        "reason": "INFERENCE_UNAVAILABLE",
        "capabilities": {
            "docker": cap.docker,
            "swissai_synthesis": cap.can_synthesize_swissai,
            "codex_solving": cap.can_solve_codex,
            "notes": cap.notes,
        },
        "accepted_total": accepted_total(),
        "target": args.target,
        "shortage": max(0, args.target - accepted_total()),
        "queue_counts": (inv.get("queues") or {}).get("counts"),
        "candidate_pool_for_new_work": inv.get("pilot_pool", {}).get("candidate_pool_for_new_work"),
        "selected_rights_cleared": gate.get("selected_notebooks"),
        "next_action": (
            "Export SWISSAI_RESEARCH_API_KEY (operator terminal) to unblock "
            "Route B synthesis, and/or obtain supervisor data-rights decisions "
            "for the pending repositories in docs/RIGHTS_REVIEW_QUEUE.md. Then "
            "re-run the resume command."
        ),
    }
    _atomic_write_json(args.campaign_dir / "blocked-queue.json", queue)
    return queue


# --------------------------------------------------------------------------- #
# Rich-plan V2 production route (prepare -> propose -> compile)
# --------------------------------------------------------------------------- #
class RichV2Blocked(RuntimeError):
    """Raised when the rich-v2 route cannot proceed for a genuine reason."""

    def __init__(self, reason: str, detail: dict):
        super().__init__(reason)
        self.reason = reason
        self.detail = detail


def _rich_v2_args(args, *, run_dir: Path, ids, confirm_external, ceiling):
    """Build the argument namespace the zenodo_rich_plans_v2 stages expect."""
    return SimpleNamespace(
        state=args.state.resolve(),
        run=run_dir.resolve(),
        rights=[Path(p).resolve() for p in args.rich_rights],
        id=list(ids) if ids else None,
        ceiling=ceiling,
        confirm_external=confirm_external,
    )


def run_rich_v2_route(
    args, *, wave_dir: Path, authorized_ids, new_calls: int, cap: Capabilities, log_path: Path
):
    """Drive prepare -> propose -> compile and return compiled recipes.

    Per-source authorization (fix #3): only notebook ids in ``authorized_ids``
    are prepared and proposed. A global ``--confirm-external`` never authorizes
    an unlisted or rights-pending source; prepare's own RIGHTS gate still
    applies, and propose is only reached for explicitly authorized ids.

    Offline/no-key (this session): prepare and compile run locally with zero
    external calls; propose is reached only when a key is present AND the source
    is authorized. If a recorded ``responses/`` directory already exists for the
    authorized ids (a prior authorized session), compile reuses it.
    """
    from scripts import zenodo_rich_plans_v2 as richv2

    run_dir = wave_dir / "rich-v2"
    run_dir.mkdir(parents=True, exist_ok=True)

    if not authorized_ids:
        raise RichV2Blocked(
            "NO_AUTHORIZED_RICH_SOURCES",
            {
                "note": "The rich-v2 route needs explicit per-source authorization "
                "(--rich-authorized-id). A global flag does not authorize "
                "unlisted or pending sources.",
            },
        )
    if not args.rich_rights:
        raise RichV2Blocked(
            "NO_RICH_RIGHTS_FILES",
            {
                "note": "Provide reviewed rights files via --rich-rights.",
            },
        )

    # Stage 1: prepare (local, zero external calls). Builds bounded payloads and
    # applies the per-record RIGHTS gate. If a recorded context+response set is
    # already present (a prior authorized session or an operator-provided
    # recorded pilot), reuse it intact so the recorded response's context digest
    # still matches — re-running prepare against a since-changed state would
    # invalidate the recorded response. This is also correct resumability.
    responses_dir = run_dir / "responses"
    have_responses = responses_dir.exists() and any(responses_dir.glob("*.json"))
    contexts_present = (run_dir / "contexts.json").exists()
    if contexts_present and have_responses:
        prep = _load_json(run_dir / "prepare-report.json") or {}
        contexts = _load_json(run_dir / "contexts.json") or []
        prepared_ids = {c["payload"]["notebook_id"] for c in contexts}
        _append_jsonl(
            log_path,
            {"event": "rich_prepare_reused", "ids": sorted(prepared_ids), "ts": time.time()},
        )
    else:
        prep_args = _rich_v2_args(
            args, run_dir=run_dir, ids=authorized_ids, confirm_external=False, ceiling=0
        )
        richv2.prepare(prep_args)
        prep = _load_json(run_dir / "prepare-report.json") or {}
        prepared_ids = set(prep.get("ids", []))
        _append_jsonl(
            log_path,
            {
                "event": "rich_prepare",
                "ids": sorted(prepared_ids),
                "excluded": prep.get("excluded", [])[:10],
                "ts": time.time(),
            },
        )
    if not prepared_ids:
        raise RichV2Blocked(
            "RICH_PREPARE_EMPTY",
            {
                "note": "No authorized source produced a bounded, rights-cleared "
                "payload (see prepare-report excluded reasons).",
                "excluded": prep.get("excluded", []),
            },
        )

    # Stage 2: propose (external). Only when a key is present and the campaign
    # is explicitly authorized for external inference; otherwise reuse any
    # recorded responses from a prior authorized session (resumable), and if
    # none exist, stop with a precise blocker rather than fabricate.
    if cap.can_synthesize_swissai and args.confirm_external and new_calls > 0:
        reserved_before = reserved_synthesis_calls(args.state)
        ceiling = reserved_before + min(new_calls, 24)  # V2 enforces +24 window
        prop_args = _rich_v2_args(
            args,
            run_dir=run_dir,
            ids=sorted(prepared_ids & set(authorized_ids)),
            confirm_external=True,
            ceiling=ceiling,
        )
        _append_jsonl(
            log_path,
            {
                "event": "rich_propose",
                "ceiling": ceiling,
                "reserved_before": reserved_before,
                "ts": time.time(),
            },
        )
        richv2.propose(prop_args)
    elif not have_responses:
        raise RichV2Blocked(
            "RICH_PROPOSE_NOT_AUTHORIZED_OR_NO_KEY",
            {
                "note": "propose requires a Swiss AI key AND --confirm-external AND "
                "a positive new-call budget. No recorded responses to reuse.",
                "prepared_ids": sorted(prepared_ids),
            },
        )

    # Stage 3: compile (local, zero external calls). Validates plans against the
    # prepared context and emits reviewed_program recipes, SCIENTIFIC_REVIEW_PENDING.
    comp_args = _rich_v2_args(
        args, run_dir=run_dir, ids=sorted(prepared_ids), confirm_external=False, ceiling=0
    )
    richv2.compile_candidates(comp_args)
    report = _load_json(run_dir / "compile-report.json") or {}
    recipes = _load_json(run_dir / "recipes-pending-review.json") or []
    _append_jsonl(
        log_path,
        {
            "event": "rich_compile",
            "compiled": report.get("compiled"),
            "rejected": len(report.get("rejected", [])),
            "task_ids": report.get("task_ids", []),
            "ts": time.time(),
        },
    )
    return recipes, report


class SourceGroundedBlocked(RuntimeError):
    """Raised when the source-grounded route cannot proceed for a genuine reason."""

    def __init__(self, reason: str, detail: dict):
        super().__init__(reason)
        self.reason = reason
        self.detail = detail


def run_source_grounded_route(args, *, wave_dir: Path, authorized_ids, log_path: Path):
    """Drive the POSEIDON-inspired source-grounded extraction route.

    This route is fully offline: it reads the original notebook cells and the
    checksum-pinned original datasets from the phase-2 cache, emits
    curator-reviewed source-derived ``reviewed_program`` recipes, and
    cross-checks each against an independent oracle. It makes zero external
    model calls and submits no remote jobs, so it needs no ``--confirm-external``.

    Only notebook ids that both carry a registered source seed and appear in
    ``authorized_ids`` are built. Rights are read from the reviewed rights
    files; a source without reviewed data rights is skipped, never invented.
    """
    from scripts import zenodo_source_grounded as seeded

    run_dir = wave_dir / "source-grounded"
    run_dir.mkdir(parents=True, exist_ok=True)

    registered = set(seeded.SEEDS)
    selected = sorted(set(authorized_ids) & registered) if authorized_ids else sorted(registered)
    if not selected:
        raise SourceGroundedBlocked(
            "NO_REGISTERED_SOURCE_SEEDS",
            {
                "note": "No requested notebook id has a registered source-grounded "
                "seed. Register a reviewed seed in "
                "src/scientific_notebook_agents/source_grounded/ first.",
                "registered": sorted(registered),
                "requested": sorted(authorized_ids),
            },
        )
    rights = [Path(p).resolve() for p in (args.rich_rights or [])]
    if not rights:
        # Fall back to the reviewed phase-2 rights ledger used by prior batches.
        rights = [ROOT / "experiments/runs/automated_mass_production_v2/rights_v2.json"]

    gen_args = SimpleNamespace(run=run_dir.resolve(), rights=rights, id=selected)
    seeded.generate(gen_args)
    report = _load_json(run_dir / "generate-report.json") or {}
    recipes = _load_json(run_dir / "recipes.json") or []
    _append_jsonl(
        log_path,
        {
            "event": "source_grounded_generate",
            "seeds": report.get("seeds", []),
            "cross_checked": report.get("cross_checked", []),
            "errors": report.get("errors", []),
            "ts": time.time(),
        },
    )
    if not recipes:
        raise SourceGroundedBlocked(
            "SOURCE_GROUNDED_EMPTY",
            {
                "note": "No source-grounded recipe was produced; see generate-report "
                "errors (missing cached original dataset, rights, or source).",
                "errors": report.get("errors", []),
            },
        )
    return recipes, report


def _scientific_review_gate(recipes, args, log_path: Path):
    """Return (released_by_human_signoff, remaining) using --rich-reviewed-id.

    Explicit human sign-off always releases a candidate regardless of the
    automated verdict. Used inside the non-blocking queue below.
    """
    from scripts import zenodo_factory_recipes as recipes_mod

    reviewed = set(args.rich_reviewed_id or [])
    released, remaining = [], []
    for rec in recipes:
        tid = recipes_mod.task_identity(rec)
        if tid in reviewed:
            released.append(rec)
        else:
            remaining.append(rec)
    return released, remaining


def _non_blocking_review(recipes, run_dir: Path, args, log_path: Path):
    """Non-blocking automated verification queue (objective 1).

    Releases a candidate into the downstream stages when EITHER:
      * it has an explicit human --rich-reviewed-id sign-off, OR
      * the documented automated protocol (zenodo_auto_verify) returns
        AUTO_VERIFIED and automated advancement is enabled (--auto-verify).

    Ambiguous candidates (PENDING_REVIEW) are returned in the report for the
    persistent review queue; they never stop the campaign. All scientific and
    rights gates downstream still apply.
    """
    from scripts import zenodo_factory_recipes as recipes_mod

    human_released, remaining = _scientific_review_gate(recipes, args, log_path)
    report = auto_verify.verify_batch(remaining, run_dir)
    auto_ids = set(report["auto_verified"]) if args.auto_verify else set()
    released = list(human_released)
    released_ids = {recipes_mod.task_identity(r) for r in human_released}
    for rec in remaining:
        tid = recipes_mod.task_identity(rec)
        if tid in auto_ids and tid not in released_ids:
            released.append(rec)
            released_ids.add(tid)
    report["human_signoff"] = sorted(released_ids - auto_ids)
    report["released"] = sorted(released_ids)
    report["auto_advanced"] = sorted(auto_ids & released_ids)
    report["auto_verify_enabled"] = bool(args.auto_verify)
    _append_jsonl(
        log_path,
        {
            "event": "non_blocking_review",
            "released": report["released"],
            "auto_verified": report["auto_verified"],
            "pending_review": report["pending_review"],
            "auto_verify_enabled": bool(args.auto_verify),
            "ts": time.time(),
        },
    )
    return released, report


def _record_review_queue(campaign_dir: Path, report: dict):
    """Persist the automated-verification verdicts to an append-only queue.

    Pending candidates accumulate here with their exact checks so a human can
    review them later and release them with --rich-reviewed-id, without losing
    any work. The file is the single review ledger for the campaign.
    """
    queue_path = campaign_dir / "review-queue.jsonl"
    for v in report.get("verdicts", []):
        _append_jsonl(queue_path, {"ts": time.time(), **v})
    # Also keep a current snapshot for quick inspection.
    _atomic_write_json(
        campaign_dir / "review-queue-latest.json",
        {
            "protocol": report.get("protocol"),
            "auto_verified": report.get("auto_verified"),
            "pending_review": report.get("pending_review"),
            "rejected": report.get("rejected"),
            "released": report.get("released"),
        },
    )


# Read-only cache subdirectories a wave shares with the committed state. The
# wave gets its own writable ``tasks`` so a recompiled recipe never collides
# with a stale manifest from a prior run (the factory's own "Select a fresh
# state directory" guidance). This resolves the 18913 replay export failure.
_SHARED_CACHE_DIRS = (
    "inputs",
    "notebooks",
    "sources",
    "licenses",
    "license-receipts",
    "model-synthesis-cache",
)
_SHARED_CACHE_FILES = (
    "production-rights.json",
    "phase2-assets.json",
    "blocked-proposals.json",
    "phase2-assets.backup-20261206-071928.json",
)


def build_wave_state_mirror(state_root: Path, wave_dir: Path) -> Path:
    """Create a per-wave state dir: symlinked read-only caches + fresh tasks.

    Returns a directory under ``experiments/runs`` (so factory.private_root
    accepts it) that mirrors the shared caches by symlink (no data copied) and
    owns a fresh ``tasks`` directory. A recipe validated here writes its own
    manifest, carrying its output_schema, free of any stale manifest.
    """
    mirror = (wave_dir / "state").resolve()
    mirror.mkdir(parents=True, exist_ok=True)
    src = prod.factory.private_root(state_root)
    for name in _SHARED_CACHE_DIRS:
        target = src / name
        link = mirror / name
        if target.exists() and not link.exists():
            link.symlink_to(target)
    for name in _SHARED_CACHE_FILES:
        f = src / name
        link = mirror / name
        if f.exists() and not link.exists():
            link.symlink_to(f)
    (mirror / "tasks").mkdir(exist_ok=True)
    return mirror


# --------------------------------------------------------------------------- #
# Main campaign loop
# --------------------------------------------------------------------------- #
def run_campaign(args) -> int:
    args.campaign_dir.mkdir(parents=True, exist_ok=True)
    try:
        with _CampaignLock(args.campaign_dir):
            return _run_campaign_locked(args)
    except CampaignLockError as exc:
        print(json.dumps({"status": "LOCKED", "error": str(exc)}, indent=2))
        return 2


def _run_campaign_locked(args) -> int:
    state = _load_state(args)
    state_path = args.campaign_dir / "campaign-state.json"
    log_path = args.campaign_dir / "campaign-log.jsonl"
    started = time.monotonic()
    prior_wall = state["spent"].get("wall_clock_seconds", 0.0)

    cap = probe_capabilities(probe_codex=not args.no_codex_probe)
    _append_jsonl(
        log_path,
        {
            "event": "preflight",
            "capabilities": {
                "docker": cap.docker,
                "swissai": cap.can_synthesize_swissai,
                "codex": cap.can_solve_codex,
                "notes": cap.notes,
                "ts": time.time(),
            },
        },
    )

    def checkpoint(status: str | None = None, blocked=None):
        state["spent"]["wall_clock_seconds"] = round(prior_wall + time.monotonic() - started, 1)
        state["accepted_now"] = accepted_total()
        if status is not None:
            state["status"] = status
        if blocked is not None:
            state["blocked"] = blocked
        _atomic_write_json(state_path, state)

    checkpoint()
    resume_cmd = exact_resume_command(args)

    # Capability gate: can we run any inference-producing wave at all?
    inference_available = cap.can_synthesize_swissai or (
        # a cached-proposal reference/eval/dedup pass needs no inference, but a
        # *new* candidate needs synthesis; Route A deterministic recipes need no
        # key but need reviewed rights, measured by the inventory below.
        False
    )

    # For the rich-v2 route, "inference available" also covers the offline
    # compile-from-recorded-responses path, which makes no external call.
    rich_v2 = args.synthesis_route == "rich-v2"
    # The source-grounded route is fully offline (no external model call, no
    # remote submission); it is exempt from the inference-availability and
    # external-authorization gates below.
    source_grounded = args.synthesis_route == "source-grounded"
    offline_route = rich_v2 or source_grounded

    if args.dry_run:
        plan = plan_only(args, state, cap)
        _atomic_write_json(args.campaign_dir / "plan.json", plan)
        checkpoint(status="DRY_RUN")
        _print_summary(state, cap, resume_cmd, plan=plan)
        return 0

    if not inference_available and not args.offline_ok and not offline_route:
        # Honest fallback (mission section 6): continue with eligible offline
        # stages and produce a precise blocked queue rather than fake production.
        wave_dir = args.campaign_dir / "offline-inventory"
        queue = write_blocked_queue(args, cap, wave_dir)
        _append_jsonl(
            log_path,
            {
                "event": "blocked",
                "reason": queue["reason"],
                "shortage": queue["shortage"],
                "ts": time.time(),
            },
        )
        checkpoint(status="BLOCKED", blocked=queue["reason"])
        _print_summary(state, cap, resume_cmd, blocked=queue)
        return 0

    # Fix #7 — rights/authorization gate for EXTERNAL inference. Technical
    # delivery eligibility (data_rights in the rights ledger) does NOT imply
    # permission to transmit source material to an external hosted model. A
    # live Swiss AI synthesis wave (template route) requires the operator's
    # explicit ``--confirm-external`` attestation. Without it we never send
    # data; we stop with a precise reason. The rich-v2 route applies its own
    # per-source authorization at propose time (below), so it is exempt here.
    external_provider = args.provider == "swissai"
    if (
        external_provider
        and not offline_route
        and cap.can_synthesize_swissai
        and not args.confirm_external
    ):
        reason = "EXTERNAL_INFERENCE_NOT_AUTHORIZED"
        detail = {
            "reason": reason,
            "note": (
                "A Swiss AI key is present, but sending approved source material "
                "to an external model requires explicit --confirm-external "
                "authorization. The committed rights files grant delivery "
                "eligibility (data_rights), not external-inference permission."
            ),
            "next_action": (
                "Re-run the resume command adding --confirm-external once the "
                "processing context is authorized."
            ),
            "accepted_total": accepted_total(),
            "shortage": max(0, args.target - accepted_total()),
        }
        _atomic_write_json(args.campaign_dir / "authorization-required.json", detail)
        _append_jsonl(log_path, {"event": "blocked", "reason": reason, "ts": time.time()})
        checkpoint(status="BLOCKED", blocked=reason)
        _print_summary(state, cap, resume_cmd, blocked=detail)
        return 0

    # Fix #5/#7 — the rich-v2 route sends source cells externally ONLY at the
    # propose stage. Require --confirm-external only when a live propose would
    # actually happen (key present). Offline compile-from-recorded-responses
    # makes no external call and needs no confirmation; per-source authorization
    # (--rich-authorized-id) is still enforced inside the route.
    if rich_v2 and cap.can_synthesize_swissai and not args.confirm_external:
        reason = "RICH_V2_NOT_AUTHORIZED"
        detail = {
            "reason": reason,
            "note": (
                "A Swiss AI key is present, so the rich-v2 propose stage "
                "would transmit approved source cells externally. This "
                "requires --confirm-external AND explicit "
                "--rich-authorized-id selection."
            ),
            "next_action": "Re-run with --confirm-external and --rich-authorized-id.",
        }
        _atomic_write_json(args.campaign_dir / "authorization-required.json", detail)
        checkpoint(status="BLOCKED", blocked=reason)
        _print_summary(state, cap, resume_cmd, blocked=detail)
        return 0

    # Inference-capable path: run waves until target or a ceiling/stop rule.
    # Entering productive mode: clear any stale BLOCKED marker from a prior
    # offline session so a resumed, now-authorized campaign is not mislabelled.
    if state.get("blocked"):
        _append_jsonl(
            log_path, {"event": "clear_stale_blocker", "was": state["blocked"], "ts": time.time()}
        )
        state["blocked"] = None
    state["status"] = "RUNNING"
    checkpoint()

    zero_progress_streak = 0
    while True:
        completed = _completed_batches(state)
        current = accepted_total()
        if current >= args.target:
            checkpoint(status="TARGET_REACHED")
            break
        if state["spent"]["wall_clock_seconds"] >= args.wall_clock_seconds:
            checkpoint(status="WALL_CLOCK_REACHED")
            break
        if state["spent"]["synthesis_requests"] >= args.max_synthesis_requests:
            checkpoint(status="SYNTHESIS_BUDGET_REACHED")
            break

        # The next wave index is one past the highest completed wave, so a
        # resumed campaign never re-runs a finished wave and never spins on a
        # completed batch name (the previous `continue` looped forever).
        wave_index = len(state["waves"]) + 1
        batch = _wave_batch_name(state["campaign_id"], wave_index)
        if batch in completed:
            # Defensive: a duplicate record should not exist, but if it does,
            # advance past it rather than loop.
            state["waves"].append(
                {
                    "wave": wave_index,
                    "batch": batch,
                    "status": "ALREADY_COMPLETED",
                    "completed": True,
                    "gained": 0,
                }
            )
            continue
        size = _next_wave_size(state, args.wave_sizes)

        # Fix #1 — translate the per-wave NEW-call budget into a CUMULATIVE
        # ceiling. The factory's reservation ledger only grows and
        # `_reserve_inference` refuses once `reserved >= ceiling`. Passing the
        # per-wave size as the ceiling (the old behaviour) made the ledger's
        # historical `reserved` count exhaust the ceiling immediately, so a wave
        # got `size - reserved` calls (often 0). We read the authoritative
        # reserved count and set ceiling = reserved_before + new_calls.
        reserved_before = reserved_synthesis_calls(args.state)
        remaining_campaign = args.max_synthesis_requests - state["spent"]["synthesis_requests"]
        new_calls = max(0, min(size, remaining_campaign))
        # The factory caps a single synthesize invocation's ceiling at 200, so
        # the cumulative ceiling cannot exceed that; shrink this wave's new
        # calls to fit. A campaign beyond 200 cumulative live calls must raise
        # the factory cap deliberately; we never silently exceed it.
        max_new_this_wave = max(0, args.factory_call_cap - reserved_before)
        new_calls = min(new_calls, max_new_this_wave)
        # The rich-v2 and source-grounded routes may legitimately make zero NEW
        # live calls (rich-v2 reuses recorded responses; source-grounded is
        # fully offline). Only the template route treats a zero new-call budget
        # as a hard stop.
        if new_calls < 1 and args.synthesis_route not in ("rich-v2", "source-grounded"):
            cause = (
                "SYNTHESIS_BUDGET_REACHED" if remaining_campaign < 1 else "FACTORY_CALL_CAP_REACHED"
            )
            checkpoint(status=cause)
            _append_jsonl(
                log_path,
                {
                    "event": "stop",
                    "cause": cause,
                    "reserved_before": reserved_before,
                    "ts": time.time(),
                },
            )
            break
        cumulative_ceiling = reserved_before + new_calls

        remaining_solve = args.max_solver_attempts - state["spent"]["solver_attempts"]
        solve_budget = max(0, min(size, remaining_solve)) if cap.can_solve_codex else 0

        # Fix #4 — bounded, resumable source acquisition. When the previous wave
        # made no progress because the rights-cleared pool is exhausted, acquire
        # a bounded batch of additional eligible sources (and fetch their
        # content-licensed data) before this wave's synthesis. Acquisition is
        # opt-in (``--acquire-per-wave`` > 0) because it performs network
        # downloads; it is skipped in offline/CI sessions. ``produce`` reuses the
        # existing acquire + rights --fetch-data infrastructure; it is idempotent
        # (checksum-pinned), so a resumed wave never re-downloads.
        acquire_n = 0
        if args.acquire_per_wave > 0 and zero_progress_streak >= 1:
            acquire_n = min(args.acquire_per_wave, 40)
            _append_jsonl(
                log_path,
                {"event": "acquire", "wave": wave_index, "count": acquire_n, "ts": time.time()},
            )

        wave_dir = args.campaign_dir / batch
        produce_args = _build_produce_args(
            args,
            batch=batch,
            output=wave_dir,
            target=args.target,
            synthesis_budget=cumulative_ceiling,
            solve_budget=solve_budget,
            execute=True,
            acquire=acquire_n,
        )
        before = current

        # Rich-v2 route: run prepare -> propose -> compile, then apply the
        # NON-BLOCKING automated verification queue. Candidates whose scientific
        # data-dependence and discrimination are demonstrated automatically (or
        # that carry an explicit human --rich-reviewed-id sign-off) are released
        # into produce; ambiguous candidates are queued for review and the
        # campaign continues instead of stopping.
        prebuilt = None
        if args.synthesis_route == "source-grounded":
            try:
                recipes, sg_report = run_source_grounded_route(
                    args,
                    wave_dir=wave_dir,
                    authorized_ids=args.source_grounded_id or args.rich_authorized_id,
                    log_path=log_path,
                )
            except SourceGroundedBlocked as exc:
                _atomic_write_json(
                    args.campaign_dir / "source-grounded-blocked.json",
                    {"reason": exc.reason, **exc.detail},
                )
                checkpoint(status="BLOCKED", blocked=exc.reason)
                _append_jsonl(
                    log_path,
                    {"event": "source_grounded_blocked", "reason": exc.reason, "ts": time.time()},
                )
                _print_summary(state, cap, resume_cmd, blocked={"reason": exc.reason, **exc.detail})
                return 0
            released, verify_report = _non_blocking_review(
                recipes, wave_dir / "source-grounded", args, log_path
            )
            _record_review_queue(args.campaign_dir, verify_report)
            prebuilt = released
            if not released:
                _append_jsonl(
                    log_path,
                    {
                        "event": "source_grounded_wave_no_release",
                        "auto_verified": verify_report["auto_verified"],
                        "pending_review": verify_report["pending_review"],
                        "ts": time.time(),
                    },
                )
                state["waves"].append(
                    {
                        "wave": wave_index,
                        "batch": batch,
                        "size": size,
                        "produce_status": "SKIPPED_NO_RELEASE",
                        "outcome": "SOURCE_GROUNDED_PENDING_REVIEW",
                        "exit": 0,
                        "accepted_before": current,
                        "accepted_after": current,
                        "gained": 0,
                        "new_synthesis_calls": 0,
                        "solver_attempts": 0,
                        "pending_review": verify_report["pending_review"],
                        "completed": True,
                    }
                )
                checkpoint()
                zero_progress_streak += 1
                if zero_progress_streak >= args.zero_progress_limit:
                    checkpoint(status="NO_PROGRESS")
                    _append_jsonl(
                        log_path,
                        {
                            "event": "stop_no_progress",
                            "streak": zero_progress_streak,
                            "last_outcome": "SOURCE_GROUNDED_PENDING_REVIEW",
                            "ts": time.time(),
                        },
                    )
                    break
                continue
        elif args.synthesis_route == "rich-v2":
            try:
                recipes, rich_report = run_rich_v2_route(
                    args,
                    wave_dir=wave_dir,
                    authorized_ids=args.rich_authorized_id,
                    new_calls=new_calls,
                    cap=cap,
                    log_path=log_path,
                )
            except RichV2Blocked as exc:
                # A route-level blocker (no authorized sources, no rights files,
                # prepare empty, propose unauthorized) is a genuine stop.
                _atomic_write_json(
                    args.campaign_dir / "rich-v2-blocked.json", {"reason": exc.reason, **exc.detail}
                )
                checkpoint(status="BLOCKED", blocked=exc.reason)
                _append_jsonl(
                    log_path, {"event": "rich_blocked", "reason": exc.reason, "ts": time.time()}
                )
                _print_summary(state, cap, resume_cmd, blocked={"reason": exc.reason, **exc.detail})
                return 0
            released, verify_report = _non_blocking_review(
                recipes, wave_dir / "rich-v2", args, log_path
            )
            # Persist the review queue (append-only) so pending candidates are
            # never lost and can be released later by human sign-off.
            _record_review_queue(args.campaign_dir, verify_report)
            prebuilt = released
            if not released:
                # No candidate released THIS wave: queue the pending ones and
                # record a zero-progress wave WITHOUT calling produce (no
                # template synthesis, no solver spend). The campaign continues.
                _append_jsonl(
                    log_path,
                    {
                        "event": "rich_wave_no_release",
                        "auto_verified": verify_report["auto_verified"],
                        "pending_review": verify_report["pending_review"],
                        "ts": time.time(),
                    },
                )
                state["waves"].append(
                    {
                        "wave": wave_index,
                        "batch": batch,
                        "size": size,
                        "produce_status": "SKIPPED_NO_RELEASE",
                        "outcome": "RICH_PENDING_REVIEW",
                        "exit": 0,
                        "accepted_before": current,
                        "accepted_after": current,
                        "gained": 0,
                        "new_synthesis_calls": 0,
                        "solver_attempts": 0,
                        "pending_review": verify_report["pending_review"],
                        "completed": True,
                    }
                )
                checkpoint()
                zero_progress_streak += 1
                if zero_progress_streak >= args.zero_progress_limit:
                    checkpoint(status="NO_PROGRESS")
                    _append_jsonl(
                        log_path,
                        {
                            "event": "stop_no_progress",
                            "streak": zero_progress_streak,
                            "last_outcome": "RICH_PENDING_REVIEW",
                            "ts": time.time(),
                        },
                    )
                    break
                continue

        _append_jsonl(
            log_path,
            {
                "event": "wave_start",
                "wave": wave_index,
                "batch": batch,
                "size": size,
                "route": args.synthesis_route,
                "reserved_before": reserved_before,
                "new_synthesis_calls": new_calls,
                "cumulative_ceiling": cumulative_ceiling,
                "prebuilt_recipes": len(prebuilt) if prebuilt else 0,
                "solve_budget": solve_budget,
                "ts": time.time(),
            },
        )
        # Fix (objective 6): released rich recipes run in a per-wave state mirror
        # with a fresh tasks/ so a recompiled recipe never collides with a stale
        # manifest. The shared caches are symlinked (no data copied).
        if prebuilt:
            mirror = build_wave_state_mirror(args.state, wave_dir)
            produce_args.state = mirror
        rc = prod.produce(produce_args, prebuilt_recipes=prebuilt)
        report = _load_json(wave_dir / "production-report.json") or {}
        after = accepted_total()
        gained = after - before

        # Fix #1/#2 — authoritative accounting. Synthesis spend is the ledger
        # delta (not a field produce never writes). Solver spend and tokens come
        # from the per-task solver-state receipts.
        reserved_after = reserved_synthesis_calls(args.state)
        wave_syn = _synthesis_calls_used(before=reserved_before, after=reserved_after)
        solver_dir = _solver_dir_for(batch)
        attempts, tokens, solve_seconds = _solver_attempts_used(solver_dir)
        state["spent"]["synthesis_requests"] += wave_syn
        state["spent"]["solver_attempts"] += attempts

        # Fix #8 — classify the real wave outcome rather than echoing COMPLETE.
        outcome = _classify_wave(
            report, gained=gained, wave_synthesis=wave_syn, solver_attempts=attempts
        )
        state["waves"].append(
            {
                "wave": wave_index,
                "batch": batch,
                "size": size,
                "produce_status": report.get("status"),
                "outcome": outcome,
                "exit": rc,
                "accepted_before": before,
                "accepted_after": after,
                "gained": gained,
                "new_synthesis_calls": wave_syn,
                "solver_attempts": attempts,
                "solver_tokens": tokens,
                "completed": True,
            }
        )
        _append_jsonl(
            log_path,
            {
                "event": "wave_done",
                "wave": wave_index,
                "produce_status": report.get("status"),
                "outcome": outcome,
                "gained": gained,
                "new_synthesis_calls": wave_syn,
                "solver_attempts": attempts,
                "accepted_after": after,
                "ts": time.time(),
            },
        )
        checkpoint()

        if gained <= 0:
            zero_progress_streak += 1
        else:
            zero_progress_streak = 0
        if zero_progress_streak >= args.zero_progress_limit:
            checkpoint(status="NO_PROGRESS")
            _append_jsonl(
                log_path,
                {
                    "event": "stop_no_progress",
                    "streak": zero_progress_streak,
                    "last_outcome": outcome,
                    "ts": time.time(),
                },
            )
            break

    _print_summary(state, cap, resume_cmd)
    return 0


def prod_factory_ceiling_cap() -> int:
    """The factory's hard per-invocation live-call ceiling cap (1..200)."""
    return 200


def _solver_dir_for(batch: str) -> Path:
    """The solver output directory ``produce`` writes for a batch (Stage H)."""
    return ROOT / "experiments/runs" / f"solver_stageH_{batch.replace('-', '')}"


def _classify_wave(report: dict, *, gained: int, wave_synthesis: int, solver_attempts: int) -> str:
    """Name the actual reason a wave produced (or did not produce) new tasks.

    ``produce`` reports COMPLETE whenever the pipeline ran end to end, even when
    it validated nothing. The campaign needs the real cause so a zero-progress
    wave is not read as a success.
    """
    if gained > 0:
        return "PRODUCED_NEW_TASKS"
    phases = report.get("phases", {})
    ref = phases.get("3_reference", {})
    dedup = phases.get("5_5_dedup", {})
    syn = phases.get("2_synthesize", {})
    # No new live calls happened — synthesis was cache-only or budget-starved.
    if wave_synthesis == 0 and report.get("status") != "NO_PROPOSALS":
        # Still could have exported cached candidates; check downstream causes.
        pass
    if (
        isinstance(ref, dict)
        and ref.get("task_states", {}).get("BLOCKED")
        and not (isinstance(dedup, dict) and dedup.get("unique_to_solve"))
    ):
        # Everything that reached reference was rejected (bad schema / fidelity).
        return "ALL_CANDIDATES_REFERENCE_BLOCKED"
    if isinstance(dedup, dict) and dedup.get("candidates") and not dedup.get("unique_to_solve"):
        return "ALL_CANDIDATES_DUPLICATE"
    if report.get("status") == "NO_PROPOSALS":
        return "NO_PROPOSALS"
    if isinstance(syn, dict) and not syn:
        return "SYNTHESIS_SKIPPED"
    return "ZERO_PROGRESS_UNCLASSIFIED"


def _reservation_ledger_path(state_root: Path) -> Path:
    """Authoritative inference reservation ledger (single source of truth)."""
    return prod.factory.private_root(state_root) / "model-synthesis-cache" / "model-budget.json"


def reserved_synthesis_calls(state_root: Path) -> int:
    """Cumulative NEW live synthesis calls reserved, from the authoritative ledger.

    Reuses the factory's own ``model_inference_invocations`` so the campaign and
    the factory agree on one count. Returns 0 only when no ledger exists.
    Historical reservations (prior sessions, prior campaigns) are preserved: the
    count is read, never reset.
    """
    try:
        return prod.factory.model_inference_invocations(prod.factory.private_root(state_root))
    except Exception:  # pragma: no cover - defensive; never crash accounting
        ledger = _load_json(_reservation_ledger_path(state_root)) or {}
        calls = ledger.get("calls")
        if isinstance(calls, list):
            return len(calls)
        reserved = ledger.get("reserved")
        return reserved if isinstance(reserved, int) else 0


def _synthesis_calls_used(*, before: int, after: int) -> int:
    """NEW synthesis calls billed in this wave = authoritative ledger delta.

    The per-wave production-state does NOT carry a structured call counter that
    ``produce`` writes, so the previous field-probe always returned 0 even when
    real calls happened. The reservation ledger is the only honest source: the
    wave's new calls are ``after - before`` reserved entries. Negative deltas
    (should not happen; the ledger only grows) are clamped to 0.
    """
    return max(0, after - before)


def _solver_attempts_used(solver_out_dir: Path) -> tuple[int, int, float]:
    """Authoritative independent-solver accounting from the solver receipts.

    Reads every ``*/solver-state.json`` attempt record under the wave's solver
    output directory (reusing the factory's own reader), counting EVERY attempt
    (SOLVED, WRONG_ANSWER, INFRA_ERROR, timeouts, ...), not only rejections, and
    summing real tokens and seconds. Returns (attempts, tokens, seconds).
    """
    cats, tokens, seconds = prod._solver_rejection_categories(solver_out_dir)
    attempts = sum(v for v in cats.values() if isinstance(v, int))
    return attempts, tokens, seconds


# --------------------------------------------------------------------------- #
# Dry-run / status / summary
# --------------------------------------------------------------------------- #
def plan_only(args, state: dict, cap: Capabilities) -> dict:
    current = accepted_total()
    planned = []
    simulated = current
    syn_left = args.max_synthesis_requests
    for i in range(1, args.max_waves + 1):
        if simulated >= args.target or syn_left < 1:
            break
        size = args.wave_sizes[min(i - 1, len(args.wave_sizes) - 1)]
        syn = min(size, syn_left)
        planned.append({"wave": i, "size": size, "synthesis_budget": syn})
        syn_left -= syn
    return {
        "accepted_total": current,
        "target": args.target,
        "shortage": max(0, args.target - current),
        "inference_available": cap.can_synthesize_swissai,
        "codex_solving": cap.can_solve_codex,
        "planned_waves": planned,
        "note": (
            "Dry run: no wave launched, no inference. Each planned wave would "
            "spend at most its synthesis_budget NEW Swiss AI requests."
        ),
    }


def status_only(args) -> int:
    state = _load_json(args.campaign_dir / "campaign-state.json")
    current = accepted_total()
    out = {
        "accepted_total_now": current,
        "target": args.target,
        "shortage": max(0, args.target - current),
        "campaign_state": state,
        "resume_command": exact_resume_command(args),
    }
    print(json.dumps(out, indent=2))
    return 0


def exact_resume_command(args) -> str:
    return (
        f"python scripts/zenodo_autoproduction.py run "
        f"--campaign-dir {args.campaign_dir} "
        f"--state {args.state} "
        f"--target {args.target}"
    )


def _print_summary(state, cap, resume_cmd, *, plan=None, blocked=None):
    current = accepted_total()
    summary = {
        "status": state.get("status"),
        "accepted_at_start": state.get("accepted_at_start"),
        "accepted_total_now": current,
        "new_accepted": current - state.get("accepted_at_start", current),
        "target": state.get("target"),
        "shortage": max(0, state.get("target", 0) - current),
        "waves_launched": len(state.get("waves", [])),
        "spent": state.get("spent"),
        "capabilities": {
            "docker": cap.docker,
            "swissai_synthesis": cap.can_synthesize_swissai,
            "codex_solving": cap.can_solve_codex,
        },
        "resume_command": resume_cmd,
    }
    if blocked is not None:
        summary["blocked_queue"] = {
            k: blocked[k] for k in ("reason", "shortage", "next_action") if k in blocked
        }
    if plan is not None:
        summary["planned_waves"] = plan.get("planned_waves")
    print(json.dumps(summary, indent=2))


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #
def _add_common(p):
    p.add_argument(
        "--campaign-dir",
        type=Path,
        required=True,
        help="Persistent campaign directory (checkpoint + logs + waves)",
    )
    p.add_argument(
        "--state", type=Path, default=prod.factory.DEFAULT, help="Phase-2 factory state root"
    )
    p.add_argument("--target", type=int, default=DEFAULTS["target"])


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    sub = p.add_subparsers(dest="action", required=True)

    run = sub.add_parser("run", help="Run (or resume) the campaign to target")
    _add_common(run)
    run.add_argument("--wall-clock-seconds", type=int, default=DEFAULTS["wall_clock_seconds"])
    run.add_argument(
        "--max-synthesis-requests", type=int, default=DEFAULTS["max_synthesis_requests"]
    )
    run.add_argument("--max-solver-attempts", type=int, default=DEFAULTS["max_solver_attempts"])
    run.add_argument("--repair", action="store_true")
    run.add_argument(
        "--repair-attempts-per-candidate",
        type=int,
        default=DEFAULTS["repair_attempts_per_candidate"],
        choices=range(1, 4),
        metavar="1-3",
    )
    run.add_argument("--provider", choices=("cli", "swissai"), default="swissai")
    run.add_argument("--model", default=None)
    run.add_argument(
        "--workers", type=int, default=DEFAULTS["workers"], choices=range(1, 5), metavar="1-4"
    )
    run.add_argument(
        "--execution-seconds", type=int, default=40, choices=range(1, 61), metavar="1-60"
    )
    run.add_argument("--reasoning", default="medium", choices=("minimal", "low", "medium", "high"))
    run.add_argument(
        "--zero-progress-limit",
        type=int,
        default=2,
        help="Stop after this many consecutive waves with 0 new tasks",
    )
    run.add_argument("--dry-run", action="store_true", help="Plan waves and spend nothing")
    run.add_argument(
        "--offline-ok",
        action="store_true",
        help="Proceed with offline stages even if inference is unavailable",
    )
    run.add_argument(
        "--no-codex-probe",
        action="store_true",
        help="Skip the Codex login probe (useful in tests/CI)",
    )
    run.add_argument(
        "--acquire-per-wave",
        type=int,
        default=0,
        choices=range(0, 41),
        metavar="0-40",
        help="When the rights-cleared pool is exhausted, acquire up "
        "to N more eligible sources (downloads; off by default)",
    )
    run.add_argument(
        "--synthesis-route",
        choices=("template", "rich-v2", "source-grounded"),
        default="template",
        help="template = statistical ModelBackend (default); "
        "rich-v2 = execution-grounded zenodo_rich_plans_v2 "
        "(requires --confirm-external authorization); "
        "source-grounded = POSEIDON-inspired offline extraction "
        "of source-derived reference programs (no external "
        "calls, no remote submission)",
    )
    run.add_argument(
        "--confirm-external",
        action="store_true",
        help="Explicitly authorize sending approved source material "
        "to the external model for the rich-v2 route",
    )
    run.add_argument(
        "--rich-rights",
        type=Path,
        nargs="+",
        default=[],
        help="Reviewed rights files for the rich-v2 prepare stage",
    )
    run.add_argument(
        "--rich-authorized-id",
        type=int,
        nargs="+",
        default=[],
        help="Per-source external-processing authorization: only "
        "these notebook ids are prepared/proposed by rich-v2",
    )
    run.add_argument(
        "--source-grounded-id",
        type=int,
        nargs="+",
        default=[],
        help="Notebook ids to build with the source-grounded route "
        "(must have a registered reviewed seed); defaults to "
        "--rich-authorized-id, then to all registered seeds",
    )
    run.add_argument(
        "--rich-reviewed-id",
        default=[],
        action="append",
        help="Task ids with explicit human scientific sign-off, "
        "released from SCIENTIFIC_REVIEW_PENDING into the "
        "reference/solver/acceptance stages (repeatable)",
    )
    run.add_argument(
        "--auto-verify",
        action="store_true",
        help="Enable the documented non-blocking automated "
        "verification protocol (zenodo_auto_verify): advance "
        "AUTO_VERIFIED candidates without per-candidate human "
        "flags; ambiguous ones stay queued, campaign continues",
    )
    run.add_argument(
        "--factory-call-cap",
        type=int,
        default=prod_factory_ceiling_cap(),
        help="Configurable cumulative live-call ceiling (fix #4); "
        "preserves all historical reservations, never resets",
    )
    run.set_defaults(
        wave_sizes=DEFAULTS["wave_sizes"],
        max_waves=200,
    )

    st = sub.add_parser("status", help="Read-only campaign status (spends nothing)")
    _add_common(st)

    return p


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    if args.action == "status":
        return status_only(args)
    # Attach fixed wave schedule / bounds not exposed as flags.
    if not hasattr(args, "wave_sizes"):
        args.wave_sizes = DEFAULTS["wave_sizes"]
    if not hasattr(args, "max_waves"):
        args.max_waves = 200
    return run_campaign(args)


if __name__ == "__main__":
    raise SystemExit(main())
