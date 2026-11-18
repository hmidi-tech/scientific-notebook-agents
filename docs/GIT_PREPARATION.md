# Git publication preparation

The repository is on `feature/scientific-task-benchmark-pilot`. Group A is
committed as `3a840735d853e7afd5bbc316f3be87b012315d93`. The origin remote is
`hmidi-tech/scientific-notebook-agents`.

No push has occurred. This document proposes the remaining project integration
groups only.

## Working-tree inventory

The worktree contains 37 tracked modifications and 137 visible untracked files.
No untracked file is at least 1 MB. Raw databases, archives, the `.local/`
directory and model/Docker artifacts are excluded by ignore rules.

## Untracked-file classification

### SHOULD_TRACK

- `.github/workflows/ci.yml`
- `benchmarks/pilot/` public cards, instructions and metadata
- `deliverables/final_2026/` after final team/rights approval
- `docs/ADDITIONAL_TASKS_INSPECTION.md`
- `docs/APERTUS_EVALUATION_PROTOCOL.md`
- `docs/ARCHITECTURE.md`
- `docs/BENCHMARK_METHODS.md`
- `docs/D3_IMAGE_CHECKLIST.md`
- `docs/GIT_PREPARATION.md`
- `docs/METHODOLOGY.md`
- `docs/PILOT_EVALUATOR_AUDIT.md`
- `docs/PILOT_FILE_INVENTORY.md`
- `docs/SESSION_HANDOFF_20261118.md`
- `docs/TASK95_EXECUTION_REVIEW.md`
- `docs/TASK95_REAL_RESULTS.md`
- `docs/TASK95_SCIENTIFIC_REVIEW.md`
- `docs/TEAM_GUIDE.md`
- `docs/sources/` public source receipts
- `experiments/configs/zenodo_*.json`
- Canonical public figures in
  `reports/figures/final-20261118-v2/` and
  `reports/figures/pilot-20261118-v2/`
- Task 95 review, control and kriging receipts under
  `reports/task95-20261118/`, except no private PDB bytes or gold outputs are stored
- Synthetic PDB and pilot receipts under `reports/pilot-*`
- Public Zenodo aggregate/source-audit receipts under
  `reports/zenodo-20261118/`
- `reports/scientific_report.md`
- `reports/scientific_report.tex`
- `reports/scientific_report.pdf`
- `scripts/` listed as untracked below
- `src/scientific_notebook_agents/core/`
- `src/scientific_notebook_agents/corpus/selection.py`
- `src/scientific_notebook_agents/d3/registry.py`
- `src/scientific_notebook_agents/evaluation/pdb_rigid.py`
- `src/scientific_notebook_agents/evaluation/spatial.py`
- All visible untracked `tests/test_*.py` files

The untracked scripts are:
`final_figures.py`, `notebook_recovery_audit.py`, `pdb_rigid_experiment.py`,
`pdb_rigid_fixtures.py`, `pilot_additional_audit.py`, `pilot_figures.py`,
`pilot_registry.py`, `task290_kriging_audit.py`, `task88_input_review.py`,
`task95_compatibility.py`, `task95_controls.py`, `task95_inspect.py`,
`task95_reference.py`, `task95_review.py`, and `zenodo_audit.py`.

### SHOULD_IGNORE

- `.local/` and all machine-specific session files
- `reports/local-runs/**`
- `**/*.local.json`
- Raw SQLite, ZIP, processed data and external snapshots
- `.venv/`, caches, model and Docker artifacts

The ignore rules now cover timestamped local-run receipts and nested local JSON
receipts. Existing ignored or still-visible local artifacts must not be staged
by broad pathspecs.

### PRIVATE_DO_NOT_PUBLISH

- `data/raw/**`
- `data/processed/**`
- `external/**`
- Credentials and environment files
- Model weights/checkpoints
- Private gold/results/evaluators
- The local Zenodo SQLite and archive
- Untracked private notebook outputs or hidden solver artifacts

No private file is visible as an untracked path because ignore rules already
exclude the private directories and extensions.

### NEEDS_REVIEW

- Final manuscript, supervisor memo and course checklist: authors/supervisor
  approval and data-rights review remain unresolved.
- `benchmarks/pilot/` metadata: D3-Gym/PDB/FASTA rights and task redistribution
  scope require review despite no raw gold data.
- Task 95 native receipts: public publication is gated by the separate data and
  independent-science-review decisions; no raw PDB is included.
- Zenodo `.local.json` receipts and source audit: retain privately until
  machine-local fields and rights claims are sanitized or explicitly accepted.
- Duplicate pilot figure sets under `reports/figures/pilot-20261118-v1/`:
  preserve for provenance, but exclude the first group until a canonical
  v2-only evidence set is approved.
- `docs/ENVIRONMENT.md` and other machine-specific commands: replace or avoid
  absolute `/home/amine` paths in final publication. Existing machine-specific
  commands have been replaced with environment-activation commands where
  canonical; historical receipts remain subject to manual review.
- Project-wide license: no `LICENSE` or `COPYING` file currently exists. Team
  approval is required before selecting a redistribution license.

## Tracked-modification ownership

The 37 tracked modifications must be grouped as follows:

### Group A — Package and CI

Files:

- `.gitignore`
- `pyproject.toml`
- `CONTRIBUTING.md`
- `README.md`
- `.github/workflows/ci.yml`
- `scripts/reproduce_local.sh`
- `scripts/snapshot_evidence.py`
- `tests/test_integration_resources.py`
- `tests/test_evidence_snapshot.py`

Message: `build: add installable package and offline CI`

Tests: package editable install, `python scripts/preflight.py`,
`python -m pytest -q`, Ruff lint/format.

### Group B — Core provenance

Files:

- `src/scientific_notebook_agents/core/`
- `tests/test_experiment_lifecycle.py`

Message: `test(core): validate experiment lifecycle receipts`

### Group C — D3 and agent isolation

Files:

- `src/scientific_notebook_agents/d3/evaluator.py`
- `src/scientific_notebook_agents/d3/isolation.py`
- `src/scientific_notebook_agents/d3/manifest.py`
- `src/scientific_notebook_agents/d3/registry.py`
- `src/scientific_notebook_agents/agents/`
- `scripts/d3_lifecycle_demo.py`
- `scripts/d3_smoke.py`
- `tests/test_d3_evaluation.py`
- `tests/test_manifest_isolation.py`
- `tests/test_backends.py`

Message: `feat(d3): preserve gold-separated task lifecycle`

### Group D — Corpus and notebooks

Files:

- `src/scientific_notebook_agents/corpus/sqlite.py`
- `src/scientific_notebook_agents/corpus/selection.py`
- `src/scientific_notebook_agents/notebooks/audit.py`
- `src/scientific_notebook_agents/cli.py`
- `scripts/corpus_readiness.py`
- `scripts/notebook_recovery_audit.py`
- `scripts/zenodo.py`
- `scripts/zenodo_audit.py`
- `experiments/configs/zenodo_8226725_active_v1.json`
- `experiments/configs/zenodo_8226725_all_flags_v1.json`
- `experiments/configs/zenodo_8226725_null_reason_v1.json`
- `tests/test_cli_demo.py`
- `tests/test_corpus.py`
- `tests/test_notebook_selection.py`
- `tests/test_zenodo_definitions.py`

Message: `feat(corpus): add read-only cohorts and candidate ranking`

### Group E — Scientific evaluators

Files:

- `src/scientific_notebook_agents/evaluation/pdb_rigid.py`
- `src/scientific_notebook_agents/evaluation/spatial.py`
- `src/scientific_notebook_agents/evaluation/numeric.py`
- `src/scientific_notebook_agents/evaluation/quality.py`
- `src/scientific_notebook_agents/evaluation/__init__.py`
- `scripts/pdb_rigid_experiment.py`
- `scripts/pdb_rigid_fixtures.py`
- `scripts/pilot_registry.py`
- `scripts/task290_kriging_audit.py`
- `scripts/task95_compatibility.py`
- `scripts/task95_controls.py`
- `scripts/task95_inspect.py`
- `scripts/task95_reference.py`
- `scripts/task95_review.py`
- `tests/test_pdb_rigid.py`
- `tests/test_spatial.py`
- `tests/test_task95_controls.py`
- `tests/test_pilot_registry.py`

Message: `feat(evaluation): add modular PDB and spatial verifiers`

### Group F — Scientific evidence

Files:

- `benchmarks/pilot/`
- `reports/task95-20261118/`
- `reports/pilot-*`
- `reports/scientific_report.*`
- canonical `reports/figures/final-20261118-v2/`
- canonical `reports/figures/pilot-20261118-v2/`
- `scripts/final_figures.py`
- `scripts/pilot_additional_audit.py`
- `scripts/pilot_figures.py`
- `scripts/task88_input_review.py`
- selected public Zenodo aggregate receipts

Exclude from this commit:

- `reports/local-runs/**`
- `**/*.local.json`
- `reports/figures/pilot-20261118-v1/**`
- raw databases, archives and private notebook files

Message: `docs: publish verified scientific receipts and manuscript`

### Group G — Canonical documentation

Files:

- `docs/ARCHITECTURE.md`
- `docs/METHODOLOGY.md`
- `docs/TEAM_GUIDE.md`
- `docs/GIT_PREPARATION.md`
- `docs/STATUS.md`
- `docs/EXPERIMENT_LOG.md`
- `docs/BLOCKERS.md`
- `docs/FUNNEL_ANALYSIS.md`
- `docs/NOTEBOOK_PROTOCOL.md`
- `docs/ISOLATION_PROTOCOL.md`
- `docs/DATA_PROVENANCE.md`
- `docs/D3_WORKFLOW_AUDIT.md`
- `docs/INTEGRATION_AUDIT.md`
- `docs/ADDITIONAL_TASKS_INSPECTION.md`
- `docs/APERTUS_EVALUATION_PROTOCOL.md`
- `docs/BENCHMARK_METHODS.md`
- `docs/D3_IMAGE_CHECKLIST.md`
- `docs/PILOT_EVALUATOR_AUDIT.md`
- `docs/PILOT_FILE_INVENTORY.md`
- `docs/SESSION_HANDOFF_20261118.md`
- `docs/TASK95_REAL_RESULTS.md`
- `docs/TASK95_SCIENTIFIC_REVIEW.md`
- `docs/TASK95_EXECUTION_REVIEW.md`
- `docs/DECISIONS.md`
- `docs/ENVIRONMENT.md`
- `docs/PLAN.md`
- `docs/MEETING_UPDATE.md`
- `docs/QUESTIONS_FOR_ANTONIO.md`
- `docs/RESEARCH_QUESTIONS.md`
- `docs/LITERATURE_NOTES.md`
- `docs/sources/`

Message: `docs: consolidate reproducibility and research status`

### Group H — Review delivery

Files:

- `deliverables/final_2026/`
- `slides/update.md`
- `reports/report_outline.md`

Message: `docs: add final team and supervisor review package`

## Independent review and test evidence

All groups after the package group must use repository-relative imports and tests.
The full offline suite is 223 passed and 2 skipped in the latest default run.
The real-database opt-in suite is 224 passed and 1 Docker skip.
Ruff lint and formatting pass; package CLI `sna` is installed editable.

Before each commit, run focused tests and then the smallest required full suite:

- A: package, CLI, `.github` and fresh offline startup
- B: `tests/test_experiment_lifecycle.py`
- C: D3/evaluator/isolation tests
- D: corpus/notebook/CLI tests
- E: PDB, spatial and Task 95 tests
- F/H: manifest/link and PDF-hash checks
- G: documentation link and consistency checks

## Explicit staging commands

These commands are exact and do not use `git add .`:

```bash
git add .gitignore pyproject.toml CONTRIBUTING.md README.md \
  .github/workflows/ci.yml scripts/reproduce_local.sh \
  scripts/snapshot_evidence.py tests/test_integration_resources.py \
  tests/test_evidence_snapshot.py

git add src/scientific_notebook_agents/core \
  tests/test_experiment_lifecycle.py

git add src/scientific_notebook_agents/d3 \
  src/scientific_notebook_agents/agents \
  scripts/d3_lifecycle_demo.py scripts/d3_smoke.py \
  tests/test_d3_evaluation.py tests/test_manifest_isolation.py \
  tests/test_backends.py

git add src/scientific_notebook_agents/corpus/sqlite.py \
  src/scientific_notebook_agents/corpus/selection.py \
  src/scientific_notebook_agents/notebooks/audit.py \
  src/scientific_notebook_agents/cli.py \
  scripts/corpus_readiness.py scripts/notebook_recovery_audit.py \
  scripts/zenodo.py scripts/zenodo_audit.py \
  experiments/configs/zenodo_8226725_active_v1.json \
  experiments/configs/zenodo_8226725_all_flags_v1.json \
  experiments/configs/zenodo_8226725_null_reason_v1.json \
  tests/test_cli_demo.py tests/test_corpus.py \
  tests/test_notebook_selection.py tests/test_zenodo_definitions.py

git add src/scientific_notebook_agents/evaluation/__init__.py \
  src/scientific_notebook_agents/evaluation/pdb_rigid.py \
  src/scientific_notebook_agents/evaluation/spatial.py \
  src/scientific_notebook_agents/evaluation/numeric.py \
  src/scientific_notebook_agents/evaluation/quality.py \
  scripts/pdb_rigid_experiment.py scripts/pdb_rigid_fixtures.py \
  scripts/pilot_registry.py \
  scripts/task290_kriging_audit.py scripts/task95_compatibility.py \
  scripts/task95_controls.py scripts/task95_inspect.py \
  scripts/task95_reference.py scripts/task95_review.py \
  tests/test_pdb_rigid.py tests/test_spatial.py \
  tests/test_task95_controls.py tests/test_pilot_registry.py

git add benchmarks/pilot \
  reports/task95-20261118 \
  reports/pilot-task95-oracle-synthetic-20261118-v1.json \
  reports/pilot-task95-oracle-synthetic-20261118-v2.json \
  reports/pilot-task95-oracle-synthetic-20261118-v3.json \
  reports/pilot-task95-static-audit-20261118-v1.json \
  reports/pilot_sources_20261118.json \
  reports/pilot_validation_20261118.json \
  reports/scientific_report.md reports/scientific_report.tex \
  reports/scientific_report.pdf \
  reports/figures/final-20261118-v2 \
  reports/figures/pilot-20261118-v2 \
  scripts/final_figures.py scripts/pilot_additional_audit.py \
  scripts/pilot_figures.py scripts/task88_input_review.py

git add docs/ARCHITECTURE.md docs/METHODOLOGY.md docs/TEAM_GUIDE.md \
  docs/GIT_PREPARATION.md docs/STATUS.md docs/EXPERIMENT_LOG.md \
  docs/BLOCKERS.md docs/FUNNEL_ANALYSIS.md docs/NOTEBOOK_PROTOCOL.md \
  docs/ISOLATION_PROTOCOL.md docs/DATA_PROVENANCE.md \
  docs/D3_WORKFLOW_AUDIT.md docs/INTEGRATION_AUDIT.md \
  docs/ADDITIONAL_TASKS_INSPECTION.md docs/APERTUS_EVALUATION_PROTOCOL.md \
  docs/BENCHMARK_METHODS.md docs/D3_IMAGE_CHECKLIST.md \
  docs/PILOT_EVALUATOR_AUDIT.md docs/PILOT_FILE_INVENTORY.md \
  docs/SESSION_HANDOFF_20261118.md docs/TASK95_REAL_RESULTS.md \
  docs/TASK95_SCIENTIFIC_REVIEW.md docs/TASK95_EXECUTION_REVIEW.md \
  docs/DECISIONS.md docs/ENVIRONMENT.md docs/PLAN.md \
  docs/MEETING_UPDATE.md docs/QUESTIONS_FOR_ANTONIO.md \
  docs/RESEARCH_QUESTIONS.md docs/LITERATURE_NOTES.md docs/sources

git add deliverables/final_2026 slides/update.md reports/report_outline.md
```

Run `git diff --cached --stat` and `git diff --cached --check` after each
explicit staging command. No staging command is authorized until the user
approves the first operation.
