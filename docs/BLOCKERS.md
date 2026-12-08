# Remaining research blockers — 23 November 2026

| Blocker | Evidence | Next action |
|---|---|---|
| Task 95 evaluator reliability | Native evaluator accepted changed atom identity, invalid connectivity and malformed fixed columns. Two further acceptances require scientific review. | Review PDB identity, connectivity, formatting and tolerances. Decide whether to exclude the task or version a stricter evaluator. |
| Task 88 scientific contract | The identified FASTA has 204 unique headers and lacks explicit isoform and Ensembl gene labels. | Review grouping semantics and input completeness before native controls. |
| Task 290 scientific contract | Independent geographic cross-validation is available. Native scoring, plot semantics and the source units, date and datum remain unresolved. | Verify the reference, axes and plot meaning. Then review the task-specific native controls and isolation. |
| Dataset rights | Source-code notices for SENSAAS and GSTools do not establish rights for the molecular, meteorological and border data. Task 389's transformed Iris data has incomplete provenance. | Confirm rights per input and derived artifact before redistribution or release of a solver bundle. |
| Blinded benchmark execution | The original task images contain private material. The separate solver launcher and model transport are incomplete. | Verify an OS read boundary, choose a gold-free input package and agree on the task, model, call, time, spending and egress limits for a fresh session. |
| Additional D3 task creation | Task 389's four stages are contributor-reported. Tasks 207 and 525 are `NOT_RUN`. Task 525 requires image-capable judging and a data-rights review. | Select two text-output candidates, pin an open-weight release and approve provider access, input egress and call/time/spending limits. [Preparation](TRACK_A2_REAL_TASK_PLAN.md) |
| Zenodo definitions | The archived counts are measured. The 1,287/947 selection includes timeout flags, and the 426 license cohort is exploratory. | Confirm Antonio's SQL, timeout policy and license scope. |
| Notebook execution and recovery | 22652 has an archived ARM64 recovery pilot. The current daemon reports x86_64; ARM64 execution was not verified. The other three pinned notebooks have static inspection only. | Establish an isolated replay environment, freeze a scientific output contract and verify code/data rights. Prespecify a separate sample for the recovery estimate. [Notebook protocol](NOTEBOOK_PROTOCOL.md) |
| Zenodo 22652 Stages 3–4 and evaluator validation | Stage 1 (`107e5052...`) and Stage 2 (`d025f0f9...`) are verified. Docker Desktop (`29.9.3`), `/usr/bin/docker`, `seccomp`, and the pinned Python image are verified. `creation_01` failed Stage 3 host init (0 tokens); authorized `creation_02` (`f67b4404...`) launched 1 real `codex exec` Stage 3 call (`3.07` s) and failed (`rc=1`, `usage=null`) due to ChatGPT Codex usage limit (`try again at 8:37 AM`). Stage 4 and 12 Docker controls remain `NOT_RUN`. | Wait for ChatGPT Codex quota reset (after 8:37 AM) or authorize an alternative route, then prepare and authorize a fresh `creation_03` run directory. |
| Scientific delivery | Draft report and slides are available. | Review scientific claims, apply the current course template and check the main-page count with the team. |

Historical environment failures and their resolutions are in the
[experiment log](EXPERIMENT_LOG.md), [Task 95 execution review](TASK95_EXECUTION_REVIEW.md)
and [Task 389 workflow](TRACK_A2_REAL_TASK_PLAN.md).
