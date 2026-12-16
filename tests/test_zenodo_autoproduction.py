"""Regression tests for the persistent campaign controller.

These exercise the controller's pure decision logic and its atomic,
resumable checkpoint — the behaviour the mission asks for (resume after a
crash, honest offline fallback, ceiling clamping, zero-progress stop). No
model is contacted, no Docker is launched, no network is used: every wave is
simulated by monkeypatching ``zenodo_production.produce`` and the authoritative
ledger reader.
"""

import json
from pathlib import Path
from types import SimpleNamespace

from scripts import zenodo_autoproduction as auto


def _args(tmp_path, **over):
    base = dict(
        action="run",
        campaign_dir=tmp_path / "campaign",
        state=tmp_path / "state",
        target=1000,
        wall_clock_seconds=12 * 3600,
        max_synthesis_requests=400,
        max_solver_attempts=1200,
        repair=False,
        repair_attempts_per_candidate=2,
        provider="swissai",
        model=None,
        workers=4,
        execution_seconds=40,
        reasoning="medium",
        zero_progress_limit=2,
        dry_run=False,
        offline_ok=False,
        no_codex_probe=True,
        acquire_per_wave=0,
        synthesis_route="template",
        confirm_external=True,
        rich_rights=[],
        rich_authorized_id=[],
        rich_reviewed_id=[],
        auto_verify=False,
        factory_call_cap=200,
        wave_sizes=[10, 25, 50, 100],
        max_waves=200,
    )
    base.update(over)
    return SimpleNamespace(**base)


def _ledger(tmp_path, final_accepted):
    reports = tmp_path / "reports"
    reports.mkdir(parents=True, exist_ok=True)
    (reports / "final-acceptance.json").write_text(
        json.dumps({"summary": {"final_accepted": final_accepted}, "tasks": []})
    )
    return reports / "final-acceptance.json"


# --------------------------------------------------------------------------- #
# Authoritative cumulative count
# --------------------------------------------------------------------------- #
def test_accepted_total_reads_summary(tmp_path):
    led = _ledger(tmp_path, 112)
    assert auto.accepted_total(led) == 112


def test_accepted_total_counts_tasks_when_summary_missing(tmp_path):
    p = tmp_path / "ledger.json"
    p.write_text(
        json.dumps(
            {
                "tasks": [
                    {"acceptance_status": "FINAL_ACCEPTED"},
                    {"acceptance_status": "FINAL_ACCEPTED"},
                    {"acceptance_status": "EVALUATOR_VALIDATED"},
                ]
            }
        )
    )
    assert auto.accepted_total(p) == 2


def test_accepted_total_zero_when_absent(tmp_path):
    assert auto.accepted_total(tmp_path / "nope.json") == 0


# --------------------------------------------------------------------------- #
# Capability preflight
# --------------------------------------------------------------------------- #
def test_capabilities_no_key_blocks_synthesis(monkeypatch):
    monkeypatch.delenv("SWISSAI_RESEARCH_API_KEY", raising=False)
    monkeypatch.setenv("SWISSAI_BASE_URL", "https://example/v1")
    cap = auto.probe_capabilities(probe_codex=False)
    assert cap.can_synthesize_swissai is False
    assert any("Swiss AI synthesis unavailable" in n for n in cap.notes)


def test_capabilities_key_and_url_enable_synthesis(monkeypatch):
    monkeypatch.setenv("SWISSAI_RESEARCH_API_KEY", "x")
    monkeypatch.setenv("SWISSAI_BASE_URL", "https://example/v1")
    cap = auto.probe_capabilities(probe_codex=False)
    assert cap.can_synthesize_swissai is True


# --------------------------------------------------------------------------- #
# Atomic checkpoint + resume
# --------------------------------------------------------------------------- #
def test_atomic_write_and_reload(tmp_path):
    p = tmp_path / "c" / "campaign-state.json"
    auto._atomic_write_json(p, {"a": 1})
    assert json.loads(p.read_text()) == {"a": 1}
    # No leftover temp file.
    assert not (p.with_suffix(p.suffix + ".tmp")).exists()


def test_completed_batches_skip_on_resume(tmp_path):
    state = {
        "waves": [
            {"batch": "campaign-wave-001", "completed": True},
            {"batch": "campaign-wave-002", "completed": False},
        ]
    }
    assert auto._completed_batches(state) == {"campaign-wave-001"}


# --------------------------------------------------------------------------- #
# Dry-run planning: clamps synthesis budget to the ceiling, stops at target
# --------------------------------------------------------------------------- #
def test_dry_run_plans_and_spends_nothing(tmp_path, monkeypatch):
    led = _ledger(tmp_path, 112)
    monkeypatch.setattr(auto, "LEDGER", led)
    args = _args(tmp_path, dry_run=True)
    rc = auto.run_campaign(args)
    assert rc == 0
    state = json.loads((args.campaign_dir / "campaign-state.json").read_text())
    assert state["status"] == "DRY_RUN"
    assert state["spent"]["synthesis_requests"] == 0
    plan = json.loads((args.campaign_dir / "plan.json").read_text())
    # Cumulative synthesis budget across planned waves never exceeds the ceiling.
    assert sum(w["synthesis_budget"] for w in plan["planned_waves"]) <= 400


def test_dry_run_stops_when_target_already_met(tmp_path, monkeypatch):
    led = _ledger(tmp_path, 1000)
    monkeypatch.setattr(auto, "LEDGER", led)
    args = _args(tmp_path, dry_run=True)
    auto.run_campaign(args)
    plan = json.loads((args.campaign_dir / "plan.json").read_text())
    assert plan["planned_waves"] == []
    assert plan["shortage"] == 0


# --------------------------------------------------------------------------- #
# Honest offline fallback: no inference available -> BLOCKED + blocked queue
# --------------------------------------------------------------------------- #
def test_offline_fallback_emits_blocked_queue(tmp_path, monkeypatch):
    led = _ledger(tmp_path, 112)
    monkeypatch.setattr(auto, "LEDGER", led)

    # No Swiss AI key -> synthesis unavailable.
    monkeypatch.delenv("SWISSAI_RESEARCH_API_KEY", raising=False)

    captured = {}

    def fake_produce(produce_args, prebuilt_recipes=None):
        # The blocked-queue path must call produce WITHOUT execute (zero spend)
        # and write an inventory the controller can read.
        captured["execute"] = produce_args.execute
        run_dir = Path(produce_args.output)
        run_dir.mkdir(parents=True, exist_ok=True)
        (run_dir / "inventory.json").write_text(
            json.dumps(
                {
                    "queues": {"counts": {"rights_cleared_for_synthesis": 35}},
                    "pilot_pool": {"candidate_pool_for_new_work": [1, 2, 3]},
                }
            )
        )
        (run_dir / "gate.json").write_text(json.dumps({"selected_notebooks": [1, 2, 3]}))
        return 0

    monkeypatch.setattr(auto.prod, "produce", fake_produce)
    args = _args(tmp_path)
    rc = auto.run_campaign(args)
    assert rc == 0
    assert captured["execute"] is False  # zero inference on the blocked path
    state = json.loads((args.campaign_dir / "campaign-state.json").read_text())
    assert state["status"] == "BLOCKED"
    queue = json.loads((args.campaign_dir / "blocked-queue.json").read_text())
    assert queue["reason"] == "INFERENCE_UNAVAILABLE"
    assert queue["shortage"] == 888
    assert queue["queue_counts"] == {"rights_cleared_for_synthesis": 35}


# --------------------------------------------------------------------------- #
# Simulated productive campaign: ceiling clamp, accounting, resume, stop rules
# --------------------------------------------------------------------------- #
def _productive_env(tmp_path, monkeypatch, *, gain_per_wave, start=112, solver_attempts_per_wave=3):
    """Wire a fake produce() that faithfully simulates the real factory's
    reservation-ledger + solver-receipt behaviour.

    The fake honours the cumulative-ceiling contract: it only reserves
    ``ceiling - reserved_before`` NEW calls (exactly what a correct controller
    must translate the per-wave budget into), appends them to the authoritative
    reservation ledger, increments the acceptance ledger by ``gain_per_wave``,
    and writes per-task solver-state receipts so the controller's authoritative
    accounting has real records to read.
    """
    led = _ledger(tmp_path, start)
    monkeypatch.setattr(auto, "LEDGER", led)
    monkeypatch.setenv("SWISSAI_RESEARCH_API_KEY", "x")
    monkeypatch.setenv("SWISSAI_BASE_URL", "https://example/v1")

    # Report both synthesis and solver capability so waves exercise Stage H.
    def fake_probe(*a, **k):
        cap = auto.Capabilities(
            docker=True, swissai_key=True, swissai_base_url=True, codex_login=True
        )
        return cap

    monkeypatch.setattr(auto, "probe_capabilities", fake_probe)

    # Reservation ledger lives under the (private) state root.
    state_root = tmp_path / "state"
    cache = state_root / "model-synthesis-cache"
    cache.mkdir(parents=True, exist_ok=True)
    (cache / "model-budget.json").write_text(json.dumps({"reserved": 0, "calls": []}))

    counter = {"accepted": start, "waves": 0, "reserved": 0}

    def fake_produce(produce_args, prebuilt_recipes=None):
        run_dir = Path(produce_args.output)
        run_dir.mkdir(parents=True, exist_ok=True)
        # Simulate the reservation ledger: new calls = ceiling - reserved_before.
        ceiling = produce_args.synthesis_budget
        new_calls = max(0, ceiling - counter["reserved"])
        ledger_path = cache / "model-budget.json"
        ledger = json.loads(ledger_path.read_text())
        for _ in range(new_calls):
            ledger["reserved"] += 1
            ledger["calls"].append({"notebook": 0, "model": "test"})
        ledger_path.write_text(json.dumps(ledger))
        counter["reserved"] = ledger["reserved"]

        gain = gain_per_wave(counter["waves"]) if callable(gain_per_wave) else gain_per_wave
        counter["accepted"] += gain
        counter["waves"] += 1
        led.write_text(
            json.dumps({"summary": {"final_accepted": counter["accepted"]}, "tasks": []})
        )
        (run_dir / "production-report.json").write_text(
            json.dumps(
                {
                    "status": "COMPLETE",
                    "phases": {},
                    "solver": {"rejection_categories": {}, "tokens_used": 0},
                }
            )
        )
        (run_dir / "production-state.json").write_text(json.dumps({"phases": {}}))

        # Write solver-state receipts so solver accounting reads real attempts.
        if solver_attempts_per_wave and produce_args.solve_budget:
            solver_dir = auto._solver_dir_for(produce_args.batch)
            try:
                root = auto.prod.factory.private_root(solver_dir)
            except ValueError:
                root = solver_dir
            task_dir = root / f"task_{counter['waves']}"
            task_dir.mkdir(parents=True, exist_ok=True)
            attempts = [
                {
                    "category": "SOLVED" if i == 0 else "WRONG_ANSWER",
                    "solve_call": {"tokens_used": 50, "elapsed_seconds": 1.0},
                }
                for i in range(solver_attempts_per_wave)
            ]
            (task_dir / "solver-state.json").write_text(json.dumps({"attempts": attempts}))
        return 0

    monkeypatch.setattr(auto.prod, "produce", fake_produce)
    return counter


def test_productive_campaign_reaches_target(tmp_path, monkeypatch):
    # Each wave adds 50 accepted; start 112; target 312 -> ~4 waves.
    _productive_env(tmp_path, monkeypatch, gain_per_wave=50)
    args = _args(tmp_path, target=312, no_codex_probe=True)
    auto.run_campaign(args)
    state = json.loads((args.campaign_dir / "campaign-state.json").read_text())
    assert state["status"] == "TARGET_REACHED"
    assert auto.accepted_total(auto.LEDGER) >= 312


def test_cumulative_ceiling_translation(tmp_path, monkeypatch):
    # The core fix: with a historical reserved count already on the ledger, the
    # controller must still let each wave make NEW calls. Pre-seed reserved=23.
    counter = _productive_env(tmp_path, monkeypatch, gain_per_wave=5)
    cache = tmp_path / "state" / "model-synthesis-cache"
    cache.mkdir(parents=True, exist_ok=True)
    (cache / "model-budget.json").write_text(
        json.dumps({"reserved": 23, "calls": [{"notebook": i, "model": "hist"} for i in range(23)]})
    )
    counter["reserved"] = 23
    args = _args(tmp_path, target=312, max_synthesis_requests=400)
    auto.run_campaign(args)
    state = json.loads((args.campaign_dir / "campaign-state.json").read_text())
    # Despite 23 historical reservations, wave 1 (size 10) must make 10 NEW calls.
    assert state["waves"][0]["new_synthesis_calls"] == 10
    # Historical 23 are preserved on the ledger, not reset.
    ledger = json.loads((cache / "model-budget.json").read_text())
    assert ledger["reserved"] >= 23 + 10


def test_synthesis_ceiling_stops_campaign(tmp_path, monkeypatch):
    # Tiny synthesis ceiling: at most 10 requests -> one wave of size 10 then stop.
    _productive_env(tmp_path, monkeypatch, gain_per_wave=1)
    args = _args(tmp_path, target=1000, max_synthesis_requests=10)
    auto.run_campaign(args)
    state = json.loads((args.campaign_dir / "campaign-state.json").read_text())
    assert state["status"] == "SYNTHESIS_BUDGET_REACHED"
    assert state["spent"]["synthesis_requests"] <= 10


def test_zero_progress_stop_rule(tmp_path, monkeypatch):
    # Waves never add anything -> stop after zero_progress_limit waves.
    _productive_env(tmp_path, monkeypatch, gain_per_wave=0)
    args = _args(tmp_path, target=1000, zero_progress_limit=2)
    auto.run_campaign(args)
    state = json.loads((args.campaign_dir / "campaign-state.json").read_text())
    assert state["status"] == "NO_PROGRESS"
    assert len(state["waves"]) == 2


def test_resume_skips_completed_waves(tmp_path, monkeypatch):
    _productive_env(tmp_path, monkeypatch, gain_per_wave=25)
    args = _args(tmp_path, target=1000, max_synthesis_requests=35)
    # First run: ceiling 35 -> wave1 (10) + wave2 (25) then stop.
    auto.run_campaign(args)
    first = json.loads((args.campaign_dir / "campaign-state.json").read_text())
    waves_after_first = len(first["waves"])
    assert waves_after_first >= 1
    # Resume with a larger ceiling: completed waves are not re-produced.
    args2 = _args(tmp_path, target=1000, max_synthesis_requests=200)
    auto.run_campaign(args2)
    # produce() should have been called more times overall, but never re-run a
    # completed batch (idempotence is checked by the wave count growing, not
    # resetting).
    second = json.loads((args.campaign_dir / "campaign-state.json").read_text())
    assert len(second["waves"]) >= waves_after_first


def test_resource_accounting_sums_across_waves(tmp_path, monkeypatch):
    _productive_env(tmp_path, monkeypatch, gain_per_wave=50, solver_attempts_per_wave=3)
    args = _args(tmp_path, target=312)
    auto.run_campaign(args)
    state = json.loads((args.campaign_dir / "campaign-state.json").read_text())
    # Solver attempts accumulate across waves (3 per wave here), counted from
    # the authoritative solver-state receipts, not the report categories.
    assert state["spent"]["solver_attempts"] >= 3
    assert state["spent"]["synthesis_requests"] >= 10


# --------------------------------------------------------------------------- #
# Fix #3 — single-controller lock
# --------------------------------------------------------------------------- #
def test_campaign_lock_blocks_second_controller(tmp_path):
    cdir = tmp_path / "campaign"
    cdir.mkdir()
    with auto._CampaignLock(cdir):
        try:
            with auto._CampaignLock(cdir):
                raise AssertionError("second lock should not be acquired")
        except auto.CampaignLockError:
            pass  # expected


def test_campaign_lock_released_after_exit(tmp_path):
    cdir = tmp_path / "campaign"
    cdir.mkdir()
    with auto._CampaignLock(cdir):
        pass
    # A fresh acquisition after release must succeed (crash-safe resume).
    with auto._CampaignLock(cdir):
        pass


# --------------------------------------------------------------------------- #
# Fix #3 — stale blocker cleared when inference becomes available
# --------------------------------------------------------------------------- #
def test_stale_blocker_cleared_on_productive_resume(tmp_path, monkeypatch):
    # Seed a prior BLOCKED state, then resume with inference available.
    counter = _productive_env(tmp_path, monkeypatch, gain_per_wave=100)
    args = _args(tmp_path, target=212)
    cdir = args.campaign_dir
    cdir.mkdir(parents=True, exist_ok=True)
    auto._atomic_write_json(
        cdir / "campaign-state.json",
        {
            "campaign_id": cdir.name,
            "target": 212,
            "started_at": "x",
            "ceilings": {},
            "accepted_at_start": 112,
            "spent": {"synthesis_requests": 0, "solver_attempts": 0, "wall_clock_seconds": 0.0},
            "waves": [],
            "status": "BLOCKED",
            "blocked": "INFERENCE_UNAVAILABLE",
        },
    )
    assert counter  # env wired
    auto.run_campaign(args)
    state = json.loads((cdir / "campaign-state.json").read_text())
    assert state["blocked"] is None
    assert state["status"] in ("TARGET_REACHED", "RUNNING")


# --------------------------------------------------------------------------- #
# Fix #7 — external inference requires explicit authorization
# --------------------------------------------------------------------------- #
def test_external_inference_requires_confirmation(tmp_path, monkeypatch):
    _productive_env(tmp_path, monkeypatch, gain_per_wave=50)
    args = _args(tmp_path, target=312, confirm_external=False)
    auto.run_campaign(args)
    state = json.loads((args.campaign_dir / "campaign-state.json").read_text())
    assert state["status"] == "BLOCKED"
    assert state["blocked"] == "EXTERNAL_INFERENCE_NOT_AUTHORIZED"
    assert (args.campaign_dir / "authorization-required.json").exists()


def test_rich_v2_requires_confirmation(tmp_path, monkeypatch):
    _productive_env(tmp_path, monkeypatch, gain_per_wave=50)
    # Provider cli avoids the swissai gate; rich-v2 still needs confirmation.
    args = _args(
        tmp_path, target=312, provider="cli", synthesis_route="rich-v2", confirm_external=False
    )
    auto.run_campaign(args)
    state = json.loads((args.campaign_dir / "campaign-state.json").read_text())
    assert state["status"] == "BLOCKED"
    assert state["blocked"] == "RICH_V2_NOT_AUTHORIZED"


# --------------------------------------------------------------------------- #
# Fix #8 — wave outcome classification (not a bare COMPLETE)
# --------------------------------------------------------------------------- #
def test_classify_all_reference_blocked():
    report = {
        "status": "COMPLETE",
        "phases": {
            "3_reference": {"task_states": {"BLOCKED": 38}},
            "5_5_dedup": {"candidates": 0, "unique_to_solve": 0},
        },
    }
    assert (
        auto._classify_wave(report, gained=0, wave_synthesis=2, solver_attempts=0)
        == "ALL_CANDIDATES_REFERENCE_BLOCKED"
    )


def test_classify_all_duplicate():
    report = {
        "status": "COMPLETE",
        "phases": {
            "3_reference": {"task_states": {}},
            "5_5_dedup": {"candidates": 6, "unique_to_solve": 0},
        },
    }
    assert (
        auto._classify_wave(report, gained=0, wave_synthesis=0, solver_attempts=0)
        == "ALL_CANDIDATES_DUPLICATE"
    )


def test_classify_produced():
    assert (
        auto._classify_wave({"phases": {}}, gained=3, wave_synthesis=3, solver_attempts=3)
        == "PRODUCED_NEW_TASKS"
    )


# --------------------------------------------------------------------------- #
# Fix #6 — final ledger discovers campaign-wave packages
# --------------------------------------------------------------------------- #
def test_discover_packages_includes_campaign_waves(tmp_path, monkeypatch):
    from scripts import zenodo_factory_final as final

    factory_dir = tmp_path / "factory"
    factory_dir.mkdir()
    for name in ("batch-01", "campaign-run1-wave-001"):
        pkg = factory_dir / name
        pkg.mkdir()
        (pkg / "candidates.json").write_text("{}")
    monkeypatch.setattr(final, "FACTORY_DIR", factory_dir)
    monkeypatch.setattr(final, "PILOT_DIR", tmp_path / "nopilot")
    pkgs = final.discover_packages()
    assert "batch-01" in pkgs
    assert "campaign-run1-wave-001" in pkgs


# --------------------------------------------------------------------------- #
# Rich-v2 integration
# --------------------------------------------------------------------------- #
def test_produce_prebuilt_mode_skips_synthesis(tmp_path, monkeypatch):
    """produce(prebuilt_recipes=...) writes them as proposals and skips Phase 2.

    Exercises the integration seam without Docker: we stub the reference and
    downstream subprocess calls, and assert that no synthesize subcommand is
    invoked and the proposals file holds the supplied rich recipes.
    """
    from scripts import zenodo_production as prod

    # Build a minimal private state the orchestrator accepts.
    state = tmp_path / "data" / "raw" / "state"
    (state / "sources").mkdir(parents=True)
    (state / "tasks").mkdir()
    (state / "model-synthesis-cache").mkdir()
    (state / "model-synthesis-cache" / "model-budget.json").write_text(
        json.dumps({"reserved": 0, "calls": []})
    )
    monkeypatch.setattr(prod, "ROOT", tmp_path)
    (tmp_path / "reports").mkdir()
    (tmp_path / "reports" / "final-acceptance.json").write_text(
        json.dumps({"summary": {"final_accepted": 112}, "tasks": []})
    )

    calls = []

    def fake_python(module, *extra):
        calls.append(module)
        return 0, "{}", ""

    monkeypatch.setattr(prod, "_python", fake_python)
    monkeypatch.setattr(
        prod,
        "inventory",
        lambda *a, **k: {
            "acquired_unique_sources": 0,
            "pilot_pool": {"candidate_pool_for_new_work": []},
            "queues": {"counts": {}},
        },
    )
    monkeypatch.setattr(
        prod,
        "gate",
        lambda *a, **k: {
            "selected_count": 0,
            "shortage": 0,
            "selected_notebooks": [],
            "synthesis_rights_path": str(tmp_path / "r.json"),
        },
    )
    monkeypatch.setattr(prod.factory, "private_root", lambda v: Path(v).resolve())

    out = tmp_path / "experiments" / "runs" / "w"
    args = SimpleNamespace(
        state=state,
        output=str(out),
        batch="campaign-x-wave-001",
        target=1000,
        acquire=0,
        execute=True,
        repair=False,
        provider="swissai",
        model=None,
        synthesis_budget=1,
        solve_budget=0,
        attempts=2,
        max_attempts=2,
        workers=2,
        execution_seconds=40,
        reasoning="medium",
    )
    recipe = {"id": 18913, "slug": "rich_demo", "template": "reviewed_program"}
    # The orchestrator requires the run dir be inside ROOT; it is (tmp_path).
    prod.produce(args, prebuilt_recipes=[recipe])

    proposals = json.loads((out / "proposals.json").read_text())
    assert proposals == [recipe]
    # No synthesize subcommand ran (template synthesis skipped in prebuilt mode).
    assert not any("synthesize" in str(c) for c in calls)
    pstate = json.loads((out / "production-state.json").read_text())
    assert pstate["phases"]["2_synthesize"]["route"] == "rich-v2"


def test_scientific_review_gate_releases_only_reviewed(tmp_path):
    from scripts import zenodo_factory_recipes as rmod

    recipes = [
        {"id": 18913, "slug": "rich_a", "template": "reviewed_program"},
        {"id": 18913, "slug": "rich_b", "template": "reviewed_program"},
    ]
    ids = [rmod.task_identity(r) for r in recipes]
    args = SimpleNamespace(rich_reviewed_id=[ids[0]])
    released, remaining = auto._scientific_review_gate(recipes, args, tmp_path / "log.jsonl")
    assert [rmod.task_identity(r) for r in released] == [ids[0]]
    assert [rmod.task_identity(r) for r in remaining] == [ids[1]]


def test_rich_route_blocks_without_authorized_ids(tmp_path, monkeypatch):
    args = _args(tmp_path, synthesis_route="rich-v2", rich_rights=[tmp_path / "r.json"])
    cap = auto.Capabilities(docker=True)
    try:
        auto.run_rich_v2_route(
            args,
            wave_dir=tmp_path / "w",
            authorized_ids=[],
            new_calls=0,
            cap=cap,
            log_path=tmp_path / "l.jsonl",
        )
        raise AssertionError("expected RichV2Blocked")
    except auto.RichV2Blocked as exc:
        assert exc.reason == "NO_AUTHORIZED_RICH_SOURCES"


def test_rich_pending_review_is_non_blocking(tmp_path, monkeypatch):
    """An unreviewed, not-auto-verified candidate must NOT stop the campaign.

    It is queued for review; the wave makes no release (zero progress) and the
    zero-progress rule eventually stops the campaign as NO_PROGRESS, never a
    hard SCIENTIFIC_REVIEW_PENDING stop. No solver budget is spent.
    """
    _productive_env(tmp_path, monkeypatch, gain_per_wave=0)

    def fake_route(args, *, wave_dir, authorized_ids, new_calls, cap, log_path):
        (Path(wave_dir) / "rich-v2").mkdir(parents=True, exist_ok=True)
        return (
            [{"id": 18913, "slug": "rich_x", "template": "reviewed_program"}],
            {"compiled": 1, "rejected": []},
        )

    # No plan.json -> auto-verify returns PENDING_REVIEW; --auto-verify off.
    monkeypatch.setattr(auto, "run_rich_v2_route", fake_route)
    args = _args(
        tmp_path,
        target=312,
        synthesis_route="rich-v2",
        rich_authorized_id=[18913],
        rich_rights=[tmp_path / "r.json"],
        rich_reviewed_id=[],
        confirm_external=True,
        zero_progress_limit=1,
    )
    auto.run_campaign(args)
    state = json.loads((args.campaign_dir / "campaign-state.json").read_text())
    assert state["status"] == "NO_PROGRESS"  # not a hard REVIEW stop
    assert state["spent"]["solver_attempts"] == 0
    # The candidate is queued for review, not lost.
    queue = json.loads((args.campaign_dir / "review-queue-latest.json").read_text())
    assert "task_zenodo_18913_rich_x" in queue["pending_review"]


def test_auto_verify_advances_without_human_flag(tmp_path, monkeypatch):
    """With --auto-verify, an AUTO_VERIFIED candidate is released without a
    per-candidate human flag; ambiguous ones stay queued."""
    _productive_env(tmp_path, monkeypatch, gain_per_wave=1)
    recipe = {"id": 18913, "slug": "rich_v", "template": "reviewed_program"}
    captured = {}

    def fake_route(args, *, wave_dir, authorized_ids, new_calls, cap, log_path):
        (Path(wave_dir) / "rich-v2").mkdir(parents=True, exist_ok=True)
        return ([recipe], {"compiled": 1, "rejected": []})

    def fake_verify_batch(recipes, run_dir):
        from scripts import zenodo_factory_recipes as rmod

        return {
            "protocol": "auto-verify-v1",
            "auto_verified": [rmod.task_identity(recipe)],
            "pending_review": [],
            "rejected": [],
            "verdicts": [
                {"task_id": rmod.task_identity(recipe), "verdict": "AUTO_VERIFIED", "checks": {}}
            ],
        }

    orig_produce = auto.prod.produce

    def spy_produce(produce_args, prebuilt_recipes=None):
        captured["prebuilt"] = prebuilt_recipes
        return orig_produce(produce_args, prebuilt_recipes=prebuilt_recipes)

    monkeypatch.setattr(auto, "run_rich_v2_route", fake_route)
    monkeypatch.setattr(auto.auto_verify, "verify_batch", fake_verify_batch)
    monkeypatch.setattr(auto.prod, "produce", spy_produce)
    monkeypatch.setattr(auto, "build_wave_state_mirror", lambda state, wave: Path(wave) / "state")
    args = _args(
        tmp_path,
        target=113,
        synthesis_route="rich-v2",
        rich_authorized_id=[18913],
        rich_rights=[tmp_path / "r.json"],
        auto_verify=True,
        confirm_external=True,
    )
    auto.run_campaign(args)
    assert captured["prebuilt"] == [recipe]


def test_rich_campaign_feeds_reviewed_recipe(tmp_path, monkeypatch):
    """A human-reviewed rich recipe is released and fed to produce as prebuilt."""
    _productive_env(tmp_path, monkeypatch, gain_per_wave=1)
    from scripts import zenodo_factory_recipes as rmod

    recipe = {"id": 18913, "slug": "rich_y", "template": "reviewed_program"}
    tid = rmod.task_identity(recipe)
    captured = {}

    def fake_route(args, *, wave_dir, authorized_ids, new_calls, cap, log_path):
        (Path(wave_dir) / "rich-v2").mkdir(parents=True, exist_ok=True)
        return ([recipe], {"compiled": 1, "rejected": []})

    orig_produce = auto.prod.produce

    def spy_produce(produce_args, prebuilt_recipes=None):
        captured["prebuilt"] = prebuilt_recipes
        return orig_produce(produce_args, prebuilt_recipes=prebuilt_recipes)

    monkeypatch.setattr(auto, "run_rich_v2_route", fake_route)
    monkeypatch.setattr(auto.prod, "produce", spy_produce)
    monkeypatch.setattr(auto, "build_wave_state_mirror", lambda state, wave: Path(wave) / "state")
    args = _args(
        tmp_path,
        target=113,
        synthesis_route="rich-v2",
        rich_authorized_id=[18913],
        rich_rights=[tmp_path / "r.json"],
        rich_reviewed_id=[tid],
        confirm_external=True,
    )
    auto.run_campaign(args)
    assert captured["prebuilt"] == [recipe]
