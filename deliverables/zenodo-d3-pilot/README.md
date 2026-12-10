# D3-Gym task inputs from initially reproducible Zenodo notebooks

This package contains two real-data tasks derived from the historical set of
879 clean, output-matching Python notebooks. The directory to supply to the
D3-Gym creation workflow is `matched_tasks/`.

| Task | Source analysis | Input and expected output |
|---|---|---|
| `task_6310` | Alibi Iris trust-score example | 150 flower measurements. One trust score per requested row. |
| `task_6317` | Alibi bike-rental partial-dependence example | 731 daily records. Mean predicted rentals at six normalized temperatures. |

Each task includes `task_instruction.txt`, `gold_program.py` and two JSON
files in `benchmark/datasets/`. Each program writes a numerical JSON output
under `pred_results/`. The source code license, dataset attribution and source
commit are documented with the package. The bike task uses the provider's
daily table and a fixed temperature grid. The task outputs cover the specified
computations and omit interactive plots.

`reference-receipts.json` records isolated reference executions. The
upstream task-creation stages are `NOT_RUN`. Use the package on the curator
side of task creation. A held-out solver should receive only the task
instruction, approved datasets and previews through the project's
[isolation protocol](../../docs/ISOLATION_PROTOCOL.md).

Source contract and stage behavior are documented in the [upstream driver](https://github.com/OSU-NLP-Group/D3-Gym/blob/main/workflow/run_d3_creation_workflow.py)
and the [project workflow audit](../../docs/D3_WORKFLOW_AUDIT.md).

The upstream judge reads `pred_results/`. For the upstream evaluator
generator, mirror those reference files into
`benchmark/eval_programs/gold_results/` in the executed curator copy,
following the [Task 389 example](../../docs/TRACK_A2_REAL_TASK_PLAN.md).
