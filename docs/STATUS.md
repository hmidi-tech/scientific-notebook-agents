# Project status — 3 December 2026

> Latest entry: [Final submission (16 December 2026, evening)](#final-submission-16-december-2026-evening).
> Sections below are kept as historical records.

The team has a D3-Gym task-creation pilot, two archived solver submissions,
independent evaluator and geostatistical results, a measured notebook corpus
funnel, and a contributor-recorded notebook recovery case. Benchmark-solving
trials under the project's blinded protocol remain `NOT_RUN`.

| Workstream | State | Evidence |
|---|---|---|
| Task 389 creation | CONTRIBUTOR_REPORTED, Stages 1–4 complete | Codex accepted 1/1 candidate at Stage 1. The isolated reference ran at Stage 2 and all 24 numerical cells matched a standard-library calculation. Stage 3 PASS was a model judgment. The generated evaluator accepted gold and rejected one SYNTHETIC wrong CSV in Docker. The raw receipts remain outside this checkout. [Workflow and provenance](TRACK_A2_REAL_TASK_PLAN.md) |
| Yebari's Task 95 submission | CODE_AND_PREDICTION_ARCHIVED | The archived PDB matches the SHA-256 of Amine's trusted native control. A native run of Yebari's solution and its execution receipt are unavailable. [Artifact receipt](../reports/d3-team-integration-20261119.json) |
| Amine's Task 95 reference and controls | TESTED_REAL | 60 atoms; Decimal reference checked against a float oracle; RMSD 0.00051026 Å. Native evaluator accepted 2 positive controls and 3 contract violations, rejected 14 negatives, and accepted 2 review-required controls. Trusted `run_and_eval` and sealed evaluation agreed on output hash and verdict. [Native evidence](TASK95_REAL_RESULTS.md) |
| Yebari's Task 290 submission | CODE_AND_PREDICTIONS_ARCHIVED | Two 92 × 112 grids, three plots and model information were archived with the solution and two earlier CSV-format attempts. Native `run_and_eval` remains `NOT_RUN`. [Artifact receipt](../reports/d3-team-integration-20261119.json) |
| Amine's Tasks 88 and 290 work | STATIC_SOURCE_INSPECTION; Task 290 TESTED_REAL cross-validation | Stopped images inspected and real inputs hashed. Task 290 pooled kriging RMSE was 2.129 versus 2.969 for latitude OLS across 493 held-out station predictions. Image runtime, gold agreement and plot semantics remain unverified. Task 88 native controls remain `NOT_RUN`. [Input and cross-validation evidence](ADDITIONAL_TASKS_INSPECTION.md) |
| Gold-free release and agent benchmark | BLOCKED / NOT_RUN | Export and freeze guards are tested offline. A rights-cleared input package, a separate solver read boundary, and model transport are pending. No benchmark performance rate is available. [Isolation protocol](ISOLATION_PROTOCOL.md) |
| Zenodo corpus | REAL_METADATA_ANALYSIS | Verified database and schema; historical flags give 27,271 → 1,203 → 879. Exploratory counts 1,287/947 include 84/68 timeout records, respectively. The six-license selection of 426 is exploratory. [Definitions and SQL](FUNNEL_ANALYSIS.md) |
| Notebook recovery | CONTRIBUTOR_REPORTED for 22652; STATIC_SOURCE_INSPECTION for the three metadata candidates | The tracked 22652 receipt reports 15 numerical checks per run over two runs, a rejected SYNTHETIC wrong value and repaired frame-bound checks for two animations. Fresh replay, representative sampling and Zenodo-to-D3-Gym creation are `NOT_RUN`. [Recovery pilot](../experiments/track_b_notebook_22652/README.md) · [Source audit](../reports/zenodo-20261118/notebook-source-audit-v2.json) |
| Zenodo 22652 standalone Stage 2 reference | TESTED_REAL / PASS | One isolated Docker run exited 0 and verified 15/15 values against each reference with maximum absolute error 0.0. Runtime was 0.527474 s and cleanup was confirmed. Full notebook replay and D3-Gym creation remain `NOT_RUN`. [Experiment log](EXPERIMENT_LOG.md#2026-11-24--zenodo-22652-standalone-stage-2-reference-rehearsal) |
| Zenodo 22652 direct Stage 1 API | TESTED_SYNTHETIC / REAL NOT_RUN | The pinned filter consumed four loopback mock verdicts on the exact candidate. One accepted copy preserved all five hashes and three invalid cases copied nothing. The proposed hosted `qwen3-32b` was retired. A replacement model and single-call authorization are pending. [Runbook](NOTEBOOK_PROTOCOL.md#model-studio-provider-check-and-conditional-authorization) |
| Zenodo 22652 objective 3 follow-up, 27 November | Stage 1 TESTED_REAL (prior Codex CLI); Stage 2 REUSED_VERIFIED_REFERENCE; `creation_01` & `creation_02` Stage 3 FAILED; Stages 4 & evaluator execution NOT_RUN | Verified prior Stage 1 (`107e5052...`) and Stage 2 (`d025f0f9...` / `e2c8f62f...`). `creation_01` failed at Stage 3 host init (`FileNotFoundError` on `calls/judge` before launching `codex exec`, 0 tokens) and is preserved. After fixing `scripts/zenodo_22652_codex_transport.py` and verifying Docker (`29.9.3`, `/usr/bin/docker`, `seccomp`, pinned `python@sha256:1aaa65...`), authorized `creation_02` (`preflight.json` `f67b4404...`) launched 1 real `codex exec` Stage 3 Judge call (`3.07` s), which failed (`NONZERO_EXIT` rc 1) on ChatGPT usage limit (`try again at 8:37 AM`); `usage: null`, Stage 4 and 12 Docker controls remain `NOT_RUN`. Both `creation_01` and `creation_02` are preserved as audit records; next attempt requires quota reset and fresh `creation_03` preparation/authorization. [Meeting update and demo](OBJECTIVE_3_20261127.md) · [Runbook](NOTEBOOK_PROTOCOL.md#objective-3--one-shot-https-and-verified-reference-handoff) |
| Codex creation transport | STATIC_SOURCE_INSPECTION / TESTED_SYNTHETIC | The patched checkout was at the pinned D3-Gym SHA. Python resolved the regular CLI (0.171.0); the separate 0.93.0 installation lacked `--ephemeral`. The versioned patch has explicit CLI selection and a tested final-message transport. Authenticated experiments are `NOT_RUN` in this audit. [Workflow audit](D3_WORKFLOW_AUDIT.md) |
| Zenodo recovery estimate (26 November) | TESTED_REAL, EXPLORATORY | Stratified draw of 20 from 14,614 archived failures. Nine offline baselines and two validated numerical recoveries yielded one task with reviewed code and data rights. The other 19 remain unresolved for task use. [Study report](../reports/track-b-recovery-estimate.md) |
| Zenodo Python recovery (3 December) | TESTED_REAL and SYNTHETIC | Of 40 purposively selected Python notebooks without archived execution rows, 23 ran twice headless and 23 yielded checked calculations. There were 34 distinct IDs across those outcomes and two real-input task specifications with reviewed terms. [Recovery report](../reports/track-b-python-recovery.md) |
| Zenodo Python recovery campaign (3 December) | TESTED_REAL | 572 of 4,524 Python notebooks attempted. 434 additional complete headless recoveries, 457 including the prior pilot, and 45 partial recoveries with the same majority of code cells passing twice. [Campaign report](../reports/track-b-python-campaign.md) |
| Zenodo notebook catalog | REAL_METADATA_ANALYSIS | 879 historical notebook records; 400 match the exploratory license filter. Current availability, data rights and task suitability remain subject to verification. [Catalog](../reports/zenodo-reproducible-notebooks.json) |
| Engineering and delivery | READY_FOR_TEAM_REVIEW | Installable package, offline checks and CI workflow. Scientific report and supervisor material remain drafts for team review. [Contribution workflow](../CONTRIBUTING.md) |

Task 95 registry acceptance gates are G0/G2 PASS, G1/G3/G4 BLOCKED, and
G5/G6 NOT_RUN. The trusted-reference and evaluator-control measurements inform
G3/G4 review. Tasks 88 and 290 retain G0 PASS only. Task 207 and Task 525 creation
remain `NOT_RUN`. See [current blockers](BLOCKERS.md) and the
[experiment log](EXPERIMENT_LOG.md) for historical attempts and receipts.

The 23 November baseline reproducer passed 225 tests and skipped the two
opt-in resource checks. The checks ran in `ml26` with Python 3.12.14.
The package already declares NumPy and SciPy for spatial analysis. The
new curator adapter and the optional pricing path add no dependencies.

The readiness update passed 240 tests and skipped the two opt-in resource
checks in `ml26`. The SYNTHETIC pinned-workflow checks exercised Stages 1,
3 and 4, null usage receipts without LiteLLM, and timeout cleanup for a
launcher with a descendant. Those checks were synthetic.

The Objective 3 continuation check in `ml26` (Python 3.12.14) passed
371 tests with 2 opt-in skips, passed Ruff lint and format checks, and
completed offline preparation and Codex CLI isolation verification for
`experiments/runs/zenodo_22652_creation_01` with 0 new external model calls.

## Team direction — December 2026

The entries above preserve historical experimental states.

- Objective 2 (Omar): discover and recover scientific notebooks.
- Objective 3 (Amine): adapt Zenodo sources to the D3-Gym
  candidate format and validate the existing Codex workflow.
- Objective 1 (Simo): perform task-creation runs with open models.
- Supervisor guidance reported by Amine: tool execution is
  permitted provided there is no unauthorized data leakage.
- Historical rejected runs retain their original status.
- New candidates and end-to-end results require actual
  execution and verification.

## Objective 3 delivery — 4 December 2026

The curator batch includes task 18879 from Omar's recovery study and tasks
4083 and 74 from the Zenodo catalog. All three passed two isolated Docker
reference executions. Task 4083 completed Codex task creation through
filter, Judge and evaluator generation using four ChatGPT CLI invocations.
The generated evaluator passed seven of eight expanded controls. The
curator-corrected tolerance passed all eight controls in Docker. Simo's
open-model runs and blinded solving are `NOT_RUN`.
[Handoff and evidence](../experiments/zenodo_d3_batch/README.md)

## Zenodo task factory — Batch 01

The factory ranked 879 catalog records and inspected 39 acquired notebooks
in a 40-source review batch. Ten exported candidates from eight notebooks
passed two isolated reference replays each. New model-based D3-Gym creation
and blinded solving remain `NOT_RUN`.
[Factory handoff and evidence](../experiments/zenodo_d3_factory/README.md)

## Zenodo task factory — Batch 02 (5 December 2026)

Continuation of the interrupted Phase 2 factory run. The phase-2 state now
holds 99 ranked/acquired sources (96 distinct notebook contents, 23
repositories, 243 static subtask signals). Nine candidates from eight
notebooks were exported to `batch-02`, each passing two isolated
network-disabled Docker reference executions against an independent exact
rational oracle with a rejected SYNTHETIC negative control (18 runs, 1604
values checked, maximum absolute error 1.1e-13). Total available curator
candidates: 22 (3 pilot + 10 batch-01 + 9 batch-02).

The automated unattended synthesis backend
(`scripts/zenodo_factory_synthesis.py:ModelBackend`) is implemented and
wired into the orchestrator (`synthesize --model-synthesis`): configurable
authorized CLI/model, budgeted via a file-locked reservation ledger, cached
and resumable, with structured-proposal validation and failure containment.
It is distinct from template and session synthesis and labels output
`UNATTENDED_MODEL`. It contributed zero recipes to the delivered batch. A
full offline demonstration (local SYNTHETIC stand-in CLI, no real provider)
produced two model proposals that then passed two Docker executions each.
No external model provider was invoked in this session; D3-Gym model
creation and blinded solving remain `NOT_RUN`.
[Batch-02 handoff](../experiments/zenodo_d3_factory/batch-02/README.md) ·
[Measured results](ZENODO_FACTORY_MEASUREMENTS.md)

## Zenodo task factory — Batch 03 (5 December 2026)

Production Phase 3. The phase-2 state was extended with 27 diverse acquired
notebooks (now 126 sources, 125 acquired, 304 static subtask signals). A new
deterministic provenance extractor (`scripts/zenodo_factory_rights.py`)
produced dataset-eligibility evidence without inferring data rights from any
code license: 4 content-licensed sources auto-covered data (9 pinned rights
records), 38 code-licensed data files were flagged for review, 20 had no
license. Three new reference-validated candidates from two notebooks were
exported to `batch-03` in two new scientific domains (microbial physiology,
structural biology): 6 isolated Docker runs, 50 values checked, each with a
rejected SYNTHETIC negative control. A prepared fourth candidate
(`22606_bsp_mass_fractions`) was blocked at delivery because its
Dempster-Winter table is third-party published reference data that the
CC-BY-4.0 repository cannot relicense. Two distinct tasks (pH, OD600) came
from one notebook. Total available curator candidates: 25 (3 pilot + 10
batch-01 + 9 batch-02 + 3 batch-03).

An authorized Codex CLI synthesis adapter
(`scripts/zenodo_synthesis_codex_cli.py`) is implemented and wired: one
bounded, read-only `codex exec` call per source in an isolated empty
workspace (no gold/oracle readable), JSON-schema constrained, budgeted,
cached and resumable. A real authorized run was attempted on a previously
unprocessed source (notebook 5859 fingeRNAt interactions, no prewritten
recipe): one `codex exec` call was made, but the ChatGPT account's Codex
quota is exhausted (default model `gpt-6.2-sol`; usage limit reported), so it
produced 0 `UNATTENDED_MODEL` candidates. Inference was stopped, state
preserved, budget reset; the exact resume command is recorded. `ModelBackend`
now labels stand-in runs `SYNTHETIC_BACKEND` so they can never be counted as
genuine model results. The paired recovery experiment has three measured
cases: two successful dependency-slice recoveries (22642, 22662) where the
full notebook aborts on a missing dependency, and one inconclusive case
(19519, pandas absent from the pinned image). D3-Gym model creation and
blinded solving remain `NOT_RUN`.
[Batch-03 handoff](../experiments/zenodo_d3_factory/batch-03/README.md) ·
[Measured results](ZENODO_FACTORY_MEASUREMENTS.md)

## Zenodo task factory — Batch 04, genuine unattended synthesis (5 December 2026)

Production Phase 4. The first batch whose recipes were generated by an actual
unattended model. One real `codex exec` call (account default `gpt-6.2-sol`,
medium reasoning, ~10 s) received the context of a previously unprocessed
source (notebook 5859, fingeRNAt `DETAILED-all-data.tsv`, 10369 RNA-ligand
interaction rows) with the dataset column schema but no gold program or
oracle. The Codex subprocess ran read-only in an isolated empty workspace
with a throwaway `HOME` and a scrubbed environment (only `CODEX_HOME`
preserved), so it could not read repository gold, oracles, credentials or
unrelated content. The model chose to summarize RNA-ligand contact
`Distance` by `Interaction` type (a `summary` count and a `describe`). Both
proposals passed two isolated Docker executions against the independent
exact-rational oracle (9 groups; 18 and 90 values; max abs error 4.4e-16;
negative controls rejected) and were exported to `batch-04` as genuine
`UNATTENDED_MODEL` candidates. The model's scientific choices were untouched;
the factory added only mechanical plumbing (pinned input, tab-delimiter
projection, independent oracle). Total available curator candidates: 27
(3 pilot + 10 batch-01 + 9 batch-02 + 3 batch-03 + 2 batch-04). D3-Gym model
creation and blinded solving remain `NOT_RUN`.
[Batch-04 handoff](../experiments/zenodo_d3_factory/batch-04/README.md) ·
[Measured results](ZENODO_FACTORY_MEASUREMENTS.md)

## Stages G, H, I closed on the 27 candidates (5 December 2026)

The three downstream gates that were `NOT_RUN` are now closed for the existing
corpus, with real evidence and no weakened criterion.
[Full report](PRODUCTION_STAGE_GHI_20261205.md) ·
[Ledger](../reports/final-acceptance.json)

- **Stage H, independent blinded solver** (Antonio's December 4 requirement):
  new `scripts/zenodo_factory_solver.py` runs a fresh isolated Codex session
  (scrubbed env, throwaway HOME, `--sandbox workspace-write`, network off)
  that sees only `task_instruction.txt` and `benchmark/datasets/`. A sentinel
  decoy probe confirms the workspace leaks no gold/credential and no path
  escapes it. The solver program runs in the same network-disabled, read-only,
  cap-dropped Docker sandbox and its output is checked against the independent
  oracle. **27/27 tasks solved on the first attempt; isolation verified for
  all.** ~413,838 Codex tokens over 26 recorded calls, mean 31.3 s/solve,
  model `gpt-6.2-sol`, medium reasoning, individual subscription (sequential).
- **Stage G, validated evaluator**: new
  `scripts/zenodo_factory_evaluator.py` emits a strict `FACTORY_DETERMINISTIC`
  `eval_script.py` per task from the output schema and verified gold output,
  validated with the existing 8-control harness in Docker. **All 27 pass all
  8 controls.** This is distinct from the upstream D3-Gym model-generated
  evaluator, which only `task_zenodo_4083` has; the pinned D3-Gym model
  workflow for the other 26 remains `NOT_RUN`.
- **Stage I, dedup and acceptance**: new `scripts/zenodo_factory_final.py`
  aggregates all gates and deduplicates at three levels, collapsing the
  count-only task into its describe superset. Result: **26 unique
  FINAL_ACCEPTED scientific tasks across 21 distinct notebooks** (27
  candidates, 1 strict-subset duplicate). 25 eligible-pending-review for
  training, 2 model-synthesized pending institutional permission. No dataset
  published, no training launched.
- **Unified entry point**: `scripts/scientific_task_pipeline.py`
  (`status` / `evaluate` / `solve`) chains these stages resumably. The full
  test suite stays green (366 passed, 59 skipped).

## Swiss AI experimental backend + batch-05 describe repair (6 December 2026)

Continuation from checkpoint `a1e5a10`. No existing component was rebuilt.

- **Swiss AI inference backend** (`scripts/zenodo_swissai_backend.py`): a
  minimal OpenAI-compatible adapter for the EPFL/CSCS Swiss AI Research
  Platform, plugged into the existing `ModelBackend` as a pluggable HTTP
  *transport* (the CLI path is unchanged; the two are mutually exclusive).
  Configurable model/base-URL, environment-only auth
  (`SWISSAI_RESEARCH_API_KEY`), thinking on/off via
  `chat_template_kwargs`, configurable token budget and timeout, structured
  JSON validation, request/token accounting, content-addressed cache,
  bounded single-call budget ledger, resume. Every attempt resolves to one
  typed outcome (OK / MISSING_CREDENTIALS / MISSING_ARGUMENT /
  TRANSPORT_FAILURE / HTTP_ERROR / INVALID_JSON / EMPTY_COMPLETION /
  TOKEN_BUDGET_EXHAUSTED / DEPENDENCY_MISSING); an infrastructure failure is
  never converted into an empty scientific proposal. Implemented and tested
  **offline** with a mocked `requests.post` (16 new tests); the key is
  intentionally unavailable in this session and is never printed, cached,
  logged, or committed. Verified model `SwissAI-Research/Qwen/Qwen3.8-27B`;
  five other listed models are selectable via `--model`. Wired into the
  orchestrator as `synthesize --backend-provider swissai`. Treated as an
  **experimental backend**; Codex stays the official solver until Antonio
  approves otherwise. No real provider was contacted here. [Backend
  doc](SWISSAI_BACKEND.md)
- **batch-05 describe ambiguity repaired**:
  `recipes.require_column_arity` now rejects a `describe`/`summary` recipe
  with other than one column (and the relational templates with other than
  two), and the `describe` instruction states the single measured column and
  the exact five-value output width. The ambiguous
  `task_zenodo_22604_model_53ec7a5710` evidence is invalidated
  (`.INVALIDATED.json`); it was `EVALUATOR_VALIDATED`, never accepted. A fresh
  independent candidate `task_zenodo_22604_knee_angle_describe` (one column,
  explicit structure) is REFERENCE_VALIDATED by two network-disabled Docker
  runs against the independent exact-rational oracle (10 values checked,
  byte-identical reruns, rejected SYNTHETIC negative control). Its blinded
  re-solve (Stage H) and evaluator (Stage G) are NOT_RUN.
  [Batch-05 repair](../experiments/zenodo_d3_factory/batch-05/README.md)
- **Counts (unchanged acceptance)**: FINAL_ACCEPTED stays **27 unique** tasks
  across 22 notebooks; the describe repair does not change the accepted count
  (the ambiguous task was never accepted; the corrected candidate is
  reference-only). 29 reference-validated candidates + 1 new corrected
  reference-validated describe. Test suite: **387 passed, 59 skipped**; Ruff
  clean.
- **Remaining blockers**: real Swiss AI inference and the bounded production
  tranche need the operator's authenticated terminal (exact commands recorded
  in `SWISSAI_BACKEND.md`); the corrected describe candidate's Stage G/H and a
  broad new synthesis tranche need rights-eligible sources in the phase-2
  state (most fresh catalog sources are code-licensed only, review-required).

## Swiss AI tranche acceptance + stale-export repair (6 December 2026)

Converted the genuinely new candidates from
`experiments/runs/swissai_20261206T001256Z/` (Swiss AI
`SwissAI-Research/Qwen/Qwen3.8-27B`, `UNATTENDED_MODEL`) into accepted tasks.
No new Swiss AI inference was run; only the recorded proposals were reviewed.
[Batch-06 handoff](../experiments/zenodo_d3_factory/batch-06/README.md)

- **Two newly accepted tasks** (`batch-06`): `task_zenodo_22642_model_192c0d5c94`
  and `task_zenodo_22642_model_af4ab3e6d9` — Pearson correlation of
  `r_elbow_flex` vs `BIClong` on `f_elbowflexors.mot` and `r_elbowflexors.mot`.
  Data rights: author-exported OpenSim arm26 model tables in the CC BY 4.0 BMC
  repository (Duarte & Watanabe, doi:10.5281/zenodo.4599319; arm26 CC BY 3.0),
  verified against the notebook source (cells 21–26) — published model
  parameters, not third-party experimental data. Each passed two network-off
  Docker reference runs, Stage G `FACTORY_DETERMINISTIC` evaluator 8/8 controls
  (`experiments/runs/evaluator_stageG_batch-06`), and Stage H fresh blinded
  Codex solve with verified isolation and SOLVED Docker verification
  (`experiments/runs/solver_stageH_batch06`; account-default model, medium
  reasoning; ~15.0k and ~17.2k tokens). Distinct from each other and from the
  pre-existing `task_zenodo_22642_elbow_forces`.
- **Three blocked on data rights** (`22606` describe of `Mass` over
  `BSP_DempsterWinter.txt`, `BSPfemale_ZdeLeva.txt`, `BSPmale_ZdeLeva.txt`):
  canonical published body-segment-parameter tables (Dempster/Winter; de Leva
  1996 from Zatsiorsky–Seluyanov). Reference-valid but third-party; the CC-BY-4.0
  repo cannot relicense them. Same precedent as `22606_bsp_mass_fractions`.
- **Seven rejected proposals**: six multi-column `summary`/`describe` recipes
  (ambiguous single-metric over 4–10 columns; rejected by the column-arity rule
  at preparation, NOT mechanically split to inflate counts) and one headerless
  matrix (`22624`, `all.frc` has no header; schema not establishable from
  source, left BLOCKED).
- **Stale-export bug fixed**: the invalidated two-column describe
  `task_zenodo_22604_model_53ec7a5710` had been exported into the committed
  `batch-05` despite its recipe conflict (its blinded re-solve actually failed
  WRONG_ANSWER). It is now invalidated in factory state, removed from the
  `batch-05` package (its reusable receipt deleted, the `.INVALIDATED.json`
  audit record preserved), and blocked by two new guards:
  `zenodo_task_factory.export_consistency` re-validates column arity at export
  time and skips any `INVALIDATED.json`-marked task; `zenodo_factory_final`
  skips any package task carrying an `.INVALIDATED.json` evidence record. The
  valid correlation `task_zenodo_22604_model_e0e6ccf2d5` stays accepted.
- **Counts**: `reports/final-acceptance.json` now reports **29 FINAL_ACCEPTED**
  across 22 notebooks (30 candidates, 1 duplicate), up from 27 — a net of
  **+2 newly accepted tasks**. Removing the invalidated 22604 describe did not
  lower the accepted count (it was evaluator-validated only, never accepted).
  Isolation verified for all solved tasks. Test suite: **398 passed, 59
  skipped**; Ruff clean.

## Batch robustness + no-inference supply exhaustion (6 December 2026)

Continuation after the Swiss AI tranche acceptance. No existing component was
rebuilt. The priority was more genuinely new accepted tasks, not more
infrastructure.

- **Batch no longer aborts on one bad proposal** (Mission item 6). Before this
  change, two reviewed proposals that collapse to the same task identity, or a
  recipe colliding with a legacy task ID, raised at the top of `process_batch`
  and aborted the entire reference run before a single task executed. Now each
  such recipe is rejected individually as a `BLOCKED` record with an explicit
  reason and the batch continues. A new deterministic pre-flight,
  `recipes.supported_recipe`, rejects structurally unsupported schemas (unknown
  template, wrong column arity, invalid `summary` metric, missing inputs) before
  any dataset download or Docker reference execution, so an invalid schema costs
  no runs. Two regression tests added. Suite: **411 passed, 59 skipped**; Ruff
  clean; preflight OK. The committed `reports/final-acceptance.json` is unchanged
  (verified against a regenerated copy) and stays at **29 FINAL_ACCEPTED** across
  22 notebooks.

- **No new accepted tasks are recoverable without new inference** (Mission items
  5, 7). The 7 REFERENCE_VALIDATED phase-2 tasks absent from the ledger resolve
  to: 2 duplicates of accepted tasks (`18910` pH describe == accepted
  `18910_co2_ph`; `5859` Resolution describe == accepted `5859_xray_resolution`),
  1 strict count-only subset (`5859_model_667dcdb883`), and 3 data-rights-blocked
  Mass describes over the de Leva / Dempster-Winter published body-segment-parameter
  tables (same block already recorded in batch-06). Offline template synthesis over
  all 154 notebooks produced **0** new proposals: the deterministic, no-inference
  supply is exhausted.

- **Where the remaining supply is** (Mission items 2, 9). 93 acquired notebooks
  carry at least one scientific signal but have no recipe yet; only 14 of 154
  notebooks have been touched. Converting them needs either bounded model
  synthesis (Swiss AI / Codex) from the operator's authenticated terminal, or
  manually reviewed recipes with per-source column-schema and data-rights review.
  The highest-ranked unexploited sources with permissive code licenses include
  16042 (Apache-2.0, 5 signals), 19673 (MIT, 10), 5861 (Apache-2.0, 16), 16217
  (MIT, 8), 6433 (BSD-3, 10), 5862 (Apache-2.0, 6). Data rights must still be
  reviewed per input before acceptance.

Exact operator commands for the bounded authenticated tranche are in
[SWISSAI_BACKEND.md](SWISSAI_BACKEND.md) and the meeting update below. D3-Gym
model-workflow Stage G for the 28 non-4083 tasks and any new blinded solving
remain `NOT_RUN`.

## Mass candidate discovery — 384 generated (6 December 2026)

Generate-first paradigm: candidate discovery is now separate from final
acceptance. Two new offline tools (no factory rebuild):
`scripts/zenodo_mass_discovery.py` and `scripts/zenodo_mass_validate.py`.
Private run directory: `experiments/runs/mass_production_01/` (gitignored).

- **384 candidates generated and saved** from all 154 unique acquired notebooks
  — one per identifiable AST computation — far above the 100–200 target, across
  10 scientific task types (figure reproduction, descriptive and distribution
  statistics, grouped aggregation, regression, correlation, numerical
  integration, time-series resampling, data transformation, classification).
  Each candidate record carries full provenance, an authored scientific
  objective and instruction, resolved inputs, expected output, an execution and
  verification plan, and coexisting status flags. Nothing is discarded: a
  missing dataset, pending license, unsupported computation or possible
  duplicate is a flag, not a drop.
- **Validation** reconciled each candidate against real existing evidence,
  inheriting a measured status only on substantial source-cell overlap:
  366 GENERATED, 14 FINAL_ACCEPTED (duplicate-flagged), 3 REFERENCE_VALIDATED,
  1 INDEPENDENTLY_SOLVED. Flags: DATA_MISSING 369, UNSUPPORTED_COMPUTATION 252,
  LICENSE_PENDING_REVIEW 141, POTENTIAL_DUPLICATE ~54.
- **Staged solver readiness** (`ready-for-solver.json`): ready_now 0 (cached +
  rights-cleared data is saturated), after_data_acquisition **73** across 22
  notebooks (the near-term target: supported computation with pinned inputs not
  yet downloaded), needs_reviewed_program **239** (richer computations).
- **No new FINAL_ACCEPTED** this session and none fabricated: new acceptance
  needs bounded data acquisition + synthesis + reference + evaluator + blinded
  solve, whose exact command (accounting for the 9 already-reserved budget
  calls) is in
  [OPERATOR_COMMANDS.md](../experiments/runs/mass_production_01/OPERATOR_COMMANDS.md).
  The committed ledger stays at **29 FINAL_ACCEPTED**. Suite: 415 passed, 59
  skipped; Ruff clean.

## Zenodo task factory — Batch 09 (mass_production_03, 6 December 2026)

Continuation of `mass_production_01`/`02`. Exploited inputs already recovered
into the phase-2 cache by `scripts/zenodo_resolve_inputs.py` that batches 01–08
had not yet converted, producing **26** new distinct, curator-reviewed
scientific tasks across 9 notebooks and 9 domains (musculoskeletal
biomechanics, classical mechanics, structural biology, genomics QC, microbial
genomics, climate projection, agricultural remote sensing and climate,
microbial physiology). No model inference was run; recipes are
`CURATOR_REVIEWED` and oracle-checked.

- **Reference:** 27 recipes executed in network-disabled, cap-dropped Docker
  against an independent exact-rational oracle (2 runs each); **26
  REFERENCE_VALIDATED**. One recipe
  (`task_zenodo_22604_mp03_knee_vas_correlation`) was found by actual
  oracle-output comparison to duplicate the already-accepted batch-05
  `task_zenodo_22604_model_e0e6ccf2d5` and was removed (not counted).
- **Stage G:** all 26 pass `FACTORY_DETERMINISTIC` evaluators, 8/8 controls
  (`experiments/runs/mass_production_03/evaluator_stageG`).
- **Stage H:** all 26 blinded solver workspaces prepared, isolation verified,
  **0** model calls (`experiments/runs/mass_production_03/solver_stageH`).
  Blinded Codex solving needs authorized quota; the single resumable command
  for all 26 is in
  [OPERATOR_COMMANDS.md](../experiments/runs/mass_production_03/OPERATOR_COMMANDS.md).
- **Rights:** decided per input. demotu/BMC biomechanics data is covered by its
  CC-BY-4.0 content license; the other sources are MIT with author-generated
  data. The pog87/PtitPrince anxiety table was intentionally NOT used (recovered
  from an external data.bris URL, absent from the repo tree at the pinned
  commit — a pinned GitHub URL would be fabricated provenance). The de
  Leva / Dempster-Winter body-segment-parameter tables stay BLOCKED.
- **Counts:** the committed `reports/final-acceptance.json` stays at **43
  FINAL_ACCEPTED** (not rewritten). A preview ledger shows candidates 66→92,
  +26 REFERENCE_VALIDATED, final_accepted unchanged at 43 (acceptance waits on
  Stage H). Package: `experiments/zenodo_d3_factory/batch-09`. Suite 415 passed,
  59 skipped; Ruff clean.
  [Batch-09 handoff](../experiments/zenodo_d3_factory/batch-09/README.md) ·
  [Run summary](../experiments/runs/mass_production_03/production-summary.json)

## 14 new reference+evaluator-validated tasks (6 December 2026)

Converted mass-discovery candidates into executable tasks over cached,
rights-cleared inputs (the priority-tranche remote pins mostly 404 now; each is
flagged FETCH_FAILED and the batch continued). Curator-authored, oracle-checked
recipes ran through the existing Docker reference and evaluator pipeline.

- **15 references executed, 15 REFERENCE_VALIDATED**, 14 distinct from the 29
  accepted (1 true duplicate excluded by oracle fingerprint, not by cell
  overlap). **All 14 passed Stage G** (FACTORY_DETERMINISTIC evaluator, 8/8
  controls). **All 14 blinded workspaces prepared, isolation verified**, 0 model
  calls.
- Package: `experiments/runs/mass_production_01/mass-batch/` (notebooks 4678,
  5861, 6270, 6277, 18910, 19519; describe / correlation / regression across
  microbial physiology, agricultural climate, evolutionary genomics, structural
  biology, urban mobility, pattern recognition).
- READY_FOR_SOLVER: 14. Stage H blinded Codex solving needs authorized quota;
  exact command and cumulative budget ceilings are in the run's
  [OPERATOR_COMMANDS.md](../experiments/runs/mass_production_01/OPERATOR_COMMANDS.md).
  New FINAL_ACCEPTED this session: 0 (acceptance waits on Stage H). Committed
  ledger stays at **29**. Suite 415 passed; Ruff clean.

## Mass production campaign 05 — batch-12 (reference + evaluator validated)

Production session over the campaign-05 provenance queue
(`experiments/runs/mass_production_04/rights-review-queue.json`, 33
notebook-input records across 14 repositories). Curator-authored, oracle-checked
recipes; **zero model-inference calls**.

- **Provenance review (P1):** 33 records reviewed. Authorized and used: 4 inputs
  across 3 notebooks — fingeRNAt-supplementary 5862 (Apache-2.0; author-computed
  RNA-ligand docking metrics), NTF2Analysis 19676 (MIT; author-computed design
  stability scores), carboxecoli 18913 (MIT; author LC-MS 13C fractions). Held
  pending as human-subject data: lvv-ri 23622, fooof DevelopmentalDemo 8810,
  UsageLogger 16042. Blocked as third-party reference data: novosparc 8279,
  ITO 3080, CatalogueofOpioids 17389, modulome_mtb 7137 (no verifiable license).
  Blocked as unestablishable schema/format: 18914, 18923 (xlsx), 11264, 19661,
  22624, 8893, 8325. Full reasoning and pinned-license evidence in
  [RIGHTS_DECISIONS.md](../experiments/runs/mass_production_05/RIGHTS_DECISIONS.md).
- **Production (P2–P4):** 11 recipes authored and oracle-checked; **11 references
  executed, 11 REFERENCE_VALIDATED** (2 network-disabled Docker runs each, max
  abs error ~1e-16, rejected SYNTHETIC negative control). **All 11 pass Stage G**
  (FACTORY_DETERMINISTIC evaluator, 8/8 controls,
  `experiments/runs/evaluator_stageG_batch-12`). **All 11 Stage H blinded
  workspaces prepared, isolation verified, 0 model calls.** Authoritative
  three-level dedup (`zenodo_factory_final`): 105 candidates, **102 unique**, the
  11 new tasks all unique against the accepted corpus and within the batch; 32
  distinct notebooks. Failure categories: 1 export-arity rejection (repaired to a
  single-column describe), 1 recipe-change guard (re-validated), 0 permanent.
- **Package:** `experiments/zenodo_d3_factory/batch-12`
  ([README](../experiments/zenodo_d3_factory/batch-12/README.md)). Domains:
  structural bioinformatics, de novo protein design, microbial physiology.
- **Acceptance:** New FINAL_ACCEPTED this session: **0**. Blinded Stage H solving
  was intentionally not run in the curator session; no task is accepted without
  independent solver evidence. The working-tree 91-task acceptance ledger is
  unchanged. Suite **427 passed, 59 skipped**; Ruff clean.
- **Handoff:** SwissAI mass-production operator script
  [OPERATOR_SWISSAI.sh](../experiments/runs/mass_production_05/OPERATOR_SWISSAI.sh)
  (verified model `SwissAI-Research/Qwen/Qwen3.8-27B`, ≤24 additional synthesis
  reservations, solving disabled, cumulative budget never reset; validated
  offline with no provider call). Blinded Stage H command for batch-12 in
  [OPERATOR_COMMANDS.md](../experiments/runs/mass_production_05/OPERATOR_COMMANDS.md).

## Automated mass production V2 — generalized input adapters, batch-14 (6 December 2026)

Built a reusable execution-grounded path that unblocks notebooks on **file
format**, the condition that had stalled the six named sources in campaign 05.
No existing factory component was rebuilt.

- **New capability (P2):** `scripts/zenodo_factory_adapters.py` reads
  duplicated-header CSV, headerless/whitespace tables, transposed matrices,
  numeric-indexed tables, XLSX (sheet + range), JSON/JSONL, plain-text lists and
  `allow_pickle=False` NumPy arrays into the *same canonical projected CSV* the
  independent oracle and gold program already consume. One lazy dispatch
  (`recipes.apply_projection`) routes non-CSV formats through it; the CSV path is
  byte-identical, so the oracle, reference runner, Stage G evaluator,
  deduplicator and blinded solver are reused unchanged. 18 new tests
  (`tests/test_zenodo_adapters.py`, `tests/test_zenodo_adapter_recipes.py`).
- **Empirical pilot (P13):** full offline discovery reproduced 224 notebooks →
  530 candidates. Four previously format-blocked notebooks across three new
  formats (18914 duplicated headers, 18923 XLSX, 19661 numeric-indexed, 11264
  transposed matrix) yielded **8 recipes → 8 REFERENCE_VALIDATED** (isolated
  network-off Docker, 2 runs each, independent exact-rational oracle, rejected
  SYNTHETIC negative control) **→ 8 Stage G-validated** (8 controls each) **→ 8
  unique** after three-level dedup. 0 model calls; mean reference ≈ 2.0 s/task.
  Four notebooks new to the corpus (32 → 36 distinct).
- **Rights (P9, per file):** author-generated experimental/tool output in the
  authors' own MIT repositories, matching precedent already accepted (carboxecoli
  18913, NTF2 19676). Records in
  `experiments/runs/automated_mass_production_v2/rights_v2.json`.
- **Acceptance:** New FINAL_ACCEPTED this session: **0**. The 8 tasks are
  EVALUATOR_VALIDATED, awaiting operator-gated blinded Stage H solving; no
  acceptance without independent solver evidence. The working-tree
  acceptance ledger is unchanged at **103 FINAL_ACCEPTED** across 32 notebooks
  (verified restored byte-equivalent after a dry-run regeneration). Model
  reservation ledger unchanged at 19. Suite **445 passed, 59 skipped**; Ruff
  clean; preflight OK.
- **Package:** `experiments/zenodo_d3_factory/batch-14`
  ([README](../experiments/zenodo_d3_factory/batch-14/README.md)). Operator
  scripts (offline/SwissAI/validate/solve, all with dry-run, validated against
  the real CLIs) and the full handoff in
  [the V2 run README](../experiments/runs/automated_mass_production_v2/README.md).


## Reusable automatic recipe generator (6 December 2026)

Implemented the primary missing capability: automatic scientific-task recipe
generation from notebook computations, instead of hand-authoring recipes.

- **New component:** `scripts/zenodo_factory_generator.py` converts the static
  AST `automatic_proposals` of a cached notebook plus a reviewed, checksum-pinned
  data-rights record into a complete, schema-valid factory recipe, validated by
  the factory's own guards and emitted in `recipes.json` format for the unchanged
  `process_batch` pipeline. No oracle, gold program, evaluator, deduplicator or
  solver was rebuilt. Rights are read from the reviewed ledger, never invented; a
  proposal without reviewed rights is flagged, never turned into a recipe.
- **Empirical demonstration (real data, real Docker):**
  `scripts/zenodo_generator_demo.py` generated a recipe automatically over
  genuine CC-BY-4.0 `demotu/bmc` `3dPendulum.txt` data (notebook 22662) and ran
  it through the standard isolated reference runner: **REFERENCE_VALIDATED** (two
  byte-identical runs, 5/5 oracle values matched, SYNTHETIC negative control
  rejected). Labelled `GENERATOR_DEMONSTRATION`, not FINAL_ACCEPTED; private run
  under gitignored `experiments/runs/automatic_recipe_generation/`.
- **Honest corpus finding:** across 216 acquired notebooks the conservative AST
  detector binds **0** unambiguous computations, which is why prior batches were
  hand-authored; the generator fires wherever a computation is named
  unambiguously, as the demonstration shows.
- **Validation:** `tests/test_zenodo_generator.py` (7 new). Suite **452 passed,
  59 skipped**; Ruff clean; preflight OK. Acceptance and model-reservation
  ledgers unchanged.

## Batches 07–15, rich-plan pilot and 112 accepted tasks (6 December 2026)

The full factory corpus is now aggregated into the honest acceptance ledger and
the delivery packages for batches 07–15 are included in the contribution. The
committed `reports/final-acceptance.json` is **byte-identical** to a fresh
regeneration from package evidence (`scripts/zenodo_factory_final.py`), so the
ledger is genuine and reproducible, not hand-edited.

- **Baseline (verified):** 120 candidates, 117 unique, 3 duplicates, **112
  FINAL_ACCEPTED** across 36 distinct notebooks; 120 reference-validated, 120
  factory-deterministic evaluators (only `task_zenodo_4083` additionally has an
  upstream D3-Gym model evaluator), 112 independently solved (unique), isolation
  verified for all. 5 evaluator-validated candidates are intentionally withheld
  from the accepted queue; 3 detected duplicates are excluded.
- **Permission:** of the 112 accepted, 106 `ELIGIBLE_PENDING_REVIEW` and 6
  `PENDING_INSTITUTIONAL_PERMISSION` (all model-synthesized). Across the full
  120-candidate ledger, 14 are `PENDING_INSTITUTIONAL_PERMISSION` (6 accepted,
  3 duplicates, 5 withheld). Permission counts apply to the whole ledger.
- **Rich-plan hybrid pilot (`batch-15`):** the first accepted task from the
  reviewed-program path, `task_zenodo_18913_rich_e674d77f030150d4` (notebook
  18913, flamholz/carboxecoli, MIT; article doi:10.7554/eLife.59882). A Swiss AI
  Qwen proposal was compiled into a reference program and Decimal oracle,
  independently cross-checked with pandas against the notebook equations,
  validated in Docker, evaluator-validated, and solved by a blinded Codex
  session on the first attempt with verified isolation. **Human scientific
  review was required**: one of two proposed plans was rejected, and the
  surviving plan needed a corrected recipe carrying the correct `output_schema`
  (`key: [sample_name]`, `values: [mean_f12c_cyto]`). This is a successful
  hybrid path on one real task, not a demonstration of unattended mass
  production. Evidence under the gitignored
  `experiments/runs/rich_plan_pilot_v2/` (manifest below).

## Zenodo contribution consolidation + D3-Gym handoff (6 December 2026)

Narrowly scoped consolidation for the team handoff; no architecture redesign,
no new scientific generation, no model inference.

- **Rich-plan modules:** `scripts/zenodo_rich_plans.py` marked **archived V1**
  (kept reproducible), `scripts/zenodo_rich_plans_v2.py` designated the
  **supported entry point**. V2 now emits each reviewed-program recipe with an
  `output_schema` derived from the compiled plan, so no manual schema repair is
  needed. All 197 Ruff violations across the two modules fixed (format + a B023
  loop-binding rewrite to a module-level `operator` comparator table + a scoped
  line-length exemption for the verbatim prompt/template literals). The model
  system prompt and the content-addressed synthesis cache key are byte-identical
  before and after (verified by digest).
- **Preflight + adapters** (already in the working tree): `supported_recipe`
  accepts a well-formed `reviewed_program`; `apply_projection` routes non-CSV
  inputs through the generalized adapters with a byte-identical CSV path.
- **New reusable reporting tools:** `scripts/zenodo_accepted_inventory.py`
  (→ `reports/zenodo-accepted-tasks.json` + `.tsv`),
  `scripts/zenodo_runnable_queue.py` (→ `reports/zenodo-runnable-queue.json`;
  **112/112 runnable from Git**, 106 model-inference-cleared, 6 permission-pending),
  `scripts/zenodo_evidence_manifest.py` (→ `reports/zenodo-evidence-manifest.json`;
  224 trusted receipts checksummed, 0 missing, for restricted institutional
  transfer).
- **Handoff:** `docs/ZENODO_D3GYM_HANDOFF.md` is the authoritative document for
  Simo's open-model experiments (retrieval, environment, task discovery,
  agent-visible vs trusted views, protocol, the two queues, restricted evidence
  transfer, limitations and troubleshooting). Simo's open-model patch and setup
  script live on his `feature/d3-gym-open-models` branch; this branch ships only
  `patches/d3_gym/codex_cli_workflow.patch`.
- **No-inference smoke test:** the blinded solver prepare-only path on the rich
  pilot returns `PREPARED`, `isolation_verified: true`, 0 attempts; the exported
  agent workspace holds only `task_instruction.txt` and `benchmark/datasets/`
  (no gold/oracle/reference). Tests: **462 passed, 59 skipped**; Ruff clean;
  preflight OK. Model-reservation ledger unchanged; no model inference run.

## Source-grounded extraction route (POSEIDON-inspired, 7 December 2026)

Diagnosed and fixed the measured rich-v2 production failure. The run
`experiments/runs/rich_production_20261207_050408` made 6 Swiss AI requests on
6 notebooks and produced 2 invalid plans and 0 compiled candidates. The cause
was scientific dependency coverage: the rich-plan context builder fed the model
old task-specific column projections, so the model correctly refused notebooks
needing columns those projections dropped. No existing component was rebuilt.

- **New route** (`scripts/zenodo_source_grounded.py` +
  `src/scientific_notebook_agents/source_grounded/`): resolves the full original
  dataset (every column, checksum-pinned, `projection` omitted) and ships a
  curator-reviewed, source-derived reference program extracted from the original
  notebook cells (standard-library only; the `.xlsx` is parsed with
  `zipfile`+`xml.etree`). An independent pandas/scipy oracle is cross-checked
  byte-for-byte against the reference before any task is emitted. The emitted
  `reviewed_program` recipes feed the existing factory reference, Stage G
  evaluator, dedup and blinded solver unchanged. Fully offline.
- **First real-source milestone (measured, local)** in
  `experiments/runs/source_grounded_pilot_01/` (private):
  `task_zenodo_11264_v2_source_throughput_fold` (throughput `n/R*60` → melt →
  fold-change vs the `mlst` baseline, 207 rows / **414 values**, original order
  preserved) and `task_zenodo_18923_v2_source_colony_gmean` (joint
  `(cond, short_name)` geometric mean, zero-group → 0.0 preserved, 24 groups /
  **24 values**). Both **REFERENCE_VALIDATED** by 2 byte-identical network-off
  Docker runs with the SYNTHETIC negative control rejected; both independent
  oracle cross-checks max abs error **0.0**; both **Stage G 8/8 controls**.
  Both recover the columns the rich-v2 projections dropped and are distinct from
  the prior single-metric 11264/18923 tasks by oracle fingerprint.
- **Acceptance unchanged:** FINAL_ACCEPTED stays **112**; the two new tasks are
  reference+evaluator-validated and await operator-gated Stage H blinded
  solving. `reports/final-acceptance.json` is byte-identical to a fresh
  regeneration (restored after exploratory campaign runs).
- **Controller integration:** `zenodo_autoproduction` gains a `source-grounded`
  synthesis route (offline; candidates enter the non-blocking review queue and
  are released by `--rich-reviewed-id` human sign-off). The offline launcher
  `scripts/operator/run_offline.sh` is hardened to scrub external-inference and
  Codex credentials and pin the offline route, so it cannot accidentally call an
  external model or Codex (verified: a fake key in the parent shell still yields
  `swissai_synthesis: false`).
- **HPC backends** (`scripts/hpc/`, `docs/HPC_SOURCE_GROUNDED.md`): a Jed Slurm
  extraction array (static disjoint shards, isolated manifests), a genuine Kuma
  L40S inference worker (loads an open-weight model on the GPU, not a Swiss AI
  proxy; model/provider parameterized), and a read-only central aggregator that
  never mutates acceptance. Account `cs-433`, partition `academic`, env
  `$HOME/venvs/ml26-hpc`. Validated locally: Jed worker (1- and 2-shard, both
  shards REFERENCE_VALIDATED, no id overlap), aggregator (ledger unmodified),
  Kuma dry-run (no model load), and both sbatch dry-run previews. **No remote
  job was submitted and no external model was contacted.**
- **Tests:** **509 passed, 59 skipped** (12 new: 7 source-grounded, 5 HPC);
  Ruff clean; preflight OK. Operator commands in
  [PRODUCTION_AUTOMATION.md](PRODUCTION_AUTOMATION.md) and
  [HPC_SOURCE_GROUNDED.md](HPC_SOURCE_GROUNDED.md).

## Remote diagnostic + full-release preparation (7 December 2026, Kiro)

Takeover reconciled (112 committed / **114 working-tree** FINAL_ACCEPTED, ledger
byte-identical to a fresh regeneration; 537 passed / 59 skipped locally).
Operator-authorized **read-only** SSH diagnostics to `hmidi@jed`/`hmidi@kuma`
(no remote file changed, no job submitted, no external model called).

- **Measured resource envelope.** Jed `cs-433`/`academic` QoS: 7-day wall,
  1152 CPU GrpTRES, Apptainer 1.4.0, SIF staged. Kuma `academic` QoS: 3-day
  wall, **4 L40S/user**; Qwen2.5-Coder-14B (72 GB) staged. Shared `/home` 514 T
  free; scratch cluster-specific. `squeue` empty on both. Job history matches
  the record.
- **Deployment gap found.** The remote factory state has **only the 3 pilot
  sources** staged (4256/19519/20784); the other 24 eligible notebooks are not
  yet transferred. Jed venv has numpy+pandas but **no scipy/openpyxl**.
- **Real deployable inventory = 27 eligible notebooks** (via
  `zenodo_scitas.inventory`); 105 sources pending per-input data-rights review;
  20 no-license. Empirical multiplier **3.17 tasks/notebook** (114 from 36).
- **Full release prepared locally** (`.runtime/full-release/`): `intake-02`
  candidate, **99 files / 30.44 MB / 0 missing**, deterministic scope SHA
  `f8e64f96…`. Ready to stage beside `intake-01` on authorization.
- **Feasibility:** compute is not the bottleneck; **rights-cleared source
  supply is.** 1,000 tasks needs ~200–315 productive notebooks (have 27 cleared
  + 105 pending); 10,000 exceeds the 879-record catalog and needs materially
  broader authorized acquisition. Scale command is unchanged: `run --target N`.
- **Deliverables:** [REMOTE_DIAGNOSTIC_20261207.md](REMOTE_DIAGNOSTIC_20261207.md),
  [AUTHORIZATION_REQUEST_20261207.md](AUTHORIZATION_REQUEST_20261207.md),
  [HANDOVER_20261207.md](HANDOVER_20261207.md). Acceptance unchanged at **114**;
  nothing promoted, nothing committed, no secrets printed.

## SCITAS ModelBackend integration (7 December 2026)

The Jed worker now has an opt-in route through the existing
`zenodo_factory_synthesis.ModelBackend`. It is additive to the deterministic
static/workflow compiler, preserves the existing source/data-rights inventory,
and sends only the rights-filtered notebook analysis plus approved dataset
schemas to Swiss AI. Model proposals still require the factory reference and
Stage-G evaluator (all eight controls); no worker writes to the acceptance
ledger. Model slots are reserved per source so deterministic proposals do not
silently crowd out synthesis. The existing Kuma L40S advisory remains a
separate local-model path and does not receive the Swiss AI credential.

Live Swiss AI is disabled unless an approved policy supplies the exact source
IDs and notebook hashes, separate external-inference and API-budget approval
references, and the matching source-scope digest. The bounded proposal is at
most 24 cumulative reservations, 2,048 output tokens per request, 16 KiB
serialized input context, and 120 seconds per request. The secret remains
environment-only and is passed only to the trusted Jed coordinator; Apptainer
uses `--cleanenv`. Stage H stays `QUEUE_ONLY`.

The approval proposal and secure configuration draft are in
[SWISSAI_BACKEND.md](SWISSAI_BACKEND.md). It was not activated here: no API key
was accessed, no external request was sent, and no policy approval was
invented. No new release or Slurm job was submitted. The documented
`production-auto-01` supply pass is exhausted; a new release and campaign need
their own exact source-scope and resource approvals. The later deployed
`intake-03` record and completed job IDs are in
[PRODUCTION_LAUNCH_20261207.md](PRODUCTION_LAUNCH_20261207.md); the earlier
read-only diagnostic above is historical and does not supersede that launch
record.

## SCITAS intake-04 approval preparation (7 December 2026)

The approved 72-hour envelope is now represented in the launch code: up to
8 Jed CPUs/16 GiB and one Kuma L40S, with deadline and request accounting
preserved on resume. The focused campaign/integration tests pass. No remote
release was staged and no new job was submitted.

The exact code signature, existing Jed SIF checksum, 26-source release scope,
and 22-source Swiss AI inference scope are recorded in
[SCITAS_INTAKE04_MANIFEST.json](SCITAS_INTAKE04_MANIFEST.json) and
[SCITAS_INTAKE04_SOURCE_SCOPE.json](SCITAS_INTAKE04_SOURCE_SCOPE.json). The
previous 26-source count omitted the two canonical rights receipts; with both
receipts, the inventory is 27 and the 99-file candidate package checksum-
verifies. Notebook 19676 remains quarantined from this release because its
source-specific rights receipt could not be verified for transfer. The 879
catalog records and 384 computation opportunities remain discovery-only until
individual rights are verified. Swiss AI is a 24-request initial tranche, not
a final production budget; the model's real accepted yield and provider quota
remain unverified. Stage H remains `QUEUE_ONLY`; 114 `FINAL_ACCEPTED` tasks
remain untouched.

## Scientific task factory (10 December)

A 1,064-task union was validated locally (reference re-execution and evaluator
controls). 414 tasks belong to one group-by family and 667 lack per-task
correctness evidence. D3-Gym creation and independent solving are `NOT_RUN`.
See [the task factory note](SCIENTIFIC_TASK_FACTORY.md).

## Final report and audit (16 December 2026)

- **Report:** `paper/main.pdf` (source `paper/main.tex`). Every number measured
  in this run is a macro generated from `paper/data/` by
  `scripts/paper_figures.py`.
- **Corpus audit (measured):** 1,064 distinct instructions, 425 reference
  programs and 89 program skeletons. At a 400-task budget, template group-by
  tasks give 5.0 distinct skeletons and named-method tasks 74.5 (Hurlbert
  expectation 74.6). On the 40 source notebooks both routes share, the ratio is
  29.9 to 5.0 at a 190-task budget (12.7 for the full pools at that budget),
  with 18 versus 85 datasets. Skeletons merge different methods
  (one dispatcher skeleton serves 24) and split related ones (15 of 19 flagged
  overlaps).
- **Same-pool filters (measured):** on the 426 pack candidates of the 18
  contributing packs, exact deduplication flags 1 of the 29 duplicates found by
  model reviewers (20 explicit labels, 9 free-text reasons mapped in
  `paper/config/free_text_reasons.json`); duplicates are lexically less similar
  to other candidates than accepted ones (AUC 0.33). All 20 packs: 1 of 32. Relationship classes are provisional (`docs/AUTHOR_REVIEW_SHEET.md`).
- **Sandbox audit (measured):** 60 tasks (20 per family, seed 20261216) ran
  twice in a network-less, read-only, unprivileged Docker sandbox. All 60
  reproduced the stored reference output, and all 11 derived control types
  gave the expected verdict. The group-by sample covers 3 programs and all tasks share
  one evaluator, so this is not 60 independent checks.
- **Terminology fix:** the historical "archived output" matches (388) compare
  with outputs previously stored by the pipeline (371 pack validation
  references, 17 earlier oracle or evaluation files), never with outputs of
  the original notebooks.
- **Engineering:** the `batch-sourcepilot01` `KeyError` is fixed (accepted tasks
  whose package is not in Git are reported as unavailable). CI installs the
  `science` extra. `ruff check` and `ruff format --check` are clean; the eleven
  SCITAS campaign modules hashed into the campaign code signature keep their
  exact bytes on `main` (excluded from formatting with a documented reason), so
  `zenodo_scitas.code_signature()` is unchanged.
- **Still `NOT_RUN`:** an independent solver on the union, the upstream D3-Gym
  workflow on the union, and any fine-tuning or downstream evaluation. The
  supervisor's reported collection of about 12,000 tasks was not available for
  audit.

## Final submission (16 December 2026, evening)

- **Report rewritten as the project story:** `paper/main.pdf`, *Scientific
  Notebook Agents: Building Verifiable Tasks from Research Notebooks* (Track A
  and B, D3-Gym creation, diversification, scale-up with the supervisor). The
  earlier audit-centred report remains in Git history.
- **Supervisor-reported (16 December):** the scale-up of the team's pipelines on
  lab infrastructure reached about 14,000 tasks (this corrects the earlier
  "about 12,000"), and fine-tuning a model on it gave a small improvement. No
  model, training size or score was shared; values live in
  `paper/supervisor.tex`.
- **Measured (creation export, `paper/data/creation_audit.json`):** the 1,958
  D3-Gym creations contain 111 reference programs and 30 skeletons (the 1,481
  NOAA tasks use 3 programs with 11 analysis labels). 528 generated evaluator
  files (27.0%) are model prose or tool-call text, not code. Expected distinct
  skeletons in 1,000 random tasks: 20.0 (export) versus 87.6 (union).
- **Measured (`paper/data/creation_evaluators.json`):** 100 sampled generated
  evaluators (20 per source, seed 20261216) ran in the Docker sandbox on four
  controls; 66 behaved as expected, the 33 non-code files crashed, and one
  executable evaluator rejected the correct output.
- **Real example:** `bash examples/real_task.sh` runs notebook 4083 end to end;
  the reference rounds to the notebook's printed `PRC = 0.47 +/- 0.01`,
  `ROC = 0.79 +/- 0.00`.
- **Correction:** the energy-distance duplicate is "related, distinct" (MMD with
  a distance-induced kernel, not the Gaussian kernel of the earlier task);
  provisional classes are now A 11, B 9, C 7, D 2.
- **Still `NOT_RUN`:** an open-weight solver evaluation (project rule: these
  sessions have seen references and may not launch a blinded solver).
- **Submission readiness (later the same evening):** solver results recomputed
  from the curator's Stage H run records by `scripts/paper_solver_summary.py`
  (`paper/data/solver_summary.json`): 117 tasks attempted from 36 notebooks,
  116 solved at the first attempt, one wrong twice and invalidated, 5 validated
  ledger tasks never attempted (the report's earlier "6 not run" counted one
  ledger ID twice). The evaluator sample now also reports a source-weighted
  estimate (69.4%, 95% CI 59.9-78.9%). Seeded random union samples are
  documented (`paper_sandbox_audit.py --seed S --output`); the sandbox image
  recipe is `docker/sna-sci.Dockerfile` (rebuild `NOT_RUN`).
- **Final quality review (16 December, night):** `examples/check_random_tasks.sh`
  verifies the handoff archive (outer hash, 46 `SHA256SUMS` entries, inner task
  archive hash), extracts it safely and re-checks any seeded sample through
  `run_audit` in `scripts/paper_sandbox_audit.py` (seed 42 and seed 2026 passed
  6/6 and 15/15; seed 1, 3/3, in an independent reviewer's fresh copy). The
  README now opens with three grader demonstrations. Report corrections after
  separate reviews: the creation export's redundancy is attributed to our
  generators' input archive, the degenerate notebook bootstrap was dropped from
  the text, the solver model is marked as not stored in the run records, and the
  supervisor's training result is "unverified" rather than "encouraging".
