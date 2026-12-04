# Zenodo task factory — Batch 02

Batch 02 adds nine D3-Gym matched tasks from eight distinct notebooks. Each
reference ran twice in network-disabled Docker against the Python standard
library and matched an independent oracle computed with exact rational
arithmetic; each run also rejected a SYNTHETIC perturbed negative control.
The [batch-02 production receipt](../production-batch-02.json) records the
denominators, per-task value counts, maximum absolute errors and deferrals.

Batch 01 (ten tasks) and the three-task pilot are preserved unchanged with
their original candidate IDs. Total available curator candidates: **22**
(3 pilot + 10 batch-01 + 9 batch-02).

## Candidates

| Task | Notebook | Rows | Values | Max abs. error | Scientific relation |
|---|---|---|---|---|---|
| `task_zenodo_19519_crop_join` | CSDL 19519 | 30 | 180 | 8.9e-16 | ARCHIVED_RESULT_PROJECTION |
| `task_zenodo_19519_auto_cbc1d734d8` | CSDL 19519 | 1 | 10 | 0.0 | DERIVED_SUBTASK (template) |
| `task_zenodo_22642_elbow_forces` | OpenSim 22642 | 100 | 1200 | 1.1e-13 | ADAPTED_SOURCE_ALGORITHM |
| `task_zenodo_4253_width_tradeoffs` | 4253 | 4 | 32 | 1.0e-12 | DERIVED_SUBTASK |
| `task_zenodo_4256_climate_baselines` | 4256 | 4 | 32 | 2.8e-14 | DERIVED_SUBTASK |
| `task_zenodo_4678_figure_lines` | 4678 | 2 | 20 | 0.0 | SOURCE_ALGORITHM |
| `task_zenodo_6270_iris_neighbours` | 6270 | 3 | 24 | 1.8e-15 | ADAPTED_SOURCE_ALGORITHM |
| `task_zenodo_6277_auto_0021312da2` | 6277 | 8 | 80 | 2.3e-13 | DERIVED_SUBTASK (template) |
| `task_zenodo_6281_income_baseline` | UCI Adult / 6281 | 3 | 13 | 2.8e-17 | DERIVED_SUBTASK |

18 accepted Docker runs, 1604 numerical values checked. No external model
invocations contributed to this batch (`new_external_model_invocations: 0`).
D3-Gym model creation and blinded solving remain `NOT_RUN`.

## Synthesis provenance

Recipes carry a `synthesis` label so the three paths are never conflated:

- `AUTOMATIC_TEMPLATE` — deterministic template proposals from static
  analysis (two tasks here).
- `SESSION_ASSISTED` — reviewed standalone programs authored in the
  interactive curator session (seven tasks here).
- `UNATTENDED_MODEL` — proposals from the automated model backend
  (`scripts/zenodo_factory_synthesis.py:ModelBackend`). Zero in this
  delivered batch; the backend is integrated and demonstrated separately,
  see `docs/ZENODO_FACTORY_MEASUREMENTS.md`.

## Resume or extend

```bash
# Re-verify the exported references (deterministic, reuses frozen receipts):
python scripts/zenodo_task_factory.py export \
  --state data/raw/zenodo-task-factory-phase2 \
  --output experiments/zenodo_d3_factory/batch-02 --incremental

# Continue cached-only validation of additional reviewed recipes:
python scripts/zenodo_task_factory.py batch \
  --state data/raw/zenodo-task-factory-phase2 \
  --recipes <reviewed-recipes.json> --cached-only --attempts 2 \
  --execution-seconds 30
```

## Simo's D3-Gym creation

Batch 02 matched tasks follow the same curator package layout as batch 01.
Use the exact per-stage commands in the
[factory handoff](../README.md#simos-existing-creation-backend) with
`PACKAGE=experiments/zenodo_d3_factory/batch-02` and the approved provider
configuration. Start a blinded solver in a separate filesystem and tool
boundary with only `task_instruction.txt` and `benchmark/datasets/`; keep
`gold_program.py`, `verification/`, `evidence/` and oracles outside it.
