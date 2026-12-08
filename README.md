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
For the Zenodo archive and real database, follow the [data access procedure](docs/DATA_ACCESS.md).
Current scientific and operational blockers are listed in [BLOCKERS.md](docs/BLOCKERS.md).

## References

- Moussa et al. (2026), [D3-Gym](https://aclanthology.org/2026.emnlp-main.1501/).
- Samuel and Mietchen (2024), [Computational reproducibility of Jupyter notebooks from biomedical publications](https://doi.org/10.1093/gigascience/giad113), [Zenodo 8226725](https://zenodo.org/records/8226725).
- Kohler et al. (2026), [Read the Paper, Write the Code](https://aclanthology.org/2026.emnlp-main.433/).

See the [literature notes](docs/LITERATURE_NOTES.md) for source versions and
consulted sections.
