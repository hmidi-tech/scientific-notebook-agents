# Scientific Notebook Agents

Research software for EPFL CS-433 ML4Science, Project 2 (2026). We study how to
turn published scientific analyses into reproducible tasks with independent
checks, and how to recover notebook analyses that fail to reproduce.

**Team** Mohamed Amine Hmidi, Mohamed Yebari, Omar Marouane Bensaid

**Supervisor** Antonio Lopardo, University of Basel

## Start here

Use Python 3.12 or later. From a fresh clone, create a project environment and
install the package with the extras used by CI. For an existing `ml26`
checkout, activate it and run the checks with its existing tools.

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev,figures,notebooks]"
sna --help
sna demo
bash scripts/reproduce_local.sh
```

The reproducer runs preflight, tests, Ruff when available, and two SYNTHETIC
demonstrations. The examples use a handwritten CSV mean and a miniature SQLite
funnel, and exercise submission freezing and a separate evaluator process.
Tests and demos require no credentials, Docker runs, real datasets or model
calls. The reproducer saves fresh receipts under `reports/local-runs/`.

## Repository map

| Location | Contents |
|---|---|
| `src/scientific_notebook_agents/` | Agent and D3 lifecycle interfaces, scientific evaluators, notebook audit, read-only corpus tools and receipts |
| `scripts/` and `tests/` | Experiment entry points, offline reproducibility and synthetic fixtures |
| `benchmarks/pilot/` and `experiments/` | Task instructions, experiment configurations and archived solver code |
| `patches/d3_gym/` | Codex CLI task-creation patch and pinned upstream setup |
| `reports/`, `docs/` and `slides/` | Evidence, methodology, research reports and team materials |
| `data/raw/` and `experiments/runs/` | Ignored curator inputs and private raw run artifacts |

Read the [architecture](docs/ARCHITECTURE.md), [methodology](docs/METHODOLOGY.md),
[status](docs/STATUS.md) and [contribution guide](CONTRIBUTING.md). For the
Zenodo scientific task factory and its D3-Gym open-model handoff, see the
[Zenodo D3-Gym handoff](docs/ZENODO_D3GYM_HANDOFF.md).

## Results and limitations

- **Task 95.** Amine's independent 60-atom reference agreed with a float oracle.
  Trusted native `run_and_eval` and sealed evaluation matched on verdict and
  output hash. The native evaluator accepted three authored contract violations.
  Yebari's archived solver output matches the trusted output byte for byte.
  Evidence of a native run of Yebari's solver is unavailable. [Task 95 results](docs/TASK95_REAL_RESULTS.md)
- **Task 290.** Amine's independent quadrant cross-validation measured pooled
  RMSE of 2.129 in stored units over 493 station predictions. Yebari's archived
  solver produced two prediction grids and plots. Native scoring and comparison
  against gold remain `NOT_RUN`. [Task 290 audit](docs/ADDITIONAL_TASKS_INSPECTION.md)
- **Task 389.** Yebari adapted the D3-Gym creation workflow and reported all four
  stages. The reference CSV passed an independent numerical check. A generated
  evaluator accepted the reference and rejected one SYNTHETIC altered CSV.
  Filter and judge results are model verdicts. [Task 389 workflow](docs/TRACK_A2_REAL_TASK_PLAN.md)
- **Notebook corpus.** Amine measured archived Zenodo flags of 27,271 → 1,203 →
  879. The alternative 1,287/947 counts include timeout records. Three notebook
  sources were examined at pinned commits. [Funnel definitions](docs/FUNNEL_ANALYSIS.md)
- **Notebook 22652.** Bensaid's archived recovery pilot verified a numeric slice
  across two runs and checked both repaired animations' frame bounds. A fresh
  replay and a corpus-wide recovery estimate are `NOT_RUN`.
  [Recovery pilot](experiments/track_b_notebook_22652/README.md)

Agent benchmarking under the team's blinded protocol remains `NOT_RUN`.
Solver environments receive only instructions, datasets and previews. The
curator checkout and its history, reference code, gold and evaluators stay
outside the solver environment. Confirm source-code and dataset rights
separately. [Isolation protocol](docs/ISOLATION_PROTOCOL.md) · [Data provenance](docs/DATA_PROVENANCE.md)

## Real workflow entry points

Follow the [pinned D3-Gym setup](patches/d3_gym/README.md) for the Task 389
curator workflow. The offline suite does not require this checkout.
For the Qwen + Codex creation pipeline on another machine, follow the
[collaboration setup](docs/D3_COLLABORATION_SETUP.md).
For the Zenodo archive and real database, follow the [data access procedure](docs/DATA_ACCESS.md).
Current scientific and operational blockers are listed in [BLOCKERS.md](docs/BLOCKERS.md).

## D3-Gym creation quick start

Use Python 3.12, Docker with Linux containers, Claude Code CLI 2.1.332 for
Qwen 3.7 Plus (Filter and Evaluator), and Codex CLI 0.155.1 for the isolated
`gpt-6-sol` Judge. Stage 2 uses a pinned Docker image. The complete dependency
list, image digest, authentication setup, and macOS/Linux instructions are in
the [collaboration setup](docs/D3_COLLABORATION_SETUP.md). Run these commands
from the repository root in a clean checkout:

```bash
mkdir -p external data/raw
git init -q external/D3-Gym-creation
git -C external/D3-Gym-creation fetch --depth=1 \
  https://github.com/OSU-NLP-Group/D3-Gym.git \
  5c981359b0e1cde597e7f1142bb8ddc7ea0c3cdb
git -C external/D3-Gym-creation checkout --detach FETCH_HEAD
git -C external/D3-Gym-creation apply --check \
  ../../patches/d3_gym/creation_qwen_codex_workflow.patch
git -C external/D3-Gym-creation apply \
  ../../patches/d3_gym/creation_qwen_codex_workflow.patch
python3 -m scripts.d3_collaboration_smoke \
  --upstream external/D3-Gym-creation \
  --installed-workflow external/D3-Gym-creation/workflow
```

Obtain `2025-d3gym-creation.zip` from the authorized curator and place it at
`data/raw/2025-d3gym-creation.zip`. Keep it compressed. The expected SHA-256 is
`7f72a7bfc834bd94a27929f02f83a00426bb127b3945d281aa984d81812b7011`.
Check the archive, prepare one 20-task batch, and inspect the dry run:

```bash
python3 -m scripts.d3_archive_intake check
python3 -m scripts.d3_archive_intake prepare --offset 0
python3 -m scripts.d3_archive_intake run --offset 0 \
  --workflow external/D3-Gym-creation/workflow \
  --output experiments/runs/my_d3_creation_v1
```

After the operator configures their own provider credentials and authorizes
external inference and Docker reference execution, run the first batch with
explicit cumulative call budgets. The two authorization flags are required;
without them, `run` is a dry run:

```bash
python3 -m scripts.d3_archive_intake run --offset 0 \
  --workflow external/D3-Gym-creation/workflow \
  --output experiments/runs/my_d3_creation_v1 \
  --workers 1 --model-timeout 240 \
  --inference-budget 80 --judge-budget 20 \
  --external-inference-authorized --execute
```

Keep the same output directory to resume; inspect failures before adding
`--retry-failed`. The archive adapter excludes the 106 previously processed
tasks and tasks blocked by rights review. For a genuinely new candidate outside
this archive, use the [single-task pilot](docs/D3_NEW_TASK_PILOT.md).
Generated evaluators still require independent validation. Do not commit the
ZIP, credentials, patched external checkout, or run outputs.

## References

- Moussa et al. (2026), [D3-Gym](https://aclanthology.org/2026.emnlp-main.1501/).
- Samuel and Mietchen (2024), [Computational reproducibility of Jupyter notebooks from biomedical publications](https://doi.org/10.1093/gigascience/giad113), [Zenodo 8226725](https://zenodo.org/records/8226725).
- Kohler et al. (2026), [Read the Paper, Write the Code](https://aclanthology.org/2026.emnlp-main.433/).

See the [literature notes](docs/LITERATURE_NOTES.md) for source versions and
consulted sections.
