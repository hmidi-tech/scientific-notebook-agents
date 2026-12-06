# Production pipeline throughput fix (6 December 2026)

Fixes the automated mass-production orchestrator (`scripts/zenodo_production.py`)
so it stops wasting solver quota and surfaces its real supply honestly. No
manual task authoring, no architecture rewrite, no weakening of rights or
acceptance gates. The committed ledger stays at **91 FINAL_ACCEPTED** and
batch-07..10 and their evidence are untouched.

## What changed

### P0 — synthesis-only production (independent budgets)
`--synthesis-budget` and `--solve-budget` are now independent. A run with
`--execute --synthesis-budget N --solve-budget 0` performs acquisition,
synthesis, reference validation, export, Stage G evaluation, pre-solve dedup
and the Stage I ledger, and **skips Stage H** (the solver) cleanly. The
`1..500` solve-budget guard that used to raise on `0` now sits inside the
"want to solve" branch, so a zero solve budget never raises. A synthesis-only
run records `6_solve: {"skipped": "SOLVE_BUDGET_ZERO"}`.
Regression: `test_solve_budget_zero_runs_synthesis_but_skips_stage_h`,
`test_main_accepts_solve_budget_zero`.

### P1 — deduplicate BEFORE expensive solving
New Phase 5.5 (`prededup`) reuses the **authoritative Stage I** fingerprints
from `zenodo_factory_final` (dataset hashes + oracle fingerprint + semantic
fingerprint, plus the count-is-subset-of-describe collapse via
`is_value_subset`). It compares every candidate in the batch against:
* all already-delivered packages (the 91 accepted and every other candidate), and
* the other candidates in the current batch (exact and value-subset).

Duplicates are persisted to `prededup.json` and excluded from Stage H via the
solver's new `--only` filter, so a known duplicate can never reach the real
solver. No second, weaker algorithm was written.

**Measured on batch-10**: the single exported task
`task_zenodo_19673_model_1374bf77b5` is a `VALUE_SUBSET_OF_EXISTING` duplicate
of the already-delivered `task_zenodo_19673_mp03_native_pocket_volume_describe`.
Pre-solve dedup now sends **0** tasks to the solver for that batch — the 13,710
wasted Codex tokens would not have been spent.

### P2 — honest candidate selection
Phase 0 inventory now emits explicit, mutually-exclusive source queues (local
candidate metadata is never discarded because rights are pending):

Measured offline on the phase-2 state (224 acquired unique notebooks):

| Queue | Count |
|---|---|
| rights_cleared_for_synthesis | 28 |
| needs_data_acquisition_or_review | 107 |
| unsupported_computation | 89 |
| previously_failed_proposals | 2 |
| previously_completed | 26 |
| genuinely_unprocessed | 110 |
| candidate_pool_for_new_work (rights-cleared, not exhausted) | 12 |

This answers "why 224 acquired → 12 selected": only 28 notebooks have a
usable, cached, rights-cleared file, and 26 of those are already fully
exploited. The bottleneck is **data-rights clearance (107 pending review)**,
not a selection bug. Selection never bypasses authorization.

### P3 — cache handling / no endless replay
A persisted `blocked-proposals.json` ledger (keyed by `recipe_sha256`)
categorizes each blocked proposal as PERMANENT (structural: nonexistent
column `KeyError`, wrong column arity, non-numeric `Fraction`, unsupported
template) or RECOVERABLE (cache miss, fixable file path, output format,
missing dependency, rights-unresolved, or any unrecognized reason — fail-open
so nothing is suppressed forever). On a resumed run, PERMANENT proposals are
dropped before Phase 3 and never re-executed; RECOVERABLE ones are retried
only with `--repair`. A proposal that later validates is removed from the
ledger. The cache is never deleted. Cache keys already include the dataset
schema and full input context (`context_digest` over `context_payload`, which
carries `columns` and `supported_templates`).

Measured batch-10 failure taxonomy (from persisted state): ~30 `KeyError`
(recipe named a column absent from the real file), several multi-column
`summary`/`describe` arity rejections, one non-numeric `Fraction`, one
headerless matrix — all deterministic/structural and now classified PERMANENT.

### P4 — conversion throughput
`ModelBackend._finalize` now validates the model's proposed columns and group
keys against the **real dataset header schema** (already read by `_schemas`)
and enforces column arity before accepting a recipe. A recipe naming a column
the file does not have is rejected cheaply at synthesis (`rejected += 1`)
instead of surviving into `proposals.json` and failing later with a Docker
`KeyError`. The model's scientific intent is never changed. The existing
`reviewed_program` template remains available for computations beyond the
basic statistical templates.

## Validation (offline, no inference)
* `python -m pytest -q` → **427 passed, 59 skipped** (was 415/59; +12 tests).
* `ruff check src tests scripts` → clean.
* `python scripts/preflight.py` → OK (codex/claude absent in this session).
* Ledger regenerated deterministically → **91 FINAL_ACCEPTED**, unchanged.
* No real Swiss AI or Codex inference was run in this session.

## One exact resumable production command (authenticated operator)
Run from the repository root in the operator's authenticated terminal, with
`SWISSAI_RESEARCH_API_KEY` exported (never printed or committed). This is a
synthesis-only tranche: it produces and reference-validates new candidates and
skips the solver, so no Codex quota is spent and no known duplicate is solved.

```bash
export SWISSAI_RESEARCH_API_KEY=...   # operator's key; do not echo or commit
python scripts/zenodo_production.py \
  --state data/raw/zenodo-task-factory-phase2 \
  --output experiments/runs/production_batch11 \
  --batch batch-11 \
  --target 12 \
  --execute \
  --provider swissai \
  --synthesis-budget 12 \
  --solve-budget 0
```

The run is idempotent and resumable: re-invoking it reuses cached proposals,
skips PERMANENT blocked proposals, and never re-bills a prior synthesis call.
When the synthesis-validated candidates are ready and deduplicated, Stage H can
be run later on only the unique survivors by re-running the same command with a
positive `--solve-budget` (the orchestrator passes the deduplicated task IDs to
the solver's `--only` filter).
