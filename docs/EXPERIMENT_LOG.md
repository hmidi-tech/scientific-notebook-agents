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
