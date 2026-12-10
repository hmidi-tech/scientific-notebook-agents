# D3-Gym integration

Status: **NOT_RUN** on this union. Upstream commit inspected earlier:
`5c981359b0e1cde597e7f1142bb8ddc7ea0c3cdb`.

## Creation intake (curator side)

Unzip `curator-PRIVATE.zip`, then `{{UNION}}`. Each `matched_tasks/task_*` folder
holds `task_instruction.txt`, `gold_program.py`, `benchmark/datasets/` and, for
most tasks, `computation.json` next to the program.

```bash
cd D3-Gym/workflow
python run_d3_creation_workflow.py --start-from 1 --stop-at 1 \
  --input-dir <matched_tasks> --output-dir <run_dir>
```

Start with a handful of tasks and one worker. Stages 1, 3 and 4 call a model and
may incur cost. Stage 2 installs packages into Conda environments; keep it inside
a container. Check that `computation.json` is copied along with the program, and
that output paths match (`pred_results/` here, `gold_results/` upstream).

## Solving (blind side)

1. Give the solver one folder from `solver-inputs.zip` in a fresh session,
   container or user account without network access.
2. Nothing from `curator-PRIVATE.zip`, the kit, the ledger or the reports may be
   readable from that session.
3. Freeze `pred_results/`, then evaluate in a separate process:

```bash
python evaluation/matched_tasks/<task_id>/eval_script.py <frozen_pred_results>
```

`<task_id>` comes from `solver-id-map.json`. The script reads `gold_results/`
located next to it. A few tasks write a file name other than `result.json`; the
instruction states it.
