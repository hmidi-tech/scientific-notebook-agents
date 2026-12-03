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
