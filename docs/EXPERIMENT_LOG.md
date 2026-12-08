# Execution log — November 2026

## LOCAL-001 — observed host diagnostics (16 November)

Commands actually executed: pwd, pwd -P, ls -la, git status --short --branch,
git rev-parse --show-toplevel, python --version, which python, conda info --envs,
uname -a, df -h ., command -v python python3 conda mamba uv pytest git gh docker,
command -v codex claude ruff make, timeout 5 docker --version,
timeout 5 docker info, timeout 10 codex --version, timeout 10 codex exec --help.

Observed: ml26/Python 3.12.14; Conda 26.9.4 in preflight; WSL2; Docker and Claude
absent; Codex 0.167.0-alpha.4.1. Docker commands returned exit 127, not a working
daemon diagnostic. No model request. Package versions are in ENVIRONMENT.md.

Git was initially invalid. git init -b main failed in the read-only sandbox, then
succeeded through authorized execution. git config --get user.name and
user.email each returned exit 1. No commit, staging, remote or global Git change.

## LOCAL-002 — initial SYNTHETIC validation (16 November)

| Actual command/check | Observed result |
|---|---|
| Initial python -m pytest -q | 69 passed, 11 setup errors because .local/ was absent |
| Initial ruff check src tests scripts | 17 diagnostics, subsequently fixed locally |
| ruff check --fix and ruff format src tests scripts | Imports/format corrected; upstream excluded |
| python -m pytest -q after fixes/extensions | 105 passed, 2 skipped |
| ruff check src tests scripts experiments/synthetic_solution | All checks passed |
| python scripts/offline_demo.py --output reports/synthetic_demo.json | exit 0; SYNTHETIC smoke PASS |
| bash scripts/reproduce_local.sh | PASS: tests, Ruff, demo and hash receipt |
| PYTHONPATH=src python -m scientific_notebook_agents --help | exit 0; subcommands displayed |
| python scripts/d3_smoke.py --dry-run --image hananemoussa/d3-gym:task_1 --solution experiments/synthetic_solution/solution.py | exit 0; plan only, Docker MISSING |
| python scripts/workflow_plan.py --matched-tasks tests/fixtures/d3 | exit 0; one SYNTHETIC task, stages NOT_RUN |

Authored input [2,4,6,8], handwritten mean backend: 5.0 with 4 observations,
evaluated after response production. No LLM or real notebook execution.
Miniature SQLite funnel 6/5/4/3/2; raw counts expose a duplicated attempt.
Four constructed verifier cases (good/near-good/wrong/missing) match their authored
expectations. No human annotation of real science or generalizable error rate.
Optional integrations skipped: Docker readiness and real database introspection,
enabled only through SNA_CHECK_DOCKER=1 and SNA_CHECK_REAL_DB=1 respectively.

## SOURCE-001 — public-source inspection (16 November)

GitHub connector: twelve D3 files at the pinned commit, blob hashes checked
locally, never executed. workflow/utils.py returned 404; the utils/ package was
located and inspected. Primary pages/access failures are in LITERATURE_NOTES.md.

python scripts/zenodo.py metadata --output data/raw/zenodo-8226725.metadata.json
first returned exit 2 due to sandbox DNS. The same authorized command succeeded
outside that restriction and retrieved public JSON only. Then:

```bash
python scripts/zenodo.py remote-manifest --metadata data/raw/zenodo-8226725.metadata.json --output data/raw/zenodo-8226725.zip-manifest.json
python scripts/zenodo.py remote-manifest --metadata data/raw/zenodo-8226725.metadata.json --output data/raw/zenodo-8226725.zip-manifest-docs.json --include-docs
```

PASS: 121,428 and 136,186 bytes transferred respectively; no SQLite content.
The two small documents were README/LICENSE; receipts record SHA-256 values.
The full-archive checksum remains unverified because the archive was not retrieved.

## SCIENCE-001 — real experiments

Real D3 solving/execution/score: NOT_RUN. Real creation workflow: NOT_RUN.
Real corpus funnel: NOT_RUN. Notebook baseline/recovery: NOT_RUN.
Real model/cost/runtime values: UNKNOWN. Missing measurements are not replaced
with zeros.

## LOCAL-003 — integration-boundary follow-up (16 November)

Existing baseline rechecked: python -m pytest -q → 105 passed, 2 skipped;
ruff check src tests scripts experiments/synthetic_solution → PASS.
git status --short --branch: main, no commits, untracked files; git remote empty.
git check-ignore --no-index -v --stdin verified exclusions, subsequently extended
for Conda/mamba environments, local secrets and SQLite WAL/journal/partial files.
No staging, commit or push.

Portability fix: NONZERO_EXIT/BAD_UTF8/OUTPUT_LIMIT cases allow 10 seconds;
TIMEOUT uses a separate sleeping process. A delayed-start regression retains
NONZERO_EXIT/rc=7 assertions. Targeted backend suite: 20 passed.

Private lifecycle: copy/hash artifacts before evaluation, read-only predictions,
digest/tag checks, logs, bounded waits, ownership-labelled removal and no verdict
inferred from exit 0. Streamed capture limits output while reading and cleans
process groups, including descendants of exited parents. Tests cover leakage
into public inputs, mutation, links, timeout, OOM/nonzero exit, malformed responses,
unowned containers and rejection of simulated transports labelled REAL.

python scripts/d3_lifecycle_demo.py → exit 0, TESTED_SYNTHETIC: separate processes,
trusted authored solution without a model, frozen predictions, private evaluator
and simulated removal. Receipt: reports/d3_lifecycle.synthetic.json; private
traces under its recorded .local/d3-lifecycle/ directory. No real Docker boundary,
D3 image or agent-generated solution was tested.

REAL corpus definitions now require ID/version, database/schema hashes and
provenance. Reject mutation/active WAL; retain duplicates and denominators.
Tests use miniature SQLite only. python scripts/corpus_readiness.py → expected
exit 2, BLOCKED/MISSING_DATABASE; JSON written, no database created/downloaded.
No real table names or SQL invented.

Validation: python -m pytest -q → **143 passed, 2 skipped**; Ruff PASS;
ruff format --check src tests scripts experiments/synthetic_solution →
50 files already formatted. bash scripts/reproduce_local.sh now includes the
complete simulation. The two optional integrations still require Docker/real data.

Contract sources: Docker create/start/wait/rm/cp docs and GitHub search for
run_and_eval, which found the README. See INTEGRATION_AUDIT.md. No model call,
installation, dataset retrieval or upstream snapshot modification during this
follow-up. Scientific experiments remain NOT_RUN.

## LOCAL-004 — English collaboration and first-commit preparation (17 November)

Read the existing instructions, status, audits, protocols, log and slides before
editing. Baseline revalidation: python -m pytest -q → 143 passed, 2 skipped.
Git remains an unborn main branch with untracked files and no remote/index changes.

Translated owned research documentation, slides and onboarding; retained evidence
categories, original scientific counts, citations and Python interfaces. Added
concise permanent English conventions, neutral University of Basel affiliation,
peer-review standards, an explicit commit list and manual publishing commands.
Local IDE files, host diagnostics, checkpoints and Zone.Identifier metadata are
excluded. Original third-party content remains untouched and ignored.

Read-only gh checks: gh --version → 2.45.0; gh repo create --help,
gh api --help and gh repo view --help inspected. git add -h confirmed support for
--pathspec-from-file (help exits 129). No gh authentication/account mutation,
repository creation, invitation, identity configuration, staging or publication
was executed. Official GitHub documentation informed the checklist; private
branch-protection support and collaborator roles must be verified for the chosen
account. Final language, safety and validation evidence is recorded after checks
below; no new scientific experiment is claimed.

Final collaboration-preparation checks: python -m pytest -q → **145 passed,
2 skipped** (the two added tests cover the read-only commit-review boundary).
ruff check src tests scripts experiments/synthetic_solution → PASS.
ruff format --check src tests scripts experiments/synthetic_solution →
52 files already formatted. The full offline reproducer is rerun after the edits.
The recommended initial list contains 102 explicit paths. The common-pattern
credential/size/path scan reports PASS with no findings; this is not proof that
all possible secrets are absent. Manual staged-diff review is still required.
One initial new audit test exposed Git rejecting an outside-root path before
structured reporting; path validation was moved before the ignore query and the
regression passes. Ruff line-length diagnostics in the new script were corrected.
The original source receipt showed only the intentionally updated operator brief
changed among existing hashed files: existing runtime modules, tests and numeric
configuration were unchanged by translation. Two audit files were added.

Final offline reproducer: PASS, including 145 passed / 2 skipped, Ruff, both
SYNTHETIC demonstrations and a 63-file source hash receipt. Formatting: 52 files
already formatted. The twelve upstream blob hashes remain unchanged. Local
Markdown links and the branch-protection JSON were checked; the policy is valid
but NOT_APPLIED. The explicit list matches all 102 current nonignored candidates;
no file exceeds the 1 MB review threshold and the heuristic scan found no matches.
All three existing Zone.Identifier sidecars are ignored and preserved locally.
Current preflight detects an author identity (values not printed); the agent did
not configure it. The index remains empty, main has no commits and git remote is
empty. No real D3/model/corpus experiment, publication or collaborator invitation.

## PILOT-001 — source curation and offline implementation (17–18 November 2026)

Dates below use Europe/Zurich for the session day; receipts retain UTC timestamps.
Read current instructions, master prompt, status, protocols, modules and test
coverage before extending the existing package. Entry Git state was clean main
tracking origin/main at 97ec586; earlier current-state documents were stale.
`git switch -c feature/scientific-task-benchmark-pilot` first failed on protected
.git, then succeeded through authorized execution. No staging/commit/remote change.

Initial checks: python scripts/preflight.py; python -m pytest -q → 145 passed,
2 skipped in 3.59 s; Ruff check PASS; format --check → 52 files formatted.
Docker: command -v docker exit 1; docker version and docker info exit 127.
Preflight calls codex --version only; no new codex exec session or inference ran.
No Docker pull/run or untrusted notebook/evaluator execution occurred.

Public-source inspection: GitHub read-only connector fetched pinned upstream tree,
source repository metadata, licenses and selected public input text. HF API
returned revision 8499689ac98882a7cac9b5ef9e93365cc37df57e; rows requests checked
X-Revision and stored raw response hashes. Sandbox DNS failed initially; approved
bounded HTTPS reads succeeded. Filter IN returned 422; equality filter returned
500 upstream authentication-check errors; rows endpoint succeeded without account
credentials. Raw pages/evaluator fields remain ignored, never solver material.
Image tag API calls retrieved only metadata for 95/96/291 and replacements 88/290.

Selected task_95/88/290 after static evaluator/source review; excluded 96/291 and
screened 212 with reasons preserved in PILOT_EVALUATOR_AUDIT. Metadata inspection
is REAL_METADATA, not a real execution or measured evaluator error rate. D3
packaged source commits, data rights, exact input hashes and image contracts remain
unknown. Source/current-revision comparisons are not substituted for image bytes.

Zenodo commands actually executed (no full archive transfer):

```bash
python scripts/zenodo.py metadata --output data/raw/pilot-20261117/zenodo-metadata.json
python scripts/zenodo.py remote-manifest --metadata data/raw/pilot-20261117/zenodo-metadata.json --output data/raw/pilot-20261117/zenodo-manifest.json --include-docs
python scripts/corpus_readiness.py --output reports/corpus_readiness.local.json
```

Metadata/remote-manifest exit 0: 136,186 bytes, nine requests, 634 members;
archive 415,649,384 bytes, DB member 1,492,819,968 bytes. Readiness exit 2,
BLOCKED/MISSING_DATABASE. Full checksum, schema, funnel and recovery NOT_RUN.
Historical Zenodo receipt retained; refresh stored separately.

Implementation: registry v1, unchanged public instructions, task cards, guarded
adapter to the existing TaskManifest/exporter, static audit and image checklist,
local preregistration proposal, model/harness separation and Friday update/slides.
Added 20 tests covering metadata boundaries/provenance, stage prerequisites,
missing/tampered/linked artifacts, three SYNTHETIC modalities, private-payload
rejection and immutable source receipts. Initial Ruff line-length/unused-import
findings were corrected. Existing D3 runtime/evaluator semantics were preserved.

Continuation on 18 November initially selected base Python, which lacked pytest
(exit 1). The local validation collector also encountered an empty-stdout summary
error; its helper was corrected and the original logs retained. Explicit
`source /home/amine/miniforge3/etc/profile.d/conda.sh` and `conda activate ml26`
restored the existing environment; no install or environment modification.
The earlier in-flight process handle was unavailable after continuation; no result
was inferred from it, and the full gates were rerun with saved output.

Final recorded commands/results are in reports/pilot_validation_20261118.json:

| Command | Observed outcome |
|---|---|
| python scripts/preflight.py | exit 0, Python 3.12.14 / ml26, Conda 26.9.4 |
| python -m pytest -q | 165 passed, 2 skipped in 3.66 s |
| ruff check src tests scripts experiments/synthetic_solution | PASS |
| ruff format --check src tests scripts experiments/synthetic_solution | PASS; 56 files already formatted |
| python scripts/pilot_registry.py | PASS for metadata, 3 metadata stages PASS, execution disabled, model rate null |
| python scripts/corpus_readiness.py --output reports/corpus_readiness.local.json | exit 2, BLOCKED/MISSING_DATABASE |
| bash scripts/reproduce_local.sh | PASS, 4.138 s; two SYNTHETIC demonstrations and fresh source receipt |
| python scripts/review_initial_commit.py | PASS for historical 102-file list |
| python scripts/review_initial_commit.py --manifest .local/pilot-review-files.txt | PASS for 126 current nonignored files at this check, no heuristic findings |
| git diff --check | PASS |

Local Markdown references resolved at review. Historical three reports are
unchanged in git diff. No staged diff exists. Source snapshots now record UTC,
base commit and uncommitted state, and refuse overwrite. Model/real evaluator/
notebook experiments remain NOT_RUN. Approval for the guarded large Zenodo
transfer was requested after preparing the exact metadata/procedure; no transfer
occurs without an explicit response.

## CORPUS-001 — approved acquisition and real read-only analysis (18 November 2026)

The user explicitly approved the 415,649,384-byte official archive download,
checksum verification, selected `db.sqlite` extraction and read-only inspection.
The automatic network approval review allowed the scoped transfer. No new
credentials, package installation, image pull, notebook execution or model call.
Free disk space before download was approximately 774 GiB.

Actual download used `scripts/zenodo.py download` with the refreshed metadata,
`--license-reviewed --approve-large-download`: exit 0 in 11.795 s, publisher MD5
verified and SHA-256 recorded. `scripts/zenodo.py extract` used the documented
member and `--max-bytes 1600000000`: exit 0 in 3.612 s; only the 1,492,819,968-byte
SQLite member was extracted. Exact argument arrays and UTC timestamps are in
`reports/zenodo-20261118/{download-attempt-01,extraction}.json`. The local calendar
date is 18 November; UTC receipts begin on 17 November.

Initial `corpus_readiness.py --database data/raw/db.sqlite` inspected the real
schema. Its new `--profile` mode reused the existing read-only connection to hash,
check integrity and count observed tables within a 60-second SQL budget. The real
profile completed in 1.723 s, integrity `ok`, 24 tables measured, file unchanged.
The extracted and independently computed database SHA-256 values agree.
Four new SYNTHETIC tests cover unchanged bytes, unusual identifiers/real empty
tables, live-file/symlink rejection and failure leaving counts NOT_RUN/null.

Five selected archived source files were read as text/JSON only; archived imports,
notebook cells and outputs were not executed. Constants and helper methods justify
three versioned SQL definitions. Their SQL is tested against authored synthetic
counterexamples where timeout/exception records have zero differences or a same-
result flag. Three new tests prove these are excluded from clean success.

`scripts/zenodo_audit.py` ran against the pinned real database. Progressive receipts
`cohort-audit.json`, `cohort-audit-v2.json`, `cohort-audit-v3.json` and final
`cohort-audit-v4.json` preserve the exploratory sequence rather than overwriting it.
The final receipt has 14 aggregate queries, three funnels and three deterministic
metadata candidates. No query was tuned to reproduce a target count.

Measured: 27,271 notebook records, 17,965 one-per-notebook execution records;
clean-finish/identity flags select 1,203/879. Observing 1,287 NULL reasons motivated
an explicitly exploratory diagnostic: 1,287/947 includes 84/68 TIMEOUT records.
Skip and duplicate-attempt explanations do not apply to this export. The source
helper's dependency routes produce 1,940 + 8,449 records; one is a read error.
Their sum minus that record is 10,388; this does not imply 10,388 actual installs.
License distributions are measured; the proposed 426 stage is not established.

Metadata candidates: notebook 18 (installation), 1727 (missing data), 242
(timeout). Recorded source SHA-1 is not an original notebook SHA-256. Original
notebook/data rights and environment reconstruction remain unverified; executions
and recovery are NOT_RUN. Details and denominators are in FUNNEL_ANALYSIS.md and
NOTEBOOK_PROTOCOL.md. Slides and the supervisor update reflect these distinctions.

First complete post-implementation check: `SNA_CHECK_REAL_DB=1 python -m pytest -q`
→ 173 passed, 1 skipped in 4.06 s; Ruff PASS, 58 files formatted. The skipped check
is Docker. Final command logs, source hashes and default-reproducer validation are
recorded separately in `reports/zenodo-20261118/validation.json` and
`reports/zenodo-20261118/sources.json`. Historical receipts are preserved.
No staging, commit, remote mutation, push, publication or message to Antonio.

Final validation: preflight exit 0; opted-in suite 173 passed / 1 skipped in
4.13 s; Ruff/format PASS (58 files); default offline reproducer PASS in 4.804 s
with 172 passed / 2 skipped in 4.12 s. git diff --check PASS; raw ZIP/DB ignored;
staged diff empty. The default skips are intentional opt-in gates, not claims
that the now-available database is missing.

## PILOT-002 — independent synthetic PDB transform oracle (18 November 2026)

Implemented a standard-library fixed-column PDB parser and independent
transformation verifier in `src/scientific_notebook_agents/evaluation/pdb_rigid.py`.
The verifier reports per-atom vector RMSD, maximum per-atom error, pairwise
distance change, proper-rotation status, atom identity and record preservation.
Three experimental policies keep coordinate-only, geometry-aware and
record-preserving acceptance separate. None is an approved task tolerance.

The deterministic, entirely SYNTHETIC control matrix contains 16 controls and
48 policy/control outcomes. It includes exact and rounded positive transforms,
an identity edge case, wrong rotation and translation, reflection, scale and
singular transforms, one displaced atom, changed atom serial and remark, missing
and extra atoms, malformed and non-finite coordinates, and a missing required
output. All 48 outcomes matched their predeclared synthetic labels. The
coordinate-only policy accepted the single-atom perturbation (RMSD
0.05983223 Angstrom, maximum per-atom error 0.11966193 Angstrom), while both
stricter policies rejected it. Wrong rotation/translation preserved pairwise
distances to within the 0.002-Angstrom experimental invariant tolerance while
failing the prescribed-coordinate comparison.

For three-decimal coordinate serialization, measured RMSD was
0.0004337617 Angstrom and maximum per-atom error was 0.0005328145 Angstrom.
Both are below the worst-case `sqrt(3) * 0.0005 = 0.0008660254 Angstrom`
coordinate-quantization bound for this fixture. RMSD sensitivity measurements
rejected the same rounded output at 0.0001 Angstrom and accepted it at 0.001,
0.01 and 0.1 Angstrom.

Actual commands and outcomes:

| Command | Outcome |
|---|---|
| `conda run -n ml26 python -m pytest -q tests/test_pdb_rigid.py` | 21 passed |
| `conda run -n ml26 python scripts/pdb_rigid_experiment.py` | exit 0; 48/48 SYNTHETIC outcomes matched |
| `conda run -n ml26 python -m pytest -q` | 194 passed, 2 skipped |
| `conda run -n ml26 ruff check src tests scripts` | PASS |
| `conda run -n ml26 ruff format --check src tests scripts` | PASS; 61 files formatted |

Latest receipt:
[pilot-task95-oracle-synthetic-20261118-v3.json](../reports/pilot-task95-oracle-synthetic-20261118-v3.json).
Versions 1 and 2 are preserved; v3 supersedes v2 after finite-tolerance
overflow handling and its focused regression test were added. The receipt
includes source/control hashes and metrics, and refuses overwrite.
No upstream evaluator, D3 image, notebook, agent or model was executed. Synthetic
control agreement is not a native-evaluator false-pass rate, real-task result,
scientific acceptance or proof of a real-task tolerance. Record/identity
differences accepted by less strict synthetic policies motivate a static
false-acceptance hypothesis only. Task 95 remains G0 PASS; G1/G2 BLOCKED;
G3-G6 NOT_RUN.

## 2026-11-18 — real task 95 controls, immutable image inspection and notebook audit

This entry supersedes the earlier same-day G2/unrun observations without changing
those historical receipts. No agent, model or third-party notebook was executed.
The user explicitly approved the native deterministic-reference comparison and
both additional image downloads; neither approval authorized a solver.

The pinned task 95 image's real PDB/matrix exactly matched the source snapshots.
A separate 50-digit Decimal reference preserved 60 atom identities and all other
records. Its vector RMSD against the independent float oracle was
0.000510255765555916 Angstrom; maximum atom error was 0.0006884040468270572,
below the 0.0008660254037844386 quantization bound. The output SHA-256 was
caa4a992b46aaee0257c3e025719e7210b76d6bccf140666e572c3e9872bddd6.

Twenty-one prelabelled real-input controls ran against the exact native evaluator.
Two positives were accepted; 14 of 17 contract negatives were rejected. Changed
atom identity, dangling connectivity and malformed PDB columns were accepted.
Two REVIEW_REQUIRED controls were also accepted. All processes exited zero;
process exit is therefore not a scientific verdict. The final batch took
13.541191057989636 seconds including container lifecycle. Repeated batches used
the same prediction hashes and do not increase the independent sample size.

The native run_and_eval reference comparison subsequently matched both the
separated evaluator verdict and the frozen reference hash. It used only authored,
reviewed reference code with bounded network-free containers. The gold-bearing
image remains prohibited for untrusted solvers. No gold content was read/copied.

Actual failures and fixes, with original receipts retained:

- Initial stopped-image inspection: Docker's absent CMD field broke direct Go
  template access; map lookup handled the absent field.
- Initial native evaluation: local logging rejected compression with max-file=1
  before container start; compress=false preserved the intended size cap.
- Compatibility approval: automatic review initially rejected the reference as a
  solver; explicit user clarification resolved this before execution.
- First executed native reference: Python 3.9 rejected zip(strict=True); explicit
  four-element indexing restored compatibility with identical output bytes.
- Initial small public retrieval: sandbox DNS failed; approved network retrieval
  succeeded, with both receipts retained.
- Initial figure rendering: fontconfig cache was unwritable; project-local cache
  variables resolved the warning in the final figure generation.

Tasks 88 and 290 were pulled by the explicitly approved digests, then inspected
using stopped containers only. Actual FASTA, observations and border data were
hashed and parsed; native reference/evaluator execution remains NOT_RUN. The
image data rights are not established by the GPLv3/LGPLv3 source licenses.

The existing Zenodo database retained its original hash and passed integrity
inspection. Recomputed counts were 27,271 -> 1,203 -> 879. The alternative
NULL-reason/zero-difference counts 1,287/947 include 84/68 timeout records.
Three sampled notebooks were retrieved at archived commits and matched their
Git blobs. Static findings included a syntax defect (18), missing absolute-path
inputs and state dependence (1727), and compiled/dependency/algorithm demands
(242). A one-character syntax probe is not a successful notebook recovery.

Primary commands and immutable receipts:

| Command / scope | Evidence |
|---|---|
| task95_inspect.py, stopped inspection | [final inspection](../reports/task95-20261118/image-inspection-v3.json) |
| task95_controls.py prepare | [frozen design and independent measurements](../reports/task95-20261118/prepared-controls-v3.json) |
| task95_controls.py evaluate | [21 native controls and exact Docker argv](../reports/task95-20261118/native-controls-v3.json) |
| task95_compatibility.py | [native/separated comparison](../reports/task95-20261118/native-compatibility-v2.json) |
| task95_inspect.py --task task_88 / task_290; pilot_additional_audit.py | [real input inspection](../reports/task95-20261118/additional-tasks-v1.json) |
| zenodo_audit.py; corpus_readiness.py --profile | [cohort queries](../reports/zenodo-20261118/cohort-audit-v6.local.json), [integrity/profile](../reports/zenodo-20261118/inspection-v3.local.json) |
| notebook_recovery_audit.py | [static source audit](../reports/zenodo-20261118/notebook-source-audit-v2.json) |
| pilot_figures.py | [figure provenance and data](../reports/figures/pilot-20261118-v2/figure-provenance.json) |
| reproduce_local.sh; pytest with Docker/database opt-ins | [final engineering validation](../reports/task95-20261118/final-validation-v1.json) |

[Measured results](TASK95_REAL_RESULTS.md), [limitations](BLOCKERS.md),
[report draft](../reports/scientific_report.md), [slides](../slides/update.md) and
[reproduction/handoff](SESSION_HANDOFF_20261118.md) now describe these observations.
No commit, staging, push, publication or supervisor message was made. LaTeX
compilation and page-count verification remain NOT_RUN: no compiler is installed.

Final engineering outcomes: offline reproducer exit 0, 206 tests passed / two
opt-in skips, Ruff lint PASS and 70 formatted files; Docker/database opt-in suite
208 passed. No containers remained, Git index empty. Final source review found
one historical provenance gap: image-inspection-v1's pre-fix source bytes were
not retained; its error/command/hash receipt remains unchanged. All final
successful scientific source hashes are verifiable. See the
[artifact audit](../reports/task95-20261118/final-artifact-audit-v2.json).

The first final-artifact audit was retained with two audit-harness findings:
self-referential links were checked before the receipt existed, and an existing
SYNTHETIC notebook fixture was overclassified as a real-data payload. The second
audit recognizes that explicit fixture and verifies self-links after writing
its new receipt. No scientific input, prediction or measurement was changed.

## 2026-11-18 — continuation engineering modularization

Added a shared typed experiment lifecycle module under
`src/scientific_notebook_agents/core/experiment.py`. It distinguishes
`NOT_RUN`, readiness, completion, engineering failure and explicit blocked
categories. Receipt validation binds configuration and input hashes but does
not infer scientific acceptance.

Extracted Task 290 spherical-variogram and spatial-prediction primitives from
the CLI into `src/scientific_notebook_agents/evaluation/spatial.py`. The existing
CLI remains the receipt generator and writes no new experimental measurements.
Added duplicate-serial and element-field PDB regressions plus lifecycle and
spatial unit tests.

Validation: `215 passed, 2 skipped`; Ruff lint passed; all 79 files passed
format checking. The new tests are OFFLINE/SYNTHETIC where applicable. No image
pull, Docker real execution, model call, paid API, notebook recovery or scientific
receipt replacement occurred.

## 2026-11-18 — rights-aware candidate ranking and receipt hardening

Corrected experiment receipt validation to parse timezone-aware UTC timestamps
and validate configuration and input hashes without placeholder mutation.
Added coordinate validation and Cholesky failure handling to the reusable
spatial module. Added a pre-execution notebook-candidate ranking interface:
source/data rights, source revision, environment reconstruction, scientific
output clarity and computational feasibility are separate gates. It does not
use historical or agent success to rank candidates.

The static ranking of the three already-inspected candidates classifies
notebooks 18 and 1727 as REVIEW_REQUIRED and notebook 242 as EXCLUDE. This is
an eligibility ranking, not source retrieval, data rights verification,
environment reconstruction or notebook execution.

Offline validation reached `223 passed, 2 skipped`; the real-database opt-in
suite reached `224 passed, 1 skipped`, with Docker skipped because its daemon
is unavailable in the current session. Ruff lint and formatting pass. No
network download, notebook execution, Docker container, model call or paid API
occurred in this continuation.

## 2026-11-24 — Zenodo 22652 standalone Stage 2 reference rehearsal

`TESTED_REAL / PASS` for one trusted reference execution in Docker. Start time
was `2026-11-24T00:41:37.048339+00:00`. The pinned official image was Python
3.12.14 slim Bookworm `linux/amd64`, with repository manifest digest and local
ID `sha256:1aaa65a85fda306ffb8b910824d4e93bdce61e212c7e87168123ea3073b41a1a`.
The candidate index was
`df82262acbf7c09f639f8b52e71d65a3e967f8f5024cf546ab449e152c90305e`.

The container ran as UID/GID `1000:1000` with no network, read-only root and
scientific inputs, and a single writable results mount. Exit code was `0`.
The attached Docker command took `0.527474` s. Container absence was confirmed
by ID and run label. The original candidate hashes and mounted input hashes
matched. The only output, `pred_results/kinematics.json`, was 605 bytes with
SHA-256 `e2c8f62fbe2b90ba13dea07f2f285e45d64e8f3b77025610d953e0cf08ac11bb`.
The independent scalar oracle and frozen pilot each matched `15/15` values at
`atol=rtol=1e-12`, with maximum absolute error `0.0` for both comparisons.

The private receipt is
`experiments/runs/zenodo_22652_stage2_docker_01/stage2_rehearsal.json`
with SHA-256 `d025f0f9e51ff7cdc2bc5ef82e7a63e8e43376b4b8b057769d28ab3cd296dc23`.
It records the exact commands, mount inspection, execution status and separate
SYNTHETIC verifier controls. The scientific result came from the real container.
External model calls were zero. Zenodo 22652 Stages 1, 3 and 4, full D3-Gym
creation and full notebook replay remain `NOT_RUN`.

## 2026-11-24 — Zenodo 22652 SYNTHETIC Stage 1 HTTP transport

The mock accepted a valid four-line verdict, recorded a consistent rejection,
and rejected contradictory flags, malformed or oversized responses, a wrong
model, truncation, tool calls and refusal. HTTP redirects and errors produced
one attempt each. Modified candidate or envelope bytes stopped before socket
connection. The existing real envelope's hash and all five file hashes matched
the archived Stage 2 receipt in a separate read-only check without HTTP.
Targeted transport, envelope and parser tests passed `40/40`. Real Stage 1
remains `NOT_RUN` with zero external calls.

## 2026-11-24 — Zenodo 22652 SYNTHETIC integration with the pinned Stage 1 driver

Executed the real `filter_tasks.py` entry point from D3-Gym commit
`5c981359b0e1cde597e7f1142bb8ddc7ea0c3cdb` with an in-memory direct API mock
callback and the local strict filter parser. The verified upstream rubric was
included verbatim with a tool-free execution note. The reviewed five-file
candidate used index SHA-256
`df82262acbf7c09f639f8b52e71d65a3e967f8f5024cf546ab449e152c90305e`.

One worker and one loopback request per case. The pinned driver copied one
coherent accepted candidate with all five original file hashes. A coherent
rejection, contradictory flags, and malformed text each produced zero
filtered copies. The hashes agreed with the archived standalone Stage 2 receipt.
The accepted-case mock wire-body SHA-256 was
`71a400043d37e4af364beb5fc6d2e79ad4dc53928c53f54bc68bceb4b481ba0f`.
Four receipts and upstream summaries are stored in the private ignored
directory `experiments/runs/zenodo_22652_stage1_pinned_mock_20261124/`.
The exact-candidate integration passed `4/4` and the targeted suite,
including Simo's separate synthetic Codex CLI checks, passed `77/77`.
Real Stage 1 remains `NOT_RUN`. External model calls were zero. No new Docker
experiment or evaluator generation ran.

## 2026-11-27 — Zenodo 22652 objective 3 HTTPS preflight and follow-up

`OFFLINE_PREFLIGHT` froze one tool-free OpenAI Chat Completions body for
`gpt-5.4-mini-2026-03-17`. The final body uses standard-tier pricing and
has SHA-256
`2913c5817ca3bf6b814e9764e78a86d66c025ab06ba61d0de5a4a5627e576158`
over 8,191 bytes. It is archived with its receipt in
`experiments/runs/zenodo_22652_stage1_openai_preflight_20261127_v2/`.
The earlier local preflight remains archived. API project access, five-file
transfer permission and enforceable pre-send spending control are pending.
No credentials were used and zero external model requests were attempted.

`TESTED_SYNTHETIC` exercised the pinned filter's HTTPS callback, wrong and
malformed responses, request ID and usage capture, authorization replay under
a copied filename, and the Stage 2 handoff. The genuine handoff rejects a
synthetic receipt. The test materialized the archived output at both pinned
paths and detected modified response or reference bytes. The original Docker
receipt and 605-byte output still match their recorded hashes. Stage 2 was
reused as evidence from the existing standalone experiment.

The pinned Stage 3 and 4 per-task entry points consumed one mock judge and
two mock generation completions for the accepted case. Rejection, invalid
verdict types, duplicate keys and nonfinite confidence prevented generation.
The mock evaluator fixture passed the static interface check. Live Stages
1, 3 and 4, generated evaluator execution and end-to-end creation remain
`NOT_RUN`. See the [objective 3 meeting update](OBJECTIVE_3_20261127.md) and
[provider and handoff runbook](NOTEBOOK_PROTOCOL.md#objective-3--one-shot-https-and-verified-reference-handoff).

Validation in `ml26` with Python 3.12.14 reached 34 focused tests and
327 passed with two opt-in skips in the full local reproducer. Ruff lint,
format checking and Git whitespace checking passed. The sandboxed baseline
reported 21 setup errors because it denied the existing synthetic loopback
server. The full offline reproducer ran with loopback available and the
optional Docker and real database checks disabled.

## 2026-11-27 — Objective 3 cap and input-bound review

`OFFLINE_PREFLIGHT` reproduced the archived 8,191-byte Chat Completions
body with the same SHA-256. The request limits generated tokens to 512.
The billable input-token upper bound and externally verified USD cap are
recorded as `null`. No project-owner evidence established a reservation for
this request. The documented monthly limit and prepaid cutoffs can lag.
The runner now rejects live options before inspecting credentials or
creating a run. A well-formed synthetic attestation exercised this guard.
[Project controls and verification](NOTEBOOK_PROTOCOL.md#verify-the-project-spend-and-token-bounds)

The [meeting demo](OBJECTIVE_3_20261127.md#offline-demo) checked the request,
Stage 2 receipt and result hashes, compared the archived result again with
both references (15/15 each, maximum absolute error 0.0) and passed 23
selected offline tests. Separately, the trusted oracle accepted the correct
and near-correct controls and rejected the wrong, malformed and missing
controls proposed in the [isolation design](ISOLATION_PROTOCOL.md#zenodo-22652-generated-evaluator-acceptance).
These are `SYNTHETIC` control expectations. No model-generated evaluator was
executed. The full offline suite passed 328 tests with two opt-in skips.
No model, authenticated API or Docker run occurred. The end-to-end creation
experiment remains `NOT_RUN`.

## 2026-11-27 — Objective 3 Codex Stage 1 verification, handoff, and offline Stage 3/4 readiness

Independently verified the prior ChatGPT-authenticated Codex CLI Stage 1 run
(`experiments/runs/zenodo_22652_stage1_codex_01/stage1_receipt.json`, SHA-256
`107e50525bff554a0ffa586b354020fda46c949dc1b21bcbbd6ad65e4f3375af`, model
`gpt-6.2-sol`, `codex-cli 0.171.0`, `dummy_data=0`, `has_mock=0`, `valid=1`,
elapsed `26.907369` s, 1 CLI launch) and the archived Stage 2 Docker run
(`experiments/runs/zenodo_22652_stage2_docker_01/stage2_rehearsal.json`, SHA-256
`d025f0f9e51ff7cdc2bc5ef82e7a63e8e43376b4b8b057769d28ab3cd296dc23`, prediction
SHA-256 `e2c8f62fbe2b90ba13dea07f2f285e45d64e8f3b77025610d953e0cf08ac11bb`,
15/15 scalar match, max absolute error `0.0`).

Completed `scripts/zenodo_22652_codex_transport.py` to close the pending tool-
permission and login-verification findings: generated a stripped per-workspace
`model-catalog.json` (`shell_type="disabled"`, `experimental_supported_tools=[]`,
`supports_search_tool=False`, `base_instructions` replacing the coding-agent
template, removing `tool_mode`, `apply_patch_tool_type`, `model_messages`, and
`multi_agent_version`), disabled bundled `.system` skills via `[[skills.config]]`,
removed un-disableable `unified_exec` from the `codex features list` check while
enforcing `shell_type="disabled"` and inspecting `codex debug prompt-input` tools
directly (`exposed_tools: ["request_user_input"]`), and combined `stderr` in
`verify_chatgpt_login` because `codex login status` prints to `stderr`.

Prepared and verified `experiments/runs/zenodo_22652_creation_01` offline:
- `handoff/handoff.json` (`4f86234af69a188589756b5262510f43a1f50cacdeb9efa799fca6668823fe91`),
  labeled `REUSED_VERIFIED_REFERENCE`, materializing `step2_executed/task_zenodo_22652`
  with identical 605-byte `pred_results/kinematics.json` and
  `benchmark/eval_programs/gold_results/kinematics.json`.
- `preflight.json` (`fc6d20a4fa23fc81df8d571b64377600619b1dc638d82fff34b42aaee973c930`),
  freezing exact `prompts/judge.txt`, `prompts/planner.txt`,
  `prompts/coder-template.txt`, and 12 `SYNTHETIC` evaluator controls.
- `verification.json` (`9f3e14eaaa5a9302d87a5bf53756c7fb17cf99c53e9cff89224950a389391742`),
  `OFFLINE_VERIFIED` (`codex_cli_chatgpt`, `PASS_OFFLINE`, 0 external model calls).

Offline test suite in `ml26`: 371 passed, 2 skipped (opt-in Docker/DB); Ruff
check and format check passed; `git diff --check` passed. Real Stage 3, Stage 4,
and isolated Docker evaluator validation remain `NOT_RUN` pending explicit user
approval, an active Docker daemon in WSL (`/var/run/docker.sock` currently absent),
and ChatGPT Codex quota availability (`live_access_or_quota: null`).

## 2026-11-27 — Objective 3 `creation_01` Stage 3 host-init failure and `creation_02` recovery preparation

Docker Desktop (`29.9.3`, `linux/x86_64`, `name=seccomp,profile=builtin`,
`/var/run/docker.sock`, `/usr/bin/docker -> /mnt/wsl/docker-desktop/cli-tools/usr/bin/docker`)
and the local digest-pinned `docker.io/library/python@sha256:1aaa65a85fda306ffb8b910824d4e93bdce61e212c7e87168123ea3073b41a1a`
image (`Volumes=null`) were verified without pulling.

The single authorized execution on `experiments/runs/zenodo_22652_creation_01`
(`approval.json` `0c2868f5...`, `attempt_started.json` `4ab2122e...`) failed at
Stage 3 host initialization (`creation_receipt.json` `2b1a45f8...`,
`real_stage3_status: "FAILED"`): `scripts/zenodo_22652_codex_transport.py::complete()`
wrote `transport/attempts/judge.json` (`aa5b154d...`) and then called
`output.mkdir(mode=0o700)` on `calls/judge` when `calls/` did not yet exist,
raising `FileNotFoundError` **before** `subprocess.Popen` launched `codex exec`.
No model judgment was obtained, 0 external `codex exec` processes ran, 0 new
model tokens were consumed, Stage 4 and the 12 Docker controls remained
`NOT_RUN`, and temporary `auth.json` was cleaned up. `zenodo_22652_creation_01`
is preserved untouched as an immutable failed-attempt audit record.

Fixed `scripts/zenodo_22652_codex_transport.py` (`7d6ba39a...`) to create
`output.parent.mkdir(mode=0o700, parents=True, exist_ok=True)` before writing
the attempt marker, added regression tests in
`tests/test_zenodo_22652_codex_transport.py` and `tests/test_zenodo_22652_creation.py`,
and prepared/verified the fresh checkpoint `experiments/runs/zenodo_22652_creation_02`
(`preflight.json` `f67b4404...`, `OFFLINE_VERIFIED`, `PASS_OFFLINE`, 0 external
model calls, no `approval.json`). Stage 1 (`107e5052...`) and Stage 2
(`d025f0f9...` / `e2c8f62f...`) remain unchanged.

## 2026-11-27 — Objective 3 `creation_02` real Stage 3 Judge attempt (quota limit)

Authorized `experiments/runs/zenodo_22652_creation_02` (`approval.json`
`ae8c39f4...`, `attempt_started.json` `55e8c2aa...`) verified Docker (`29.9.3`,
`sha256:1aaa65...`, `seccomp`) and ChatGPT login, created `calls/judge` (`0o700`),
and launched 1 real `codex exec` process (`gpt-6.2-sol`, `codex-cli 0.171.0`,
prompt `20f767bf...`). After `3.071931` s, `codex exec` exited `1`
(`NONZERO_EXIT`, `creation_receipt.json` `cb1ae27f...`, `calls/judge/receipt.json`
`667cd782...`); `calls/judge/events.jsonl` (`036e132d...`) recorded
`turn.failed`: `"You’ve hit your usage limit. Upgrade to Pro (https://chatgpt.com/explore/pro), visit https://chatgpt.com/settings/usage to purchase more credits or try again at 8:37 AM."`
`completion.txt` was empty (`0` bytes), `usage` and `cost_usd` were `null`,
Stage 4 (`Planner`, `Coder`) and the 12 isolated Docker evaluator controls
remained `NOT_RUN` (`0` Docker start attempts), and temporary `auth.json` was
cleaned up. `creation_01`, `creation_02`, Stage 1, and Stage 2 artifacts are
preserved.

## 2026-12-06 — Batch robustness fix and exhaustion audit of the no-inference supply

Goal: maximize genuinely new, reference-validated scientific tasks from the
156-source phase-2 state without new model inference, and remove the batch
fragility that let one invalid proposal abort a whole reference run.

Observed baseline (`zenodo_task_factory.py --state
data/raw/zenodo-task-factory-phase2 status`): 157 sources (156 SOURCE_ACQUIRED,
1 BLOCKED), 154 unique contents, 387 subtask signals, 25 REFERENCE_VALIDATED
tasks, 11 BLOCKED tasks, 9 inference invocations. `reports/final-acceptance.json`
reports 29 FINAL_ACCEPTED across 22 notebooks; regenerating Stage I
(`zenodo_factory_final.py`) reproduced 29 unchanged.

Unexploited-supply audit of the 7 REFERENCE_VALIDATED phase-2 tasks absent from
the ledger, decided with no new inference:
- `task_zenodo_18910_auto_9da5b32938` (pH describe): oracle identical to the
  already-accepted `task_zenodo_18910_co2_ph` — DUPLICATE.
- `task_zenodo_5859_model_03ce044468` (Resolution describe): values identical to
  accepted `task_zenodo_5859_xray_resolution` (grouping vs select only) —
  DUPLICATE. `task_zenodo_5859_model_667dcdb883` is count-only, a strict subset.
- `task_zenodo_22606_model_{2e75a3ae19,d1d9c7c099,f961a2bbe3}` (Mass describe over
  de Leva / Dempster-Winter body-segment-parameter tables): third-party published
  reference data; same data-rights block already recorded for the three batch-06
  BSP describes. RIGHTS_BLOCKED, not accepted.
Result: 0 genuinely new accepted tasks recoverable from the existing
reference-validated set. The 11 BLOCKED tasks are either correctly-rejected
multi-column summary/describe (ambiguous single scalar over N columns) or genuine
schema mismatches (`KeyError: 'Interaction'/'Method'`, `Fraction: 'HB'`, headerless
`22624` matrix); recovering any would require inventing a schema or new inference,
both disallowed.

Offline template synthesis over the full state
(`synthesize --rights production-rights.json`, no `--execute-models`) examined
all 154 notebooks and produced 0 new proposals: the deterministic, no-inference
supply is exhausted. 93 acquired notebooks carry >=1 scientific signal but have no
recipe yet; converting them needs model synthesis (Swiss AI / Codex, operator's
authenticated terminal) or manual reviewed recipes with per-source schema and
data-rights review.

Code change (the concrete deliverable): `process_batch` in
`scripts/zenodo_task_factory.py` no longer raises on a duplicate task identity or
a legacy-ID collision; each offending recipe is rejected individually as a
`BLOCKED` record with a reason and the batch continues. New
`recipes.supported_recipe(recipe)` pre-flight rejects structurally unsupported
schemas (unknown template, wrong column arity, bad `summary` metric, missing
inputs) before any dataset download or Docker reference execution. Two regression
tests added (`test_supported_recipe_accepts_and_rejects_structural_shapes`,
`test_process_batch_rejects_bad_recipes_per_item_without_aborting`). Suite: 411
passed, 59 skipped; Ruff clean; preflight OK. The committed acceptance ledger was
not modified (verified against a `/tmp` regeneration). No model provider was
contacted; no gold/oracle exposed; no dataset published.

## 2026-12-06 — Mass candidate discovery: 384 generated under generate-first paradigm

Goal: generate 100–200 new scientific task candidates from the acquired
notebooks, separating candidate discovery from final acceptance. New tooling,
no factory rebuild: `scripts/zenodo_mass_discovery.py` (discovery + flagging)
and `scripts/zenodo_mass_validate.py` (reconciliation against existing
reference/evaluator/solver/ledger evidence). Both are offline — no network, no
Docker, no model inference — so an interrupted run loses at most one candidate.

Discovery inspected all 154 unique acquired notebooks and emitted one candidate
per identifiable computation from the already-extracted AST subtask graph: **384
candidates generated and saved** (candidate directory + instruction + JSON each
in `experiments/runs/mass_production_01/`). Each carries full provenance
(notebook id/sha, repo, commit, DOI, source cell indices, a real source
excerpt), a scientific objective and task instruction authored from the detected
operations and section headings, resolved input paths (pinned URLs + checksums
where cached), an expected-output schema, an execution/verification plan, and
coexisting status flags. Scientific diversity across 10 task types:
figure_reproduction 217, descriptive_statistic 43, grouped_aggregation 34,
regression 27, distribution_summary 22, data_transformation 21,
numerical_integration 9, correlation 8, time_series_resampling 2,
classification 1.

Validation reconciled each candidate against real existing evidence (the
phase-2 task states and `reports/final-acceptance.json`), inheriting a measured
status only on a substantial (>=0.5) source-cell overlap. Statuses: GENERATED
366, FINAL_ACCEPTED 14 (map onto accepted tasks; flagged POTENTIAL_DUPLICATE),
REFERENCE_VALIDATED 3, INDEPENDENTLY_SOLVED 1. Flag counts: DATA_MISSING 369,
UNSUPPORTED_COMPUTATION 252 (figures/transforms/model training outside the
deterministic templates), LICENSE_PENDING_REVIEW 141, POTENTIAL_DUPLICATE ~54.

Staged solver readiness (`ready-for-solver.json`): **ready_now 0** (the
cached + rights-cleared data is saturated — every supported computation over
on-disk data is already an accepted task), **after_data_acquisition 73**
(supported computation with pinned inputs not yet downloaded; across 22
notebooks, becomes reference-validatable after bounded data acquisition + schema
synthesis), **needs_reviewed_program 239** (richer computations needing a
reviewed reference program). Novel permissively-licensed notebooks leading the
after-data tranche: 5861 (Apache-2.0, 13), 2826 (MIT, 6), 16217 (MIT, 6),
6990 (MIT, 5), 21/5862/16042/19673 (3 each).

The model-synthesis budget ledger already holds **9 reserved calls**; the exact
bounded operator command (data acquire + Swiss AI/Codex synthesis +
reference + evaluator + blinded solve, cumulative budgets) is recorded in
`experiments/runs/mass_production_01/OPERATOR_COMMANDS.md`. No external inference
was launched; the committed acceptance ledger stays at 29 FINAL_ACCEPTED. Three
regression tests added. Suite: 415 passed, 59 skipped; Ruff clean.

## 2026-12-06 — 14 new reference+evaluator-validated tasks from mass-production candidates

Converting the 384 mass-discovery candidates into executable tasks. Real Docker
execution, not an audit. New helper `scripts/zenodo_mass_acquire.py` (bounded
pinned-input acquisition, per-file flag on failure). An isolated factory state
under `experiments/runs/mass_production_01/factory_state/` kept this work out of
the phase-2 state.

Data availability: the priority-tranche remote pins largely 404 now (repos/
commits no longer public at those SHAs; a known-good control URL still fetched,
so the network is fine). The executable supply is therefore the already-cached,
rights-cleared inputs from prior batches (70 input blobs; 26 mapped to task
manifests across 12 notebooks). Every 404 is recorded as FETCH_FAILED per file.

Over those cached inputs I authored and oracle-checked curator recipes
(`CURATOR_REVIEWED`, build_recipes.py / build_recipes2.py), each reproducing a
computation the source notebook actually performs: 15 recipes passed the
independent rational oracle; 3 were rejected before execution (single-row group
-> sample-std division by zero; unnamed-index CSV header), never forced. The 15
ran through the existing `batch` Docker reference pipeline: **15 REFERENCE_
VALIDATED** (two network-disabled runs each, identical output hashes, negative
control rejected). Checked by oracle fingerprint against the 29 accepted: **14
distinct, 1 true duplicate** (`task_zenodo_5861_distance_by_interaction`,
excluded). Per instruction, no status was inherited from cell overlap; each
task has its own reference evidence.

The 14 distinct tasks were exported to
`experiments/runs/mass_production_01/mass-batch/` and all **passed Stage G**
(`zenodo_factory_evaluator.py`): a FACTORY_DETERMINISTIC evaluator each, 8/8
controls in Docker. All 14 blinded solver workspaces were prepared
(`zenodo_factory_solver.py`, no `--execute`) with **isolation verified** (no
gold/oracle leak, no path escape) — 0 model calls.

New tasks (notebook, template, domain):
- 18910 corr OD600~pH; OD600 & pH describe by (strain, condition) — microbial physiology
- 19519 aridity describe by state; corr tmax_jul~GDD; OLS tmax_jul~lat — agricultural climate
- 4678 corr & OLS xvar~yvar — evolutionary genomics (PGLS inputs)
- 5861 Ligand_X describe by Interaction; corr Ligand_X~Receptor_X — structural biology
- 6277 corr & OLS temp~cnt; hum describe by season — urban mobility
- 6270 corr sepal length~width — pattern recognition

Results are scientifically sensible (OD600~pH r=-0.70; bonded Ligand_X~Receptor_X
r=0.9995; temp~cnt r=0.63; iris sepal length~width r=-0.12). Stage H blinded
solving needs authorized Codex quota; exact command and cumulative budget
ceilings (synthesis ledger 9 reserved + 0 added this session; prior solver runs
33 reserved; new run budget 14) are in the run's OPERATOR_COMMANDS.md.
Committed acceptance ledger unchanged at 29. Suite 415 passed, 59 skipped; Ruff
clean. No data published, no secrets, nothing fabricated.

## 2026-12-06 — mass production campaign 05 (batch-12)

Production over the 33-record campaign-05 provenance queue; CURATOR_REVIEWED
recipes, 0 model-inference calls. Provenance reviewed per input from pinned
repository licenses and data nature (RIGHTS_DECISIONS.md): authorized 4 inputs
across 3 notebooks (fingeRNAt 5862 Apache-2.0, NTF2Analysis 19676 MIT,
carboxecoli 18913 MIT — all author-generated computational/experimental output);
held 3 notebooks as human-subject (23622, 8810, 16042); blocked third-party
reference (8279, 3080, 17389, 7137) and unestablishable schema/format (18914,
18923 xlsx, 11264, 19661, 22624, 8893, 8325).

11 recipes authored and oracle-checked; 11 REFERENCE_VALIDATED (2 network-off
Docker runs each, max abs error ~1e-16, SYNTHETIC negative control rejected);
11 Stage G passed (FACTORY_DETERMINISTIC, 8/8 controls); 11 Stage H workspaces
prepared with isolation verified, 0 model calls. Authoritative three-level dedup
(zenodo_factory_final): 105 candidates, 102 unique, all 11 new tasks unique,
32 distinct notebooks. Failures: 1 export-arity rejection (repaired to a
single-column describe), 1 recipe-change guard (re-validated); 0 permanent.

Tasks (notebook, computation, domain):
- 5862 describe ligand RMSD / Tanimoto; corr RMSD~Tanimoto (r=-0.77); OLS
  Tanimoto~RMSD (R²=0.59); corr cosine~Tversky (r=0.99); describe RNA RMSD;
  corr DI~INF (r=-0.80) — structural bioinformatics (RNA-ligand docking)
- 19676 describe design stability score (3729 designs) — de novo protein design
- 18913 describe arg 13C fraction; corr arg~glu (r=0.48); glu 13C by bioreactor
  condition (grouped) — microbial physiology (13C labeling)

New FINAL_ACCEPTED this session: 0 (blinded Stage H intentionally not run in the
curator session). Committed acceptance ledger restored and unchanged at 94
candidates / 91 accepted; synthesis budget ledger unchanged at reserved=16.
SwissAI operator handoff (OPERATOR_SWISSAI.sh, model
SwissAI-Research/Qwen/Qwen3.8-27B, ≤24 reservations, solving disabled) validated
offline with no provider call. Suite 427 passed, 59 skipped; Ruff clean. No data
published, no secrets, nothing fabricated.

## AUTO-GEN-001 — reusable automatic recipe generator (6 December)

Implemented the missing automatic recipe generator
(`scripts/zenodo_factory_generator.py`): the deterministic step between
discovery and execution. It reads a cached phase-2 source, re-derives the static
AST `automatic_proposals` (`zenodo_factory_analysis.proposal`: template, metric,
group key and measured columns, all read from the notebook AST), binds each
proposal to the authoritative reviewed data-rights record
(`production-rights.json`, whose `asset` carries the pinned raw-GitHub URL,
verified SHA-256, byte size, SPDX license, license URL and attribution), and
assembles a complete, schema-valid factory recipe (deterministic id/slug/title/
question/output, reviewed cells, notebook SHA-256, template parameters, a
projection `mapping` from a clean canonical column name to the real header). It
validates every recipe with the factory's own `supported_recipe` /
`require_column_arity` guards before emitting, and emits a plain
`recipes.json`-format list the existing `process_batch` consumes unchanged. No
oracle, gold program, evaluator, deduplicator or solver was rebuilt.

Anti-fabrication: a proposal whose input has no reviewed rights record is
retained as a `FLAGGED_RIGHTS_PENDING`/`FLAGGED_DATA_NOT_CACHED` audit record,
never a recipe and never dropped. Licenses are read from the reviewed ledger,
never invented.

Honest empirical finding on the real corpus
(`python -m scripts.zenodo_factory_generator`): 216 notebooks inspected, **0
bindable AST proposals**, 8 reviewed notebooks skipped. The conservative detector
binds only unambiguous `df['col'].stat()` forms; the real notebooks compute via
`np.loadtxt`/`np.mean`/chained `groupby`, whose measured column cannot be named
without guessing (forbidden). This is exactly why every prior batch recipe was
hand-authored.

End-to-end demonstration (`scripts/zenodo_generator_demo.py`): over genuine,
rights-cleared CC-BY-4.0 published data (`demotu/bmc` `3dPendulum.txt`, notebook
22662, already acquired and reviewed; sha256 bd36a645…), a small
`GENERATOR_DEMONSTRATION`-labelled driver notebook computes a column describe in
the detector's supported form. The generator produced the recipe automatically
(`gen_describe_m1_y_m_e6972df896`); the unchanged factory pipeline synthesized
the gold program and independent rational oracle and executed it in the standard
isolated Docker runner (`python@sha256:1aaa65…`, `--network=none`, `--read-only`,
`--cap-drop=ALL`, 128m, 1 cpu). Result: **REFERENCE_VALIDATED** — two runs exit 0
and byte-identical, 5/5 values matched the oracle (count/mean/sample-std/min/max
of the real `m1_Y (m)` column), SYNTHETIC negative control rejected. Runtimes
~1.1 s and ~0.9 s. The task is a labelled generator demonstration, not a
FINAL_ACCEPTED scientific task; the run lives in the gitignored
`experiments/runs/automatic_recipe_generation/`.

Tests: `tests/test_zenodo_generator.py` (7 new) cover valid describe/summary
generation, synthesize+oracle agreement, rights-missing flagging (no
fabrication), reviewed-notebook skipping, slug dedup and the output-path guard.
Full suite **452 passed, 59 skipped**; Ruff clean; preflight OK. No model
inference, no new dependency, no network beyond the pinned input already cached.
Committed acceptance ledger unchanged; model reservation ledger unchanged at 19.

## CONSOLIDATION-001 — Zenodo contribution + D3-Gym handoff (6 December)

Aggregated the full factory corpus (batches 07–15 added to the delivery) into
the honest acceptance ledger and prepared the team handoff. The committed
`reports/final-acceptance.json` regenerates byte-identically from package
evidence via `scripts/zenodo_factory_final.py` (sha256
893feb893e169a88972848619c30c84ff6473d8b9108d01054bfeee1cd170bb6), confirming it
is genuine, not hand-edited.

Baseline (verified): 120 candidates, 117 unique, 3 duplicates, 112
FINAL_ACCEPTED across 36 distinct notebooks; 120 reference-validated; 120
factory-deterministic evaluators (only task_zenodo_4083 also has an upstream
D3-Gym model evaluator); 112 independently solved (unique); isolation verified
for all; 5 evaluator-validated withheld; 3 duplicates excluded. Permission among
accepted: 106 ELIGIBLE_PENDING_REVIEW, 6 PENDING_INSTITUTIONAL_PERMISSION (all
model-synthesized). Across the full 120-ledger: 14 PENDING (6 accepted, 3
duplicates, 5 withheld).

Rich-plan hybrid pilot (batch-15): task_zenodo_18913_rich_e674d77f030150d4
(notebook 18913, flamholz/carboxecoli MIT, doi:10.7554/eLife.59882). Swiss AI
Qwen proposal → reference + Decimal oracle → pandas cross-check vs notebook
equations → Docker reference → evaluator-validated → blinded Codex first-attempt
solve, isolation verified. Human scientific review required: one of two plans
rejected; the surviving plan used a corrected recipe carrying output_schema
key=[sample_name], values=[mean_f12c_cyto]. One accepted scientific task, not
unattended mass production; both reference attempts are not counted as separate
tasks.

Consolidation (no inference, no architecture change): zenodo_rich_plans.py
archived as V1; zenodo_rich_plans_v2.py designated supported entry point and now
auto-emits output_schema from the compiled plan (plan group → key, metric names
→ values). 197 Ruff violations across the two rich-plan modules fixed: ruff
format, a B023 loop-binding rewrite to a module-level operator comparator table,
and a scoped per-file E501 exemption for the verbatim model prompt and
gold-program/instruction template literals (part of the content-addressed cache
key and emitted reference; must not be wrapped). SYSTEM-prompt and cache-key
digests verified byte-identical before/after (v2 SYSTEM
ec4649b41c20275e60b7f3e7be5c0a76a47e7359465d03d4cdf395d6e483daf1).

New tooling: zenodo_accepted_inventory.py (112-task JSON + TSV),
zenodo_runnable_queue.py (112/112 runnable from Git; 106 model-inference-cleared,
6 permission-pending), zenodo_evidence_manifest.py (224 trusted receipts
checksummed, 0 missing, 28 run roots, for restricted institutional transfer).
Regression tests: test_zenodo_reviewed_program.py (reviewed_program preflight +
output-schema), test_zenodo_accepted_inventory.py (inventory/queue invariants).

No-inference D3-Gym smoke test: blinded solver prepare-only on the rich pilot →
PREPARED, isolation_verified true, 0 attempts; exported agent workspace holds
only task_instruction.txt and benchmark/datasets/ (no gold/oracle/reference).
Handoff doc: docs/ZENODO_D3GYM_HANDOFF.md. Suite 462 passed, 59 skipped; Ruff
clean; preflight OK. No model inference; model-reservation ledger unchanged.
