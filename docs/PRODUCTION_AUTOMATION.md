# Autonomous production automation

One resumable command drives the whole factory: inventory, pre-inference
gating, synthesis, reference validation, export, Stage G evaluator, Stage H
blinded solver and the honest final ledger. It re-implements no stage; it
chains the existing modules and records progress in a resumable
`production-state.json`. Entry points:

```
python scripts/scientific_task_pipeline.py produce …     # unified CLI
python scripts/zenodo_production.py …                    # same, direct
```

## What runs for free vs what costs inference

| Phase | Stage | Model? | Runs when |
|---|---|---|---|
| -1 | acquire + `rights --fetch-data` | no (downloads) | only with `--acquire N` |
| 0 | inventory (rights x signals x exploitation) | no | always |
| 1 | pre-inference gate (rights/arity/dedup) | no | always |
| 2 | synthesis | **yes** | only with `--execute` + `--synthesis-budget` |
| 3 | reference validation (Docker) | no | always (if proposals exist) |
| 4 | export (arity + INVALIDATED guards) | no | always |
| 5 | Stage G evaluator (Docker, 8 controls) | no | always (if package exists) |
| 6 | Stage H blinded solver | **yes** | only with `--execute` + `--solve-budget` |
| 7 | final ledger (dedup) | no | always |

Without `--execute` the command still produces the inventory, the gate report
and the honest ledger, and performs **zero** inference. Cached proposals and
existing REFERENCE_VALIDATED / evaluator / solver evidence are reused;
invalidated or arity-incompatible receipts are never reused (export and ledger
guards enforce this). One invalid candidate is recorded with a category and
skipped; it never stops the batch.

## Current source eligibility (measured, 2026-12-06)

Offline inventory over the 136 acquired sources in
`data/raw/zenodo-task-factory-phase2` (no downloads, no inference). Eligibility
is decided **per file**, reusing committed human-verified rights records first,
then freshly extracted content-license records whose bytes are cached:

```
acquired unique sources                  134
verified file-level eligible notebooks    19   (reused from committed rights
                                               files + delivered batch data blocks)
fresh content-license eligible             0   (CC repos present but data not fetched)
content-license pending fetch              7   (needs rights --fetch-data)
candidate pool for new work                8   (eligible + signals beyond accepted)
eligible fully exploited                  11
```

The candidate pool is **8** notebooks (`4253, 4256, 5859, 6270, 6281, 19515,
22604, 22663`), each with verified file-level rights and more AST subtask
signals than accepted tasks. Against a target of 30 the measured shortage is
**22**. The `candidate_pool` is a pool to *attempt*: a notebook is never
treated as exhausted because it already has one accepted task (exhaustion is
judged per computation, signals-vs-accepted), and actual novelty is confirmed
only by synthesis plus the three-level ledger dedup.

### Reconciling the CC-source counts

An earlier draft said "220 CC-preselected sources." That was wrong: the
`license_preselected` flag is an **exploratory keyword pre-filter** (337 rows),
not a licence determination. Measured against the ranked 879-record queue:

| Definition | Count |
|---|---|
| `license_preselected` (exploratory match), not excluded | 337 |
| archived SPDX in the CC family (cc-by/cc0/cc-by-sa/cc-by-3) | **41 notebooks, 4 repos**, all already acquired |
| `license_preselected` **and not yet acquired** | 220 — **all code-licensed** (MIT 116, BSD-3 59, Apache 37, BSD-2 8); **0 CC** |

This matches the prior "46 CC-licensed notebooks" figure (41 here after queue
exclusions; same 4-repo, demotu/BMC-dominated corpus). The 220 not-yet-acquired
sources are **code-licensed, not CC**: their data rights cannot be auto-cleared
and a code licence is never treated as a data grant. They require a human
per-file / per-repository data-rights decision (the author-generated-in-own-repo
exception precedent) before they can enter synthesis.

**Growth path, honestly:** the auto-clearable CC corpus is effectively
exhausted. Reaching 100 / 800 / 10,000 requires human data-rights decisions on
the code-licensed corpus (the single highest-leverage unblock, ~220 acquirable
+ more in the queue), not more inference or compute. Rights evidence, not the
tool, is the bottleneck.

## Exact acquisition-only command (no live model inference)

Acquire 20 new notebooks and fetch their content-licensed data into the cache,
with **no synthesis and no solving** (phases -1, 0, 1 only; phases 2 and 6 are
skipped because `--execute` is absent):

```bash
python scripts/scientific_task_pipeline.py produce \
  --state data/raw/zenodo-task-factory-phase2 \
  --output experiments/runs/acquire_only_01 \
  --batch batch-07 \
  --acquire 20 \
  --target 30
```

Equivalently, the two underlying steps directly (same effect, no orchestrator):

```bash
python scripts/zenodo_task_factory.py acquire \
  --state data/raw/zenodo-task-factory-phase2 --limit 20 --download-workers 6
python scripts/zenodo_factory_rights.py \
  --state data/raw/zenodo-task-factory-phase2 \
  --output data/raw/zenodo-task-factory-phase2/production-rights.json --fetch-data
```

This performs bounded downloads only (notebook sources + content-licensed data
within the 8 MB/file budget); it contacts no model and spends no Codex quota.
Afterwards the inventory (phase 0) reports the updated eligible-source set; run
the offline rehearsal below to print it.

## Exact operator command (authenticated terminal)

Prerequisites: `ml26` active, Docker running, Codex logged in (`codex login
status`), and for Swiss AI synthesis `SWISSAI_RESEARCH_API_KEY` exported (read
only inside the transport at call time; never logged or committed).

Bounded pilot, 20–50 candidates, acquiring fresh eligible sources first:

```bash
SWISSAI_RESEARCH_API_KEY=…  python scripts/scientific_task_pipeline.py produce \
  --state data/raw/zenodo-task-factory-phase2 \
  --output experiments/runs/production_pilot_01 \
  --batch batch-07 \
  --acquire 40 \
  --target 30 \
  --execute \
  --provider swissai \
  --synthesis-budget 40 \
  --solve-budget 40 \
  --attempts 2 --max-attempts 1 \
  --workers 2 --execution-seconds 40 \
  --reasoning medium
```

- **Inference budgets:** `--synthesis-budget 40` caps new synthesis calls;
  `--solve-budget 40` caps blinded solve calls. Both are hard ceilings enforced
  by the file-locked reservation ledgers; exhaustion yields `BLOCKED_BUDGET`,
  not a fabricated result.
- **Authorized concurrency:** `--workers 2` (1–4) for reference/Docker.
  Synthesis and solving stay sequential (one provider call at a time) by the
  underlying stages.
- **Stop conditions:** a non-zero synthesis exit stops before spending solve
  quota; budget exhaustion stops that phase; any single bad candidate is
  skipped, not fatal. Caps on calls, Docker seconds and attempts bound every
  run.
- **Resume:** re-run the identical command. Phase 0/1 recompute (cheap);
  cached proposals and existing REFERENCE_VALIDATED / Stage G / Stage H
  evidence are reused; only missing work is done. `production-state.json` and
  `production-report.json` in the run dir record each phase.

Offline rehearsal (no key, no inference, safe anywhere):

```bash
python scripts/scientific_task_pipeline.py produce \
  --state data/raw/zenodo-task-factory-phase2 \
  --output data/raw/_prod_rehearsal --batch batch-07 --target 30
```

## Reported metrics

`production-report.json` and the final stdout report, separately:
proposed, reference-validated, evaluator-validated, independently-solved and
uniquely-accepted counts (from the ledger), plus solver tokens, solve seconds
and rejection categories, and the per-phase checkpoints.
