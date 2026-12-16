# Software architecture

`sna` is the package entry point. Scripts provide experiment-specific commands
and write receipts under an explicit run directory. Reusable implementations and
offline tests live in the package and `tests/`.

| Location | Responsibility |
|---|---|
| `src/scientific_notebook_agents/agents/` | Backend protocol, deterministic mocks, bounded subprocess transport and a Codex solver command planner. Real solver launch remains gated. |
| `src/scientific_notebook_agents/d3/` | Manifest and registry validation, public-input export, submission freezing, private Docker evaluation and upstream workflow planning. |
| `src/scientific_notebook_agents/evaluation/` | Numeric and table comparison, independent PDB verification, spatial kriging primitives and verifier metrics. |
| `src/scientific_notebook_agents/corpus/` and `notebooks/` | Read-only SQLite introspection and funnel definitions, candidate selection and static notebook JSON/AST and provenance checks. |
| `src/scientific_notebook_agents/core/` and `safety.py` | Experiment receipt and configuration validation, project-path checks and file confinement. |
| `patches/d3_gym/` and `scripts/run_track_a2_task389_stage2.py` | Versioned upstream Codex creation adapter, and Task 389's isolated reference runner with an independent CSV check. |
| `benchmarks/pilot/` and `experiments/task_{95,290}/solver/` | Canonical task metadata and instructions, and archived historical submissions. |
| `reports/`, `experiments/runs/`, `data/raw/` | Reviewed receipts and report drafts in Git. Unfiltered creation logs, raw inputs and private evaluation materials stay in ignored curator storage. |

## Task creation and evaluation

1. A curator assembles matched tasks from pinned, reviewed sources. The
   [D3-Gym patch](../patches/d3_gym/README.md) routes filtering, judging and
   evaluator generation through the Codex CLI. It implements upstream's
   `LLMEngine.respond` contract in a separate checkout. The project's mock
   adapter exercises that interface offline. The task-creation model can see
   curator material and must stay within the curator workflow.
2. Task 389 used a bounded Docker reference run for Stage 2 and compared all six
   statistics across four columns before passing output to the judge and
   generator. Stages 3 and 4 consumed hash-checked copies at the paths expected
   by upstream. See the [Task 389 record](TRACK_A2_REAL_TASK_PLAN.md).
3. A benchmark attempt would start in a fresh environment with only the
   instruction, datasets and previews. The curator checkout, code history, gold,
   reference, evaluator, host home and secrets stay outside its readable scope.
4. After the solver stops, freeze and hash the submission. The private evaluator
   scores frozen predictions and stores its own receipt. Native `run_and_eval`
   executes code inside the scoring image and has been exercised here with
   Amine's trusted Task 95 reference. See the [isolation protocol](ISOLATION_PROTOCOL.md).

Keep historical submissions independent from the scientific checks. Task 95's
solver writes transformed PDB records. The independent verifier checks atom
identity, coordinates, formatting and connectivity. Task 290's solver writes
prediction grids and figures. The independent spatial code measures training-only
fits and held-out error. Both implementations are preserved so their behavior can
be compared. The archived Task 290 attempts preserve the progression from CSV
with coordinates and a header, to headerless rows, to matrix outputs.

## Task factory and the 1,064-task union

The union was produced by a queue-driven factory (see
[SCIENTIFIC_TASK_FACTORY.md](SCIENTIFIC_TASK_FACTORY.md)):

| Stage | Entry point | Notes |
|---|---|---|
| Generate | `scripts/build_*_tasks.py`, `experiments/zenodo_task_handoff/continuation_*.py`, `scripts/task_packs.py` | Template group-by generators and named-method packs (instruction and reference by one agent, oracle by another) |
| Gate | `scripts/method_overlap.py`, `scripts/verify_union_caps.py` | Rule-based family overlap gate with recorded relation reviews; 10-per-notebook and 30-per-record caps |
| Validate | `scripts/reexecute_references.py`, `scripts/tolerant_evaluator.py` | Two network-less reference executions; evaluator template (relative tolerance 1e-8, absolute 1e-9, order-sensitive lists) |
| Produce | `scripts/run_diversified_production.py` | Resumable waves, checkpoint verification, atomic state |
| Package | `scripts/build_antonio_handoff.py`, `scripts/checkpoint_handoff.sh` | Separate solver and curator archives, ledger, manifest and pattern scans |

Historical generators are kept byte-identical because their strings feed task
fingerprints. Their lint exceptions are listed in `pyproject.toml`.

## Final-report analysis layer (16 December 2026)

| Location | Responsibility |
|---|---|
| `src/scientific_notebook_agents/corpus_diversity.py` | Pure-stdlib metrics: normalized instruction hash, canonical AST and skeleton hashes, operation labels, Hill numbers, Monte Carlo rarefaction, Hurlbert expectation and Heck variance, shingle Jaccard |
| `scripts/paper_union_audit.py` | Reads the private union and ledger; writes aggregate `paper/data/union_metrics.json`, `rarefaction.csv`, `pack_gate.json`, `robustness.json` (proxy sensitivity, merges/splits, matched sources, survivorship) and `abundances.json` (family sizes only) |
| `scripts/paper_sandbox_audit.py` | Stratified random re-execution in a Docker sandbox and eleven derived evaluator controls with eligibility rules; writes `paper/data/sandbox_audit.json` |
| `scripts/paper_figures.py` | Builds `paper/figures/rarefaction.pdf`, `paper/generated/numbers.tex` and the analytical check `paper/generated/rarefaction_check.csv` from tracked aggregates only |
| `examples/quickstart.py` | SYNTHETIC end-to-end demonstration reusing the evaluator template and control generator |
| `tests/test_paper_analysis.py` | Offline tests for all of the above |

The paper's numbers are macros generated from data files, so a new result
changes the data file and regenerates the report. Numbers are never edited in
the LaTeX source.
