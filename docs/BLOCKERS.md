# Concrete blockers and minimum next actions

| Blocker | Evidence | Minimum action / required approval |
|---|---|---|
| Solver Docker integration on WSL unverified | Docker was absent in the earlier WSL session; local macOS Docker ran Task 389's reference and evaluator | Verify the WSL runtime separately before WSL solver experiments |
| D3 benchmark image provenance for solver work unverified | Some task images are cached locally, but no isolated solver experiment has run | Verify the selected image digest, rights and gold-free solver boundary before use |
| Real solver experiment not authorized | Task-creation Codex calls were authorized for Task 389; no benchmark-solving agent was launched | Agree solver task, model, runtime, calls and spending before a separate fresh session |
| Isolated solver launcher incomplete | Public-input OCI plan tested; no agent/model session launched | Supply an audited gold-free image and model transport outside the tool sandbox; validate the OS read boundary |
| Private D3 evaluator compatibility untested | Task 389's generated evaluator ran in Docker; the benchmark `run_and_eval` contract remains untested | Verify Docker image digest, nonroot permissions and benchmark verdict contract; separate eval differs from run_and_eval |
| Claude absent / substitution unresolved | `command -v claude` returned nothing | Ask Antonio about lab access or explicit Codex substitution; no subscription purchase |
| Additional real task creation pending | Task 389 completed Stages 1–4; task_207 and task_525 remain NOT_RUN | Review Task 389's evidence and source/data rights, then approve bounded attempts on further candidates if appropriate; see TRACK_A2_REAL_TASK_PLAN.md |
| Full ZIP and database not retrieved | Metadata: 415,649,384 bytes; extracted db.sqlite: 1,492,819,968 bytes | Approve the >200 MB download and review rights; see DATA_ACCESS |
| Real schema and SQL unavailable | BLOCKED/MISSING_DATABASE receipt; REAL engine requires database/schema/version binding | Supply the approved database, inspect it, then write SQL; ask Antonio for definitions without fitting target counts |
| New changes not yet reviewed or committed | Parent repository has commit `97ec586` and an `origin` remote; the D3-Gym patch and Task 389 runner remain untracked | Review the explicit file list, tests, licenses and staged diff on a feature branch before committing or pushing |
| Official template needs confirmation | EPFL-linked Project 2 PDF returned 404 | Obtain the current template and verify page/reference limits |

Resolved engineering incidents: protected `.git` initialized through an authorized
execution; missing pytest temporary-directory parent fixed; Ruff formatting fixed.
The sandbox shell initially failed DNS resolution (`BLOCKED_NETWORK_SANDBOX`);
small authorized Zenodo API/Range requests subsequently succeeded. This does not
establish a general network outage. PMC presented a browser challenge, so the
article was read on the publisher's site.

Independent work continued. Task 389's Docker image installed pinned packages
inside the image; no host Conda environment was modified. Publishing is a separate
manual procedure in `PUBLISHING_CHECKLIST.md`; account/permission requirements
must be confirmed before claiming that server-side branch protection is active.
