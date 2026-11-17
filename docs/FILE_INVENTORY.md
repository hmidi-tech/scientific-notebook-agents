# Local file inventory — 17 November 2026

The explicit recommended initial-commit list is [INITIAL_COMMIT_FILES.txt](INITIAL_COMMIT_FILES.txt).
It lists reviewed project code, English documentation, authored fixtures, small
provenance receipts and synthetic evidence. Nothing has been staged or committed.
The original operator Markdown files were inspected and retained; Windows metadata
sidecars were preserved locally and excluded from Git.

Recommended files in the current local tree:

```text
.github/pull_request_template.md
.gitignore
AGENTS.md
CODEX_CONTINUATION_PROMPT.md
CODEX_MASTER_PROMPT.md
CONTRIBUTING.md
Makefile
README.md
START_HERE.md
data/README.md
docs/BLOCKERS.md
docs/D3_WORKFLOW_AUDIT.md
docs/DATA_ACCESS.md
docs/DATA_PROVENANCE.md
docs/DECISIONS.md
docs/ENVIRONMENT.md
docs/EXPERIMENT_LOG.md
docs/FILE_INVENTORY.md
docs/FUNNEL_ANALYSIS.md
docs/INITIAL_COMMIT_FILES.txt
docs/INTEGRATION_AUDIT.md
docs/ISOLATION_PROTOCOL.md
docs/KOHLER_NOTES.md
docs/LITERATURE_NOTES.md
docs/MEETING_UPDATE.md
docs/NOTEBOOK_PROTOCOL.md
docs/PLAN.md
docs/PUBLISHING_CHECKLIST.md
docs/QUESTIONS_FOR_ANTONIO.md
docs/RESEARCH_QUESTIONS.md
docs/STATUS.md
docs/configs/main_branch_protection.json
docs/sources/d3_upstream.json
docs/sources/zenodo_8226725.json
experiments/configs/miniature_funnel.json
experiments/synthetic_solution/solution.py
external/README.md
pyproject.toml
reports/d3_lifecycle.synthetic.json
reports/report_outline.md
reports/reproducibility.json
reports/synthetic_demo.json
scripts/corpus_readiness.py
scripts/d3_evaluate.py
scripts/d3_lifecycle_demo.py
scripts/d3_smoke.py
scripts/offline_demo.py
scripts/preflight.py
scripts/reproduce_local.sh
scripts/review_initial_commit.py
scripts/snapshot_evidence.py
scripts/workflow_plan.py
scripts/zenodo.py
slides/update.md
src/scientific_notebook_agents/__init__.py
src/scientific_notebook_agents/__main__.py
src/scientific_notebook_agents/agents/__init__.py
src/scientific_notebook_agents/agents/backends.py
src/scientific_notebook_agents/agents/process.py
src/scientific_notebook_agents/cli.py
src/scientific_notebook_agents/corpus/__init__.py
src/scientific_notebook_agents/corpus/download.py
src/scientific_notebook_agents/corpus/fixtures.py
src/scientific_notebook_agents/corpus/sqlite.py
src/scientific_notebook_agents/d3/__init__.py
src/scientific_notebook_agents/d3/docker.py
src/scientific_notebook_agents/d3/evaluator.py
src/scientific_notebook_agents/d3/isolation.py
src/scientific_notebook_agents/d3/manifest.py
src/scientific_notebook_agents/d3/submission.py
src/scientific_notebook_agents/d3/workflow.py
src/scientific_notebook_agents/demo.py
src/scientific_notebook_agents/evaluation/__init__.py
src/scientific_notebook_agents/evaluation/numeric.py
src/scientific_notebook_agents/evaluation/quality.py
src/scientific_notebook_agents/notebooks/__init__.py
src/scientific_notebook_agents/notebooks/audit.py
src/scientific_notebook_agents/preflight.py
src/scientific_notebook_agents/safety.py
tests/conftest.py
tests/fixtures/d3/task_synthetic_mean/datasets/numbers.csv
tests/fixtures/d3/task_synthetic_mean/gold_program.py
tests/fixtures/d3/task_synthetic_mean/manifest.json
tests/fixtures/d3/task_synthetic_mean/numbers_preview.txt
tests/fixtures/d3/task_synthetic_mean/private/expected.json
tests/fixtures/d3/task_synthetic_mean/task_instruction.txt
tests/fixtures/notebooks/dependencies.ipynb
tests/support/docker_fixture.py
tests/support/evaluate_prediction_fixture.py
tests/test_backends.py
tests/test_cli_demo.py
tests/test_commit_review.py
tests/test_corpus.py
tests/test_corpus_boundaries.py
tests/test_d3_evaluation.py
tests/test_download.py
tests/test_gitignore.py
tests/test_integration_commands.py
tests/test_integration_resources.py
tests/test_manifest_isolation.py
tests/test_numeric.py
tests/test_workflow_notebooks.py
```

Other existing local artifacts excluded from the commit:

- .git/: the existing main repository, with no commit or remote.
- .local/: temporary tests, private evaluation traces and local safety-review output.
- .vscode/settings.json: existing user-specific IDE settings, left unchanged.
- data/raw/zenodo-8226725.metadata.json: small public API response.
- data/raw/zenodo-8226725.zip-manifest.json: ZIP directory only.
- data/raw/zenodo-8226725.zip-manifest-docs.json: directory and README/LICENSE text.
- data/processed/: created but empty at the previous observation.
- external/D3-Gym/: twelve audited read-only upstream files, excluded from Git.
- Host preflight, D3 command plans and corpus-readiness reports: regenerable,
  excluded host diagnostics. These exclusions do not remove the local files.
- Three root Zone.Identifier sidecars: ignored metadata, never commit candidates.

No full dataset archive, real database, Docker image or real model output was
retrieved. [Publishing instructions](PUBLISHING_CHECKLIST.md) are manual only.
