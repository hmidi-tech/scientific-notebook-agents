# Scientific Notebook Agents

Research software for EPFL CS-433 Machine Learning, ML4Science Project 2 (Fall 2026).

**Team:** Mohamed Amine Hmidi, Omar Marouane Bensaid, Mohamed Yebari ·
**Supervisor:** Antonio Lopardo (University of Basel) ·
**Course mentor:** Kaustubh Shripadraj Ponkshe

**Report:** [`paper/main.pdf`](paper/main.pdf), *Scientific Notebook Agents:
Building Verifiable Tasks from Research Notebooks*.

## Summary

Scientific coding agents and open scientific language models such as
[Apertus](https://arxiv.org/abs/2509.14233) need training and evaluation tasks
whose rewards are transparent, reproducible and checkable. Expert-written
benchmarks contain only dozens of problems. We investigated how executed
research notebooks, which store the outputs their authors obtained, can be
turned into verifiable scientific tasks, and what besides quantity makes such
tasks useful: reproducibility, evaluator validity, correctness evidence,
licensing and methodological diversity.

Our contributions:

1. **Notebook investigation and recovery.** We recomputed the Samuel and
   Mietchen notebook funnel with explicit definitions and recovered further
   notebooks in pinned, network-less containers.
2. **D3-Gym extension.** We turned the D3-Gym creation workflow into a batch
   pipeline with hosted models, license screening and budget control, and
   audited what it produced. Inspecting the 1,958 created tasks showed that
   they reused a handful of programs and that many generated evaluators were
   not code.
3. **Task factory and method-level generation.** One reviewed shared
   evaluator, separate-agent oracles, per-task evidence levels and source caps
   produced a frozen 1,064-task collection with about four times as many
   program structures at an equal budget.
4. **Open, reproducible infrastructure.** A one-command real task, audit
   scripts and a curator/solver separation that keeps references away from
   solving agents.

**Collaborative outcome: [Coding4Science RLVR](https://huggingface.co/datasets/AntonioLopardo/coding4science-rl).**
Building on these methods and lessons, our supervisor ran a lab-scale pipeline
at the University of Basel and released 14,140 validated scientific RL tasks
from 6,155 permissively licensed repositories, verified by open-weight blind
reimplementation and scored by deterministic evaluators. In his experiments,
multi-turn Dr.GRPO training of Qwen3-8B on these environments improved SciCode
Sub@1 from 21.53% to 25.77% (held-out in-domain accuracy decreased slightly).
A matched baseline trained on the jupyter-agent dataset was still running at
submission, so the advantage over an alternative training corpus is not yet
established. These results are supervisor-reported and not reproduced by us.
This repository contains the student code and cannot reproduce that training.

**Why it matters for open science.** Every task carries its data, a reference
that reruns offline and a deterministic reward, so anyone can inspect what a
model was rewarded for. Such environments suit fully open models such as
Apertus, which could learn scientific reasoning and coding through
reinforcement learning with verifiable rewards; Apertus itself was not trained
or evaluated in this project.

## For graders: three demonstrations

**Setup (once, about 1 minute with network access; the environment takes about
450 MB).** Linux or macOS, Python 3.12 or later (`python3.12 --version`), Git.

```bash
git clone https://github.com/hmidi-tech/scientific-notebook-agents.git
cd scientific-notebook-agents
python3.12 -m venv .venv && source .venv/bin/activate
python -m pip install -r requirements.txt   # pinned versions
python -m pip install -e .                  # makes the project package importable
```

Run `source .venv/bin/activate` again in every new shell.

None of the demonstrations calls a model, needs an API key or a GPU, or writes
outside the repository folder. Each prints `PASS` or `FAIL` on its last line,
exits with a non-zero code on failure and writes a JSON receipt under `.local/`
(ignored by Git). Runtimes were measured on our laptop on 16 December 2026.

### A. A real scientific task (offline, under 1 s)

```bash
bash examples/real_task.sh
```

The task comes from the analysis notebook of a published polymer-chemistry
study (Aldeghi and Coley, *Chem. Sci.* 2022; repository
`coleygroup/polymer-chemprop-data`, MIT code license, CC-BY-4.0 labels). It asks
for the ten-fold macro ROC AUC and average precision of the authors' phase
classifier, with mean and standard error across folds. We prepared this task by
hand before; the script does not create it from the notebook. It checks the
task files against their hashes, builds the solver's view (instruction and
data only), runs our reference program twice, compares it with an independent
exact-arithmetic oracle and with the values the authors' notebook printed, and
tests the evaluator on the correct answer and 11 wrong or edge-case answers
(one of them the notebook's two-decimal display, which must be rejected).

Expected end of output:

```text
  roc_mean: ours 0.792022  notebook 0.79
  roc_sem: ours 0.004686  notebook 0.00
  prc_mean: ours 0.469977  notebook 0.47
  prc_sem: ours 0.006988  notebook 0.01
Receipt: .../.local/real_task/<time>/receipt.json
REAL TASK task_zenodo_4083 PASS (no model calls)
```

To score your own solution, write `pred_results/diblock_metrics.json` from the
instruction (`experiments/zenodo_d3_batch/matched_tasks/task_zenodo_4083/task_instruction.txt`)
and the dataset only, then run `bash examples/real_task.sh --prediction <dir>`.

### B. Task generation and evaluation (offline, under 1 s)

```bash
bash examples/quickstart.sh
```

This runs our pipeline on two SYNTHETIC tasks: it generates a small seeded
table, writes each task (instruction, input, reference program, metadata) in
the handoff layout, runs the reference twice, compares it with an independent
oracle and tests the evaluator. One task uses the template group-by route, the
other the named-method route (Theil-Sen slope). The data are synthetic, so this
shows the mechanics, not a scientific result. Expected end of output:

```text
quickstart_groupby_mean_discharge: repeatable=True oracle=True controls=10/10
quickstart_theil_sen_trend: repeatable=True oracle=True controls=11/11
Receipt: .../.local/quickstart/<time>/receipt.json
QUICKSTART PASS (SYNTHETIC; no model calls)
```

Without options, A and B run the reference as a `python -I` subprocess. This is
not a security boundary; it is acceptable only because both references are our
reviewed code. Add `--docker-image python:3.12-slim` (any local Python 3.12
image, never pulled automatically) to use the network-less sandbox instead.

### C. Random tasks from the frozen 1,064-task collection (archive and Docker, about 15 s)

Prerequisites: the private archive `SNA-handoff-1064-tasks-20261210.zip`
(274 MB, SHA-256
`ae4a0de28cac8d278073b9acb91b02a6d666c3b8a3140db1288605d233b0eff3`; ask the
authors, see [Data access](#data-access-for-graders)), Docker, the sandbox
image, built once with `docker build -t sna-sci:v3 -f docker/sna-sci.Dockerfile docker/`
(downloads the base image and scientific Python wheels), and about 300 MB of
free disk space for the extracted files (`rm -rf .local/handoff-cache` removes
them).

```bash
bash examples/check_random_tasks.sh --archive "/path/to/SNA-handoff-1064-tasks-20261210.zip" --seed 42 --per-family 2
```

Choose any seed; `--per-family N` draws N tasks from each of the three task
families (template group-by, named method, shared-dispatcher method). The
script verifies the archive and its 46 internal checksums, extracts only what it
needs to `.local/handoff-cache/` (first run only), selects tasks from the ledger
sorted by task ID (the same seed and size always select the same tasks), runs
each reference program twice in the sandbox (no network, read-only, unprivileged,
1 CPU, 1 GB), compares both outputs with the archived output, and tests the
shared evaluator on the archived output and up to 11 derived wrong or edge-case
answers. The first run spends a few seconds hashing the archive and
extracting it; later runs reuse the verified files. Expected end of output for
seed 42:

```text
6/6 tasks passed in 9 s.
  control positive          6/6 as expected
  ...
Receipt: .../.local/random_check/<time>-seed42-n2/receipt.json
RANDOM CHECK PASS (seed 42; no model calls)
```

This shows that the frozen tasks re-run deterministically and that the
evaluator accepts the archived answer and rejects wrong ones. It does not show
that a reference is scientifically correct, and it does not measure how well a
model solves the tasks. The reference programs run only on the grader side; a
solver would receive only `solver-inputs.zip` from the archive.

### Full checks

```bash
python -m pytest -q                  # about 20 s: 714 passed, 66 skipped (skips need private data or the pinned D3-Gym checkout)
bash scripts/reproduce_local.sh      # preflight, tests, Ruff and the demos, with receipts
python scripts/paper_figures.py      # figures and every number of the report
cd paper && latexmk -pdf main.tex    # the report (needs a TeX distribution)
```

Four provenance tests read Git metadata and fail in a ZIP download without
`.git`; the demonstrations work from a ZIP.

## Main results

| Finding | Value | Status |
|---|---|---|
| Notebooks whose archived re-execution reproduced the original results | 879 of 27,271 | historical receipt |
| Real task with the authors' ground truth (notebook 4083) | reference rounds to the notebook's printed ROC 0.79 ± 0.00 and PRC 0.47 ± 0.01 | re-run by `examples/real_task.sh` |
| D3-Gym creation runs: tasks passing all four stages | 1,958 of 2,001 attempted | historical receipt |
| … generated evaluators that are not code (model prose or tool-call text) | 528 / 1,958 (27.0%) | measured |
| … sampled generated evaluators correct on 4 controls (20 per source) | 66 / 100 (all 33 non-code files crash); 69.4% when weighted by source size | measured |
| Frozen union: tasks / programs / skeletons | 1,064 / 425 / 89 | measured |
| Expected distinct skeletons in 1,000 random tasks: creation export vs union | 20.0 vs 87.6 | measured |
| Union tasks without a correctness record | 667 / 1,064 | historical ledger |
| Factory tasks solved by a blinded proprietary agent (Codex CLI) | 116 / 117 attempted at the first attempt, 36 notebooks (selected: solving was an acceptance criterion; tasks clustered by notebook) | measured from run records |
| Lab-scale release; Qwen3-8B Dr.GRPO on SciCode Sub@1 | 14,140 tasks; 21.53% → 25.77% (held-out 62.8% → 60.8%) | supervisor-reported (dataset card) |
| Jupyter-agent matched baseline (Qwen3-8B Dr.GRPO) | training in progress; no benchmark scores | supervisor-reported, pending |
| Open-weight solver evaluation on our cohort | not run | — |

Reproducibility is not correctness: re-runs and controls show that references
and evaluators behave deterministically, not that the references are
scientifically right. Collections overlap, so their sizes must not be added.
Read [`docs/REPRODUCIBILITY.md`](docs/REPRODUCIBILITY.md) for what each status
means and [`docs/DATASHEET.md`](docs/DATASHEET.md) for sources, rights and
limitations.

## Reproducing the report

| Step | Command | Needs |
|---|---|---|
| Figures and all measured number macros | `python scripts/paper_figures.py` | tracked `paper/data/` only |
| PDF | `cd paper && latexmk -pdf main.tex` | TeX Live |
| Real task (Sec. III) | `bash examples/real_task.sh` | tracked files only |
| Creation-export audit (Table II, Fig. 2) | `python scripts/paper_creation_audit.py --creation-zip <zip> --handoff <dir> --union <dir>` | private archives |
| Generated-evaluator sample | `python scripts/paper_creation_evaluators.py --creation-zip <zip> --image sna-sci:v3` | private archive, Docker |
| Union statistics | `python scripts/paper_union_audit.py --handoff <dir> --union <dir>` | private handoff |
| Solver results (Sec. IV) | `python scripts/paper_solver_summary.py --runs <curator>/experiments/runs --output /tmp/solver.json` (default overwrites the tracked file) | curator run records |
| Union sandbox audit (60 tasks) | `bash examples/check_random_tasks.sh --archive <zip> --seed 20261216 --per-family 20` | private handoff, Docker |

**How the real task was built.** `python scripts/acquire_zenodo_d3_sources.py
--notebook 4083 --inputs` downloads the pinned public source and rebuilds the
reviewed input file (network required). We wrote the instruction and the
reference program from the notebook. `python scripts/zenodo_d3_batch.py prepare
--task task_zenodo_4083 --run .local/task4083-prepare` checks the tracked task
files against `experiments/zenodo_d3_batch/candidates.json` and lays them out in
the D3-Gym format (the run folder must be new and under `.local/`). The factory
that produced the 114 accepted tasks is described in
[`docs/SCIENTIFIC_TASK_FACTORY.md`](docs/SCIENTIFIC_TASK_FACTORY.md).

### Data access for graders

The archives contain reference programs, gold outputs and evaluators, so they
are not in Git. Authorized graders and mentors can obtain them from the team:
`SNA-handoff-1064-tasks-20261210.zip` (SHA-256
`ae4a0de28cac8d278073b9acb91b02a6d666c3b8a3140db1288605d233b0eff3`) and
`d3_creation_1958_combined.zip` (SHA-256
`2737967b4d244a24be82ab67114d9fdf7973fba416eb4c230f5ffa5b5e367dfb`). The lab-scale release is public at
<https://huggingface.co/datasets/AntonioLopardo/coding4science-rl>: as of 17
December 2026 its dataset card, environment code (Apache-2.0), sandbox and
NeMo-Gym/verl integration are online, while the task registry, training files
and dataset shards are still being uploaded. It does not replace the two
archives above for reproducing our own analyses. See
[`docs/REPRODUCIBILITY.md`](docs/REPRODUCIBILITY.md).

## Collections (do not add their sizes)

Notebook-recovery cohorts; a 2,025-task curator archive; 1,958 D3-Gym creations
derived from it; a 114-task factory ledger; Omar's 157-task curated set; the
diversified collection reported at 500, 700 and finally the frozen 1,064-task
union; and the 14,140-task lab-scale release (overlap with our collections not
established). See the report appendix and
[`docs/DATASHEET.md`](docs/DATASHEET.md).

## Known limitations

- No open-weight solver evaluation was completed; all recorded solver results
  come from a proprietary agent (Codex CLI) on tasks where solving was an
  acceptance criterion.
- The lab-scale release and the Qwen3-8B Dr.GRPO results are supervisor-reported
  on the dataset card; we did not reproduce them.
- The matched jupyter-agent training baseline had not finished at submission,
  so a dataset-specific advantage of Coding4Science RLVR is not established.
- Structural units (program bytes, skeletons, analysis labels) are proxies.
- Duplicate decisions, oracles and judges come from language-model agents; no
  domain expert reviewed the tasks
  ([`docs/AUTHOR_REVIEW_SHEET.md`](docs/AUTHOR_REVIEW_SHEET.md)).
- 667 union tasks have no per-task correctness record; 17 have an unknown
  dataset license.

## Repository map

| Location | Contents |
|---|---|
| [`paper/`](paper/) | Report source, bibliography, figures, aggregate data and generated macros |
| [`examples/`](examples/) | Real-task example (notebook 4083) and SYNTHETIC quickstart |
| [`src/scientific_notebook_agents/`](src/scientific_notebook_agents/) | Package: diversity metrics, evaluators, notebook audit, D3 lifecycle, corpus tools |
| [`scripts/`](scripts/) | Pipelines: task factory, generators, re-execution, overlap gate, handoff builders, paper analyses |
| [`experiments/`](experiments/) | Task packs, recipes, recovery studies and archived pilot material |
| [`tests/`](tests/) | Offline tests with SYNTHETIC fixtures |
| [`docs/`](docs/) | Architecture, methodology, protocols, status and history |
| [`patches/d3_gym/`](patches/d3_gym/) | Patch and pinned setup for the upstream D3-Gym creation workflow |

Start with [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md). The task factory
behind the union is described in
[`docs/SCIENTIFIC_TASK_FACTORY.md`](docs/SCIENTIFIC_TASK_FACTORY.md).

## Curator and solver separation

A solver receives only an instruction, its input files and a preview, in a fresh
isolated session with no network access. References, oracles, evaluators,
ledgers and this repository stay on the curator side; the task packs in
`experiments/zenodo_task_handoff/packs/` contain reference solutions. Treat the
whole `experiments/` tree as curator-side material: it holds reference programs,
evaluators and generators, so a public copy of this repository would expose
answers to solvers and contaminate any benchmark built from these tasks. Copying a
workspace is not an operating-system security boundary. See
[`docs/ISOLATION_PROTOCOL.md`](docs/ISOLATION_PROTOCOL.md).

## Earlier pilots and other workflows

The pilot results (Task 95 evaluator audit, Task 290 kriging, Task 389 D3-Gym
creation, notebook recovery studies and the Zenodo task factory batches) are
summarized in [`docs/STATUS.md`](docs/STATUS.md). The upstream D3-Gym creation
workflow with Qwen and Codex is documented in
[`docs/D3_COLLABORATION_SETUP.md`](docs/D3_COLLABORATION_SETUP.md) and
[`patches/d3_gym/README.md`](patches/d3_gym/README.md). It needs model
credentials and is not part of the offline checks. Open problems are listed in
[`docs/BLOCKERS.md`](docs/BLOCKERS.md).

## Data, licenses and citation

Source notebooks and datasets keep their own licenses, which are recorded per
task in `provenance.json`. Code licenses and data licenses are recorded
separately; 17 tasks have an unknown dataset license. Do not use the corpus for
training or redistribution before reviewing these terms. External tools and
data we build on include D3-Gym (Moussa et al., EMNLP 2026), the Jupyter
reproducibility dataset of Samuel and Mietchen (GigaScience 2024, Zenodo
8226725), NumPy, SciPy, pandas and Matplotlib. The full bibliography is in
[`paper/references.bib`](paper/references.bib).

No software license has been chosen for this repository yet; until the authors
add one, the default copyright of the authors applies.

To cite the report:

```bibtex
@techreport{hmidi2026notebookagents,
  title  = {Scientific Notebook Agents: Building Verifiable Tasks from
            Research Notebooks},
  author = {Hmidi, Mohamed Amine and Bensaid, Omar Marouane and Yebari, Mohamed},
  institution = {EPFL, CS-433 Machine Learning, Project 2},
  year   = {2026}
}
```

The use of AI tools in this project is described in the appendix of the report.
