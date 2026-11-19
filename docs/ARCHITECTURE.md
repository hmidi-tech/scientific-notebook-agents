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
