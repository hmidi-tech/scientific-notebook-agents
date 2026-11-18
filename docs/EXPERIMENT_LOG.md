# Execution log — 16–17 November 2026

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
