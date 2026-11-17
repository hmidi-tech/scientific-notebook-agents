# Scientific Notebook Agents

Research software for **EPFL CS-433 ML4Science, Project 2 (2026)**. We study
whether scientific analyses can become reproducible, independently verifiable
tasks for coding agents, and which notebook failures can be recovered without
weakening scientific correctness.

**Student contributors:** Mohamed Amine Hmidi, Mohamed Yebari, and Omar Marouane Bensaid.

**Supervisor:** Antonio Lopardo, University of Basel. The precise hosting lab is
awaiting confirmation. Submission target: **17 December 2026**.

## Research tracks

- **Track A — D3-Gym:** reproduce a small number of tasks and investigate the task
  creation workflow. Solvers receive instructions, datasets and previews only;
  reference programs, gold outputs and evaluators remain private.
- **Track B — scientific notebooks:** inspect the Samuel–Mietchen corpus, document
  funnel definitions, and evaluate historical environments, code-cell recovery
  and justified numerical tolerances on an approved sample.

**Current evidence:** 145 tests passing and 2 optional integrations skipped at the
last validation; both demonstrations are **SYNTHETIC engineering checks**. No real
D3 task, Codex-agent experiment, Zenodo database analysis or notebook recovery has
been completed. See [status](docs/STATUS.md) and the [experiment log](docs/EXPERIMENT_LOG.md).

## Safe local setup

Use Python **3.12 or later**, Git, Bash, pytest and Ruff. The observed environment is Conda
`ml26` with Python 3.12.14; versions are recorded in [environment notes](docs/ENVIRONMENT.md).
Runtime modules use the Python standard library. Existing scripts and pytest
resolve `src/` directly; no package installation is required.

From an existing checkout:

```bash
conda activate ml26
python scripts/preflight.py
python -m pytest -q
ruff check src tests scripts experiments/synthetic_solution
ruff format --check src tests scripts experiments/synthetic_solution
bash scripts/reproduce_local.sh
```

Do not create or upgrade `ml26` to follow these commands. If prerequisites are
missing, agree on an isolated project environment before installing anything.
The offline reproducer does not download data, pull images or call models.

## Demonstrations and readiness checks

```bash
python scripts/offline_demo.py --output reports/synthetic_demo.json
python scripts/d3_lifecycle_demo.py
python scripts/d3_smoke.py --dry-run --solution experiments/synthetic_solution/solution.py
python scripts/corpus_readiness.py
PYTHONPATH=src python -m scientific_notebook_agents --help
```

The first demonstration uses a handwritten CSV mean backend and a miniature
SQLite funnel **6 → 5 → 4 → 3 → 2**. Those are invented fixture counts, not corpus
measurements. It audits notebook JSON/AST without executing notebook cells.
The lifecycle demonstration runs a trusted authored solution and an independent
evaluator in separate processes, freezes outputs and simulates Docker cleanup.
It does **not** establish an OS read boundary or validate a real Docker image.

The dry-run solution is not a solution to D3 `task_1`; the smoke script never
starts a container. With the real database absent, `corpus_readiness.py` returns
**exit 2, `BLOCKED/MISSING_DATABASE`**, which is an expected diagnostic.

## Repository structure

```text
src/scientific_notebook_agents/
  agents/       backend protocol, mocks, bounded subprocess transport, Codex plan
  d3/           manifests, public export, frozen submissions, private evaluation
  corpus/       read-only SQLite, schema-bound funnels, guarded retrieval
  notebooks/    static code-cell dependency and provenance audit
  evaluation/   numeric/table comparison and verifier metrics
scripts/        preflight, demonstrations, reproducer, data and evidence tools
tests/          offline tests, authored fixtures and optional integrations
experiments/    versioned configurations and an authored synthetic solution
docs/           protocols, audits, decisions, provenance and research notes
reports/        small evidence receipts and report outline
slides/         four-slide supervisor update
data/           raw/processed data excluded from Git
external/       read-only upstream snapshot excluded from Git
```

The offline tests do not require the upstream snapshot. The upstream workflow
planner requires the audited files under `external/D3-Gym/`.

## Real experiments and limitations

Real runs require approved data and licenses, pinned images/environments, a
fresh isolated solver session, and explicit task/model/time/call/spending limits.
Freeze and hash the solution and predictions before independent evaluation.
The private evaluator is implemented and tested through simulation; the real
agent runner and its model transport remain incomplete. Docker and Claude CLI
are absent in the observed environment; Codex CLI presence is not proof of an
authorized or authenticated model run.

The implemented separate evaluation path uses D3's documented `eval` mode on
precomputed predictions. This differs from Antonio's requested `run_and_eval`
procedure and requires agreement. A zero process exit code is never a benchmark
pass; an unverified verdict format remains unscored. Real corpus SQL is not
invented: it must follow actual schema inspection and match the database/schema
hashes and a versioned definition. Antonio's funnel and published counts remain
distinct until their definitions are understood.

Read the [integration audit](docs/INTEGRATION_AUDIT.md),
[isolation protocol](docs/ISOLATION_PROTOCOL.md), [D3 audit](docs/D3_WORKFLOW_AUDIT.md),
[data access procedure](docs/DATA_ACCESS.md), and [blockers](docs/BLOCKERS.md).

## Provenance, licensing and collaboration

Record source URLs, commits, hashes, configuration, denominators and failure
categories. Missing experiments are `NOT_RUN`; unknown values are `null`.
Repository code, notebooks and datasets may have different licenses. The Zenodo
record metadata and the archive's internal code license must be distinguished.
No project redistribution license has been selected by the three authors.

Credentials, local settings, datasets, archives, checkpoints and upstream code
are excluded from Git. Never execute unknown notebooks in `ml26`, expose gold to
a solver, or publish without approval. See [data provenance](docs/DATA_PROVENANCE.md).
All project artifacts are written in English. Use `feature/<topic>` branches,
small commits and peer-reviewed pull requests into `main`; see
[contribution standards](CONTRIBUTING.md). The repository is currently local,
with no commit or remote. The [publishing checklist](docs/PUBLISHING_CHECKLIST.md)
and [explicit initial-commit list](docs/INITIAL_COMMIT_FILES.txt) are for manual
review; no publishing step has been executed.

## Scientific references

- Moussa et al. (2026), [D3-Gym](https://aclanthology.org/2026.emnlp-main.1501/);
  [upstream code](https://github.com/OSU-NLP-Group/D3-Gym).
- Samuel and Mietchen (2024), [Computational reproducibility of Jupyter notebooks
  from biomedical publications](https://academic.oup.com/gigascience/article/doi/10.1093/gigascience/giad113/7516267);
  [Zenodo record 8226725](https://zenodo.org/records/8226725).
- Kohler et al. (2026), [Read the Paper, Write the Code: Agentic Reproduction of
  Social-Science Results](https://aclanthology.org/2026.emnlp-main.433/).

Consulted sections, source versions and access limitations are recorded in
[literature notes](docs/LITERATURE_NOTES.md). Published results are not our results.
