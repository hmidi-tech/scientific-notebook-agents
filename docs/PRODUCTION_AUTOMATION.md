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

## Integration fix — gate rights now reach synthesis (checkpoint 5080ed5 regression)

`production_pilot_01` failed silently: the gate selected three VERIFIED
notebooks (4253, 4256, 5859) but synthesis examined them and produced
`proposals: 0, model_calls: 0`, yet the run reported `COMPLETE`. Root cause:
the orchestrator passed the stale `production-rights.json` (which held only six
`CONTENT_LICENSE_PENDING_FETCH` BSP/pendulum records for 22606/22662) to the
synthesis `--rights` argument, so `approved_assets` returned `[]` for every
selected notebook and every backend yielded nothing. Gate and synthesis used
two different rights sources of truth.

Fix (orchestrator only, no stage rewrite):

- The gate now serializes the exact verified file-level rights records it
  validated for the selected sources into `<run>/synthesis-rights.json`
  (identical asset bytes, sha256 checksums, filenames, notebook-relative
  source paths and projection schemas), and phase 2 consumes that file. Gate
  and synthesis share one source of truth.
- Rights-blocked files are explicitly excluded: only `VERIFIED`
  committed/delivered records with cached bytes and freshly
  `CONTENT_LICENSE_COVERS_DATA` cached assets are selected;
  `CONTENT_LICENSE_PENDING_FETCH` (the BSP tables also mis-listed in
  `acquire_only_01/inventory.json`) can never reach synthesis.
- A selected source that yields zero proposals is reported as `NO_PROPOSALS`
  (not `COMPLETE`) with an explicit per-source `rejection_reasons` map read
  from the factory's `synthesis-decisions.json`.
- Regression coverage: `tests/test_zenodo_production.py` adds two mocked-provider
  integration tests — one proving an eligible verified source triggers synthesis
  and progresses through reference validation and export, the other proving a
  zero-proposal run returns `NO_PROPOSALS` with the recorded reason.

## Exact fresh-pilot command, 3 synthesis calls and 3 independent solves

Run from the authenticated operator terminal (`ml26` active, Docker running,
Codex logged in, `SWISSAI_RESEARCH_API_KEY` exported). This writes a NEW run
directory and a NEW batch, so it preserves `production_pilot_01`, the existing
receipts, budgets and all 29 accepted tasks:

```bash
SWISSAI_RESEARCH_API_KEY=…  python scripts/scientific_task_pipeline.py produce \
  --state data/raw/zenodo-task-factory \
  --output experiments/runs/production_pilot_02 \
  --batch batch-07 \
  --target 3 \
  --execute \
  --provider swissai \
  --synthesis-budget 3 \
  --solve-budget 3 \
  --attempts 2 --max-attempts 1 \
  --workers 2 --execution-seconds 40 \
  --reasoning medium
```

`--synthesis-budget 3` caps synthesis at 3 provider calls and `--solve-budget 3`
caps blinded solving at 3 independent solves; both are hard ceilings enforced by
the file-locked reservation ledgers. Eligible sources require their asset bytes
to be cached; prepend `--acquire N` only to fetch fresh CC-licensed sources
first (a bounded network step), which is a new acquisition and is out of scope
for a pure re-run.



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

## Persistent multi-wave campaign controller (7 December 2026)

`scripts/zenodo_autoproduction.py` is the campaign driver that runs
`zenodo_production.produce` wave after wave toward a **cumulative** target. It
re-implements no stage. It adds the pieces the single-wave tool lacks: a
cumulative target read from the authoritative ledger
(`reports/final-acceptance.json`), hard campaign ceilings (wall-clock, combined
NEW synthesis requests, NEW solver attempts), a capability preflight, an
atomic resumable checkpoint (`campaign-state.json` written via temp + replace),
an append-only `campaign-log.jsonl`, auto-scaling wave sizes (10 → 25 → 50 →
100) and a zero-progress stop rule so a route that cannot produce is abandoned
rather than looped.

```bash
# Read-only status (spends nothing):
python scripts/zenodo_autoproduction.py status \
  --campaign-dir experiments/runs/campaign_01 \
  --state data/raw/zenodo-task-factory-phase2 --target 1000

# Plan the waves without spending anything:
python scripts/zenodo_autoproduction.py run \
  --campaign-dir experiments/runs/campaign_01 \
  --state data/raw/zenodo-task-factory-phase2 --target 1000 --dry-run

# Bounded real pilot (operator terminal, key exported, ~10-25 new calls):
export SWISSAI_RESEARCH_API_KEY=...   # never echoed or committed
python scripts/zenodo_autoproduction.py run \
  --campaign-dir experiments/runs/pilot_01 \
  --state data/raw/zenodo-task-factory-phase2 \
  --target 130 \
  --max-synthesis-requests 25 \
  --confirm-external

# Autonomous production toward 1000 (then re-run with --target 10000):
nohup python scripts/zenodo_autoproduction.py run \
  --campaign-dir experiments/runs/campaign_01 \
  --state data/raw/zenodo-task-factory-phase2 \
  --target 1000 \
  --confirm-external \
  --acquire-per-wave 20 \
  > experiments/runs/campaign_01/campaign.out 2>&1 &
echo $!   # PID to monitor (tail campaign.out) or stop (kill PID)
```

**Monitor:** `tail -f experiments/runs/campaign_01/campaign.out` or read
`campaign-state.json` / `campaign-log.jsonl`. **Stop:** `kill <PID>` — the
checkpoint is written after every wave and the controller holds an exclusive
`campaign.lock`, so a stop never loses completed waves and a second controller
cannot double-spend. **Resume:** re-run the identical `run` command; completed
waves are skipped by their campaign-namespaced batch name, the reservation
ledger is read (never reset), and a stale BLOCKED marker is cleared.

### Integration contract (verified 7 December 2026)

* **Inference accounting** is the authoritative reservation-ledger delta
  (`model-synthesis-cache/model-budget.json`, read via the factory's own
  `model_inference_invocations`), not a field `produce` never wrote. Each
  wave's per-wave NEW-call budget is translated into a **cumulative** ceiling
  (`reserved_before + new_calls`) so a historical reserved count no longer
  starves every wave of calls. The factory's 200-call cumulative cap is
  respected (`FACTORY_CALL_CAP_REACHED`), never silently exceeded.
* **Solver accounting** counts every attempt (SOLVED, WRONG_ANSWER, INFRA,
  timeouts) from the per-task `solver-state.json` receipts and sums real tokens
  and seconds.
* **Wave semantics** classify the real outcome
  (`ALL_CANDIDATES_REFERENCE_BLOCKED`, `ALL_CANDIDATES_DUPLICATE`,
  `NO_PROPOSALS`, `PRODUCED_NEW_TASKS`, ...) instead of echoing COMPLETE.
* **Rights (fix #7):** a Swiss AI (or rich-v2) wave transmits source material
  externally and requires explicit `--confirm-external`. Delivery eligibility
  (`data_rights`) in the committed rights files is never treated as
  external-inference permission.
* **Acceptance (fix #6):** `zenodo_factory_final.discover_packages()` now
  matches `campaign-*` as well as `batch-*`, so genuinely accepted campaign-wave
  tasks appear exactly once in the authoritative ledger; wave packages are
  campaign-namespaced to avoid cross-campaign collisions.


### Honest offline fallback

If `SWISSAI_RESEARCH_API_KEY` / `SWISSAI_BASE_URL` are not set (Route B
synthesis unavailable) and `--offline-ok` is not given, the controller does not
fake production. It runs the offline inventory (no `--execute`, zero inference)
and writes `blocked-queue.json` with the exact reason, the live accepted count,
the per-queue source breakdown, the rights-cleared candidate pool and the next
action, then exits `BLOCKED`. Measured on the 7 December state: 112 accepted,
888 short, synthesis blocked (no key), Codex available but idle because there
is no new candidate to solve without synthesis first. Delivery wave packages
go under `campaign-wave-NNN`, never overwriting the committed `batch-01..15`.


## Source-grounded extraction route (POSEIDON-inspired, 7 December 2026)

### Why it exists — the measured rich-v2 failure

The rich-v2 campaign `experiments/runs/rich_production_20261207_050408` made six
Swiss AI requests on six notebooks and produced **two invalid plans and zero
compiled candidates**. The cause was not the API or the orchestration: the
rich-plan context builder fed the model **old task-specific column projections**
instead of the full original dataset schema, so the model correctly refused the
notebooks whose original computation needs columns those projections dropped.

| Notebook | Model-reported reason | Root cause (measured) |
|---|---|---|
| 11264 | missing `n` and full replicate/context columns | assets projected to `['R1']` and `['R1','R2']`; the source needs `n,R1,R2,R3,CPU,Tool,Specie` |
| 18923 | `cond` and `short_name` split across two projections | two assets `['short_name','CFU_od_ml']` and `['cond','CFU_od_ml']`; the joint groupby needs both in one table |
| 18914 | missing experimental-condition columns | projection dropped the condition columns |
| 19661 | missing sequence data and Subunits | projection kept only derived scores |
| 18913 | mathematically incorrect model formulas | DSL could not express the source equation |
| 5862 | empty response | — |

### What the route does

`scripts/zenodo_source_grounded.py` extracts an executable **scientific seed**
from the original notebook cells at the pinned commit and resolves the **full
required columns from the checksum-pinned original dataset** (`projection`
omitted — every column shipped). The seed is a curator-reviewed, source-derived
reference program (`src/scientific_notebook_agents/source_grounded/`) that
preserves the original formula, filtering, grouping, missing-value policy, units
and ordering. Because the pinned Docker reference image carries no third-party
packages, the reference is re-expressed in the standard library (it even parses
the `.xlsx` with `zipfile`+`xml.etree`). An **independent** pandas/scipy oracle
is computed off-host and cross-checked byte-for-byte against the reference before
any task is emitted, so acceptance never rests on oracle sensitivity alone. The
emitted `reviewed_program` recipe then runs through the existing factory
reference, evaluator, dedup and solver stages unchanged. The route is fully
offline: zero external model calls, zero remote submissions.

Models may *describe or adapt* a seed; they are never required to reconstruct
the mathematics. Ambiguous candidates stay in the non-blocking review queue.

### First real-source milestone (measured, local)

`experiments/runs/source_grounded_pilot_01/` (private, gitignored):

* **`task_zenodo_11264_v2_source_throughput_fold`** — throughput
  `n/R*60` for R1/R2/R3 melted to 207 records, then fold-change against the
  `mlst` baseline (`iloc[3]`), original row order preserved. **2 byte-identical
  network-off Docker runs, 414 values checked**, SYNTHETIC negative control
  rejected; independent pandas oracle max abs error 0.0.
* **`task_zenodo_18923_v2_source_colony_gmean`** — joint `(cond, short_name)`
  geometric mean of `CFU_od_ml`, zero-group → 0.0 behavior preserved, 24 groups
  sorted lexicographically. **2 byte-identical network-off Docker runs, 24
  values checked**, SYNTHETIC negative control rejected; independent scipy oracle
  max abs error 0.0.
* Both recover the columns the rich-v2 projections dropped (18923 recovers
  `cond`, `short_name`, `CFU_od_ml` together; 11264 recovers `n,R1,R2,R3,CPU,
  Tool,Specie`), both are **Stage G 8/8 controls**, and both are distinct from
  the prior single-metric tasks (`_mlst_runtime_describe`,
  `_colony_cfu_by_condition`, ...) by oracle fingerprint and row/value counts.
* **FINAL_ACCEPTED stays 112**: these two are EVALUATOR_VALIDATED and await
  operator-gated Stage H blinded solving; no task is accepted without
  independent solver evidence.

### Exact operator commands

Bounded source-grounded **local** production (no external calls, no remote
submission). Generate the recipes, run the factory Docker reference, export and
run the Stage G evaluator:

```bash
RUN=experiments/runs/source_grounded_pilot_01
# 1. Generate source-derived reviewed_program recipes + independent oracle cross-check
python -m scripts.zenodo_source_grounded generate --run "$RUN" --id 11264 18923

# 2. Isolated factory state: symlink the shared caches, copy the two source records
ST=$RUN/factory_state; mkdir -p "$ST/sources"
for d in inputs notebooks licenses license-receipts; do
  ln -sfn "$PWD/data/raw/zenodo-task-factory-phase2/$d" "$ST/$d"; done
cp data/raw/zenodo-task-factory-phase2/sources/{11264,18923}.json "$ST/sources/"

# 3. Factory Docker reference (network-off, read-only, cap-drop ALL; 2 runs + negative control)
python -m scripts.zenodo_task_factory batch --state "$ST" \
  --recipes "$RUN/recipes.json" --cached-only --id 11264 18923

# 4. Export the validated tasks into a private package, then Stage G (8 controls each)
python -m scripts.zenodo_task_factory export --state "$ST" --output "$RUN/package" --id 11264 18923
python scripts/zenodo_factory_evaluator.py --package "$RUN/package" --output "$RUN/evaluator_stageG"
```

Importing approved teammate-recovered notebooks into the factory state (dry-run
first; `--apply` only after review):

```bash
python scripts/zenodo_import_recovered.py --manifest /path/to/recovery-manifest.json \
  --state data/raw/zenodo-task-factory-phase2            # preview
python scripts/zenodo_import_recovered.py --manifest /path/to/recovery-manifest.json \
  --state data/raw/zenodo-task-factory-phase2 --apply    # stage after review
```

Continuous hybrid campaign with a single aggregator, source-grounded route,
through the existing controller (fully offline; the produce wave runs
reference + evaluator locally, Stage H solving stays operator-gated):

```bash
# Read-only status (spends nothing)
python scripts/zenodo_autoproduction.py status \
  --campaign-dir experiments/runs/campaign_source_grounded

# Plan the waves (spends nothing)
python scripts/zenodo_autoproduction.py run \
  --campaign-dir experiments/runs/campaign_source_grounded \
  --synthesis-route source-grounded --source-grounded-id 11264 18923 \
  --target 114 --no-codex-probe --dry-run

# Run (offline); candidates enter the non-blocking review queue. A human reviewer
# releases a verified candidate with --rich-reviewed-id (repeatable).
python scripts/zenodo_autoproduction.py run \
  --campaign-dir experiments/runs/campaign_source_grounded \
  --synthesis-route source-grounded --source-grounded-id 11264 18923 \
  --target 114 --no-codex-probe --offline-ok \
  --rich-reviewed-id task_zenodo_11264_v2_source_throughput_fold \
  --rich-reviewed-id task_zenodo_18923_v2_source_colony_gmean
```

Hardened offline launcher (scrubs Swiss AI / OpenAI / Codex credentials from
the child env, forces `--provider cli --no-codex-probe`, pins the offline
route — it **cannot** reach an external model or Codex even if the operator's
shell has a key loaded):

```bash
CAMPAIGN=experiments/runs/campaign_offline \
  bash scripts/operator/run_offline.sh --target 1000 --hours 12 --id "11264 18923"
```

Stopping and resuming: the controller is resumable — re-run the identical
`run` command against the same `--campaign-dir`. It never re-runs a finished
wave, stops on `--target`, `--wall-clock-seconds`, the zero-progress limit or an
explicit blocker, and prints the exact resume command. A `status` call is
read-only.

Submitting Jed (Slurm) extraction/preparation workers and a genuine Kuma L40S
inference worker: see `docs/HPC_SOURCE_GROUNDED.md`. These remain **operator
terminal + authorization only**; none were submitted in the engineering
session, per the no-remote-submission constraint.

### Pilot before scaling

Run `--id 11264 18923` first (the two-notebook pilot above). Only after it
passes the local reference + Stage G should the operator register more reviewed
seeds in `src/scientific_notebook_agents/source_grounded/` and widen
`--source-grounded-id`. Each new seed needs per-source column-schema and
data-rights review; a seed without a reviewed rights record is skipped, never
invented.
