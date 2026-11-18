# Scientific Notebook Agents

Research software for **EPFL CS-433 ML4Science, Project 2 (2026)**. We study
whether scientific analyses can become reproducible, independently verifiable
tasks for coding agents, and which notebook failures can be recovered without
weakening scientific correctness.

**Student contributors:** Mohamed Amine Hmidi, Mohamed Yebari, and Omar Marouane Bensaid.

**Supervisor:** Antonio Lopardo, University of Basel. The precise hosting lab is
awaiting confirmation. Submission target: **17 December 2026**.

## Original research objective

The project follows Antonio Lopardo's Project 2 brief: turn openly licensed,
already-executed scientific notebooks into reproducible coding tasks, keep
reference implementations and results private, and evaluate open-weight language
models through bounded, independently verified runs.

The implemented research tracks are:

- **Track A — D3-Gym:** reproduce a small number of tasks and investigate the task
  creation workflow. Solvers receive instructions, datasets and previews only;
  reference programs, gold outputs and evaluators remain private.
- **Track B — scientific notebooks:** inspect the Samuel–Mietchen corpus, document
  funnel definitions, and evaluate historical environments, code-cell recovery
  and justified numerical tolerances on an approved sample.

**Current evidence:** task_95 has a verified local image, matching input hashes,
an independently checked 60-atom reference and 21 real native evaluator controls.
The native evaluator accepted three authored contract violations (atom identity,
connectivity and malformed PDB columns). Trusted run_and_eval and sealed eval agree
on the output hash/verdict. Tasks 88 and 290 were approved, downloaded and inspected
without starting their images. No agent/model attempt was run.

The Zenodo database recheck confirms 27,271 → 1,203 → 879 by historical flags.
An alternative 1,287 → 947 includes timeout records; the six-license 426 selection
remains exploratory. Three notebook sources were inspected at archived commits;
notebook execution/recovery remains NOT_RUN.

Start with [status](docs/STATUS.md), [blockers](docs/BLOCKERS.md),
[experiment log](docs/EXPERIMENT_LOG.md), [data provenance](docs/DATA_PROVENANCE.md),
and [contribution standards](CONTRIBUTING.md).
Additional scientific reports and team guides are included in later review
commits; they are not prerequisites for the offline quickstart.
The benchmark still needs scientific review, data rights and a gold-free solver
boundary. Earlier SYNTHETIC demonstrations and receipts remain unchanged.

## Installation and offline quickstart

Use Python **3.12 or later**. A fresh environment should install the package and
development tools through the project metadata:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev,figures,notebooks]"
python scripts/preflight.py
python -m pytest -q
ruff check src tests scripts experiments/synthetic_solution
ruff format --check src tests scripts experiments/synthetic_solution
bash scripts/reproduce_local.sh
```

The existing shared `ml26` environment remains usable; it does not need to be
upgraded. The offline reproducer does not download data, pull images or call
models. It writes fresh timestamped receipts under `reports/local-runs/`.

After editable installation, verify the package CLI:

```bash
sna --help
sna demo
```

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
starts a container. The approved local database is now available; add `--profile`
to `corpus_readiness.py` for integrity and table counts. On a checkout without the
ignored database, it returns **exit 2, `BLOCKED/MISSING_DATABASE`**.
See [data access and reproducible SQL](docs/DATA_ACCESS.md).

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
The private evaluator now has real task_95 evidence; the real agent runner and
its model transport remain incomplete. Docker is available and the task_95 evaluator is tested with trusted controls.
Claude CLI was previously absent; Codex CLI presence is not proof of an
authorized or authenticated model run.

The separate evaluation path uses `eval` on frozen predictions. A trusted
reference also passed native `run_and_eval` with an identical output hash.
This does not authorize executing an untrusted solver in the gold-bearing image. A zero process exit code is never a benchmark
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
[contribution standards](CONTRIBUTING.md). The checkout was clean at commit
97ec586 on main tracking origin/main at the start
of this session. Pilot work is uncommitted on feature/scientific-task-benchmark-pilot;
no remote changes or synchronization were performed here. The
[publishing checklist](docs/PUBLISHING_CHECKLIST.md)
and [explicit initial-commit list](docs/INITIAL_COMMIT_FILES.txt) are historical/manual
review material, not authorization for a new publishing action.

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
