# Project status — 3 December 2026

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
