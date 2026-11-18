# Verified project status — 18 November 2026 (Europe/Zurich)

**Task 95 now has real input verification, an independent trusted reference,
21 native evaluator controls, and a matching native run_and_eval comparison.**
Three contract-violating outputs were accepted by the native evaluator. This is
an evaluator-reliability finding; real agents/models and notebook recovery remain
NOT_RUN. Independent scientific review and input redistribution rights are unresolved.

| Workstream | State | Evidence / next action |
|---|---|---|
| Task 95 image and inputs | DONE / STATIC_SOURCE_INSPECTION | Exact pinned image, two source/image hash matches, instruction/evaluator byte and AST identity |
| Task 95 trusted reference | DONE / TESTED_REAL | 60 atoms; Decimal reference checked against float oracle; RMSD 0.00051026 Angstrom |
| Task 95 native controls | DONE / TESTED_REAL | 21 controls: 2 positives accepted, 14 negatives rejected, 3 contract negatives accepted, 2 review-required acceptances |
| Native/separated compatibility | DONE / TESTED_REAL | Trusted run_and_eval produced identical output hash and positive verdict; initial Python 3.9 incompatibility retained |
| Scientific benchmark acceptance | BLOCKED | Review identity/connectivity/format defects, experimental tolerances, rights and public-package adaptation |
| Tasks 88 and 290 | PARTIAL / STATIC_SOURCE_INSPECTION | Approved pulls completed; stopped inspections and real inputs hashed. Native controls NOT_RUN; runtime/science review pending |
| Gold-free public bundle / agent transport | BLOCKED | Existing export/freeze guards tested; real rights-approved bundle and independent solver boundary absent |
| Real agent/model experiments | NOT_RUN | No approved model, transport, budgets or blinded solver environment; success rate null |
| Real Zenodo metadata | DONE / REAL_METADATA_ANALYSIS | Rechecked database hash/integrity; 27,271 → 1,203 → 879; exploratory 1,287/947 includes 84/68 timeout records |
| Notebook source audit | DONE / STATIC_SOURCE_INSPECTION | IDs 18/1727/242 retrieved at archived commits; all three raw files match Git blobs; syntax/data/state/dependency problems documented |
| Notebook baseline/recovery | BLOCKED / NOT_RUN | No reconstructed/reviewed historical environments or complete rights-cleared scientific inputs |
| Engineering validation | TESTED | Final offline suite: 206 passed / 2 opt-in skips; Docker+DB: 208 passed. Ruff lint/format PASS; reproducer PASS |
| Report and supervisor update | DRAFT / NOT_SENT | Measured figures, report draft, LaTeX source and four slides; compiler/page validation NOT_RUN |
| Engineering modularization | READY_FOR_TEAM_REVIEW / TESTED | Package/CLI, receipt validation, rights-aware notebook ranking, spatial hardening, CI and team/methodology guides are implemented |

Evidence: [real task results](TASK95_REAL_RESULTS.md),
[native controls](../reports/task95-20261118/native-controls-v3.json),
[native comparison](../reports/task95-20261118/native-compatibility-v2.json),
[other task inputs](../reports/task95-20261118/additional-tasks-v1.json),
[notebook source audit](../reports/zenodo-20261118/notebook-source-audit-v2.json),
[funnel definitions](FUNNEL_ANALYSIS.md), and [reproducer/handoff](SESSION_HANDOFF_20261118.md),
[final validation](../reports/task95-20261118/final-validation-v1.json), and
[artifact audit](../reports/task95-20261118/final-artifact-audit-v2.json).

Acceptance gates: task_95 G0/G2 PASS; G1/G3/G4 BLOCKED; G5/G6 NOT_RUN.
G3 is blocked by its public-bundle prerequisite and human review despite successful
trusted-reference measurements. G4 is not a claim that native controls were never
run: scientific acceptance is blocked by measured defects. Tasks 88/290 retain
G0 PASS only. Registry schema checks do not authorize solving or data release.

Observed host: Docker Desktop 4.99.0 / Engine 29.9.3, linux/amd64, 24 CPUs,
16,467,849,216 bytes daemon RAM. The initial shell selected base/Python 3.14.9;
all project tests used unchanged ml26/Python 3.12.14, Conda 26.9.4. Docker access
required the existing docker group. The task_95 image runs Python 3.9.25/NumPy 2.0.2.
No installation, sudo, system change or model call occurred.

Git: feature/scientific-task-benchmark-pilot at
97ec586bae7a65e07296746f0f9856dc802eee9f. Substantial existing and new work remains
uncommitted; nothing staged, committed, pushed, sent or published. Earlier evidence
receipts are preserved. Pre-update document snapshots remain privately under
.local/task95-session/document-snapshots/; historical observations are in the
[experiment log](EXPERIMENT_LOG.md).

Friday milestone: 20 November (project-recorded). Official course deadline verified:
17 December 2026 at 16:00. See the [verified requirements](SESSION_HANDOFF_20261118.md).
