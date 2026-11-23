# Project status — 23 November 2026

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
| Codex creation transport | STATIC_SOURCE_INSPECTION / TESTED_SYNTHETIC | The patched checkout was at the pinned D3-Gym SHA. Python resolved the regular CLI (0.171.0); the separate 0.93.0 installation lacked `--ephemeral`. The versioned patch has explicit CLI selection and a tested final-message transport. Authenticated experiments are `NOT_RUN` in this audit. [Workflow audit](D3_WORKFLOW_AUDIT.md) |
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
launcher with a descendant. Authenticated and scientific runs remain
`NOT_RUN`.
