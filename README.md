# Scientific Notebook Agents

Research software for EPFL CS-433 Machine Learning, ML4Science Project 2 (Fall 2026).

**Team:** Mohamed Amine Hmidi, Omar Marouane Bensaid, Mohamed Yebari ·
**Supervisor:** Antonio Lopardo (University of Basel) ·
**Course mentor:** Kaustubh Shripadraj Ponkshe

**Report:** [`paper/main.pdf`](paper/main.pdf), *Scientific Notebook Agents:
Building Verifiable Tasks from Research Notebooks*.

## What this project does

Coding agents for science need tasks whose answers can be checked
automatically. Our supervisor asked us to build such tasks from openly licensed,
executed research notebooks, using the authors' stored outputs as ground truth
where possible, with the open D3-Gym pipeline and open-weight models, and to
measure how well models solve them. The project went through four steps:

1. **Track A and Track B (November).** Solve and score existing D3-Gym tasks;
   reproduce the notebook funnel of Samuel and Mietchen and recover failed
   notebooks in pinned, offline containers.
2. **D3-Gym creation (late November to early December).** Adapt the four-stage
   creation workflow (filter, reference run, judge, evaluator generation) to
   hosted models, then run it on a 2,025-task archive built from our generators.
3. **Diversification (from 10 December).** Our supervisor found the 1,958
   created tasks highly redundant. We answered with a task factory that uses
   one reviewed evaluator and method-level generation, and froze a 1,064-task
   collection.
4. **Scale-up with our supervisor.** Antonio ran the team's pipelines on lab
   infrastructure. He reported about 14,000 tasks and a small improvement after
   fine-tuning a model on them (his preliminary result; not reproduced by us).

## Main results

| Finding | Value | Status |
|---|---|---|
| Notebooks whose archived re-execution reproduced the original results | 879 of 27,271 | historical receipt |
| Python notebooks without an archived run that we ran completely, twice | 457 (603 tried of 4,524) | historical receipt |
| Real task with the authors' ground truth (notebook 4083) | reference rounds to the notebook's printed ROC 0.79 ± 0.00 and PRC 0.47 ± 0.01 | re-run by `examples/real_task.sh` |
| D3-Gym creation runs: tasks passing all four stages | 1,958 of 2,001 attempted | historical receipt |
| … reference programs / program skeletons in those 1,958 tasks | 111 / 30 (1,481 NOAA tasks use 3 programs) | measured |
| … generated evaluators that are not code (model prose or tool-call text) | 528 / 1,958 (27.0%) | measured |
| … sampled generated evaluators correct on 4 controls (20 per source) | 66 / 100 (all 33 non-code files crash); 69.4% when weighted by source size | measured |
| Frozen union: tasks / programs / skeletons | 1,064 / 425 / 89 | measured |
| Expected distinct skeletons in 1,000 random tasks: creation export vs union | 20.0 vs 87.6 | measured |
| Union sample re-run in a sandbox: identical to stored output; evaluator controls | 60 / 60; all as expected | measured |
| Union tasks without a correctness record | 667 / 1,064 | historical ledger |
| Factory tasks solved by a blinded proprietary agent (Codex CLI) | 116 / 117 attempted at the first attempt, 36 notebooks (Wilson 95% lower bound 95.3%; selected: solving was an acceptance criterion) | measured from run records |
| Collaborative scale-up; fine-tuning | about 14,000 tasks; small improvement | supervisor-reported |
| Open-weight solver evaluation | not run | — |

Reproducibility is not correctness: re-runs and controls show that references
and evaluators behave deterministically, not that the references are
scientifically right. Collections overlap, so their sizes must not be added.
Read [`docs/REPRODUCIBILITY.md`](docs/REPRODUCIBILITY.md) for what each status
means and [`docs/DATASHEET.md`](docs/DATASHEET.md) for sources, rights and
limitations.

## Quickstart (5 minutes, offline, no private data)

Requirements: Linux or macOS, Python 3.12 or later. Docker is optional; for
the sandbox mode of both examples a stock `python:3.12-slim` image suffices, and
the archive audits use the image built from `docker/sna-sci.Dockerfile`.

```bash
git clone https://github.com/hmidi-tech/scientific-notebook-agents.git
cd scientific-notebook-agents
python -m venv .venv && source .venv/bin/activate
python -m pip install -r requirements.txt && python -m pip install -e .

bash examples/real_task.sh           # one REAL task, end to end (about 2 s)
bash examples/quickstart.sh          # two SYNTHETIC tasks, end to end
python -m pytest -q                  # offline test suite (run in a git clone)
python scripts/paper_figures.py      # figures and numbers of the report
cd paper && latexmk -pdf main.tex    # the report (needs a TeX distribution)
```

Four provenance tests read Git metadata and fail in a ZIP download without
`.git`; everything else, including both examples, works from a ZIP.

### The real example: notebook 4083

`examples/real_task.sh` uses one rights-reviewed task from
[`experiments/zenodo_d3_batch/`](experiments/zenodo_d3_batch/). The source is
the analysis notebook of `coleygroup/polymer-chemprop-data` (commit `2af92df9`,
MIT code license; phase labels CC-BY-4.0; model scores reused with attribution;
Aldeghi and Coley, Chem. Sci. 2022, DOI 10.1039/D2SC02839E). The task asks for
the ten-fold macro ROC AUC and average precision of a published polymer-phase
model, with their mean and standard error. The script:

1. checks every task file against the SHA-256 in `candidates.json`;
2. copies the **solver view** (instruction and dataset only) to `solver_view/`;
3. runs the curator-side reference twice and checks that both outputs are
   identical and equal to the hash recorded in the historical receipt;
4. compares the result with an independent exact-arithmetic oracle;
5. checks that it rounds to the values the authors' notebook prints
   (`PRC = 0.47 +/- 0.01  ROC = 0.79 +/- 0.00`);
6. runs the project's evaluator on the correct output and 11 derived wrong or
   edge-case answers, plus a two-decimal answer that must be rejected.

It prints `REAL TASK task_zenodo_4083 PASS` and writes a receipt under
`.local/real_task/`. Options: `--docker-image sna-sci:v3` runs the reference in
the network-less sandbox; `--prediction DIR` scores your own
`pred_results/diblock_metrics.json`. The instruction is in
`experiments/zenodo_d3_batch/matched_tasks/task_zenodo_4083/task_instruction.txt`.
If you want to solve it yourself, read only the instruction and the dataset,
not `gold_program.py`.

**How this task was built.** It was curated, not generated by the script above.
`python scripts/acquire_zenodo_d3_sources.py --notebook 4083 --inputs`
downloads the pinned public source and rebuilds the reviewed input file
(network required). We wrote the instruction and the reference program from the
notebook, and `python scripts/zenodo_d3_batch.py prepare --task
task_zenodo_4083 --run .local/task4083-prepare` checks the tracked task files in
`experiments/zenodo_d3_batch/matched_tasks/` against `candidates.json` and lays
them out in the D3-Gym task format (the run directory must be new and under
`.local/` or `experiments/runs/`). The two commands are separate checks, not one
pipeline: `prepare` does not read the downloaded files. Automatic generation from a recipe
is shown by the synthetic quickstart below; the factory that produced the
114 accepted tasks is described in
[`docs/SCIENTIFIC_TASK_FACTORY.md`](docs/SCIENTIFIC_TASK_FACTORY.md).

### A random task from the curator archive

Authorized graders with the private handoff archive (see below) can draw and
re-check any seeded random sample of the 1,064-task union. Each sampled
reference program runs twice in the Docker sandbox, its output is compared with
the archived gold output, and the shared evaluator is tested on the correct
output and derived wrong answers:

```bash
H=<extracted SNA-handoff-1064 directory>   # extraction: docs/REPRODUCIBILITY.md
python scripts/paper_sandbox_audit.py --handoff $H --curator $H/curator \
    --image sna-sci:v3 --per-family 2 --seed 7 --output /tmp/sample.json
```

Change `--seed` and `--per-family` for another sample. Always pass `--output`,
since the default overwrites the tracked `paper/data/sandbox_audit.json`. On
16 December the command above (6 tasks, about 9 s) reproduced all 6 outputs
twice and every evaluator control gave the expected verdict. Building the image:
`docs/REPRODUCIBILITY.md`.

`examples/quickstart.sh` runs the steps of the real example on two SYNTHETIC tasks (template
group-by and named method). Without `--docker-image`, both examples use a
`python -I` subprocess, which is not a security boundary; this is acceptable
only because the references are reviewed project code. Untrusted code (model
output, solver submissions) must run in the Docker sandbox.

`bash scripts/reproduce_local.sh` runs preflight, tests, Ruff, the earlier
SYNTHETIC demos and both examples, and stores receipts under
`reports/local-runs/`.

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
| Union sandbox audit | `python scripts/paper_sandbox_audit.py --handoff <dir> --curator <dir> --image sna-sci:v3 --per-family 20 --seed 20261216` | private handoff, Docker |

The archives contain reference programs, gold outputs and evaluators, so they
are not in Git. Authorized graders and mentors can obtain them from the team:
`SNA-handoff-1064-tasks-20261210.zip` (SHA-256
`ae4a0de28cac8d278073b9acb91b02a6d666c3b8a3140db1288605d233b0eff3`) and
`d3_creation_1958_combined.zip` (SHA-256
`2737967b4d244a24be82ab67114d9fdf7973fba416eb4c230f5ffa5b5e367dfb`). The
about 14,000-task collection is held by our supervisor; we have no copy. See
[`docs/REPRODUCIBILITY.md`](docs/REPRODUCIBILITY.md).

## Collections (do not add their sizes)

Notebook-recovery cohorts; a 2,025-task curator archive; 1,958 D3-Gym creations
derived from it; a 114-task factory ledger; Omar's 157-task curated set; the
diversified collection reported at 500, 700 and finally the frozen 1,064-task
union; and about 14,000 tasks from the scale-up our supervisor ran with the
team's pipelines. See Appendix C of the report and
[`docs/DATASHEET.md`](docs/DATASHEET.md).

## Known limitations

- No open-weight solver evaluation was completed; all recorded solver results
  come from a proprietary agent (Codex CLI) on tasks where solving was an
  acceptance criterion.
- The 14,000-task collection and the fine-tuning result are supervisor-reported;
  we did not reproduce them and no training configuration or score was shared.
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
