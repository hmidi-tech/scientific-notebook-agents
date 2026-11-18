# Reproduction guide

## Required environment

Use the existing Conda environment `ml26` with Python 3.12.14. The core project
uses the Python standard library. Matplotlib is optional for figure generation.
The project-local Tectonic binary is under
`.local/final-20261118/tectonic-0.17.0/tectonic`.

## Offline engineering validation

```bash
conda activate ml26
python scripts/preflight.py
python -m pytest -q
bash scripts/reproduce_local.sh
ruff check src tests scripts
ruff format --check src tests scripts experiments/synthetic_solution
```

## Optional real integrations

Docker and the local D3/database integrations require their separate
prerequisites:

```bash
SNA_CHECK_DOCKER=1 SNA_CHECK_REAL_DB=1 python -m pytest -q
```

These checks do not authorize solver execution or real model calls.

## Recorded real receipts

- Task 95 native controls and strict policy:
  `reports/task95-20261118/native-controls-v3.json`,
  `reports/task95-20261118/scientific-review-v1.json`.
- Task 95 trusted reference:
  `reports/task95-20261118/native-compatibility-v2.json`.
- Task 290 independent real-input result:
  `reports/task95-20261118/task290-kriging-audit-v1.json`.
- Task 88 input and isoform limitation:
  `reports/task95-20261118/task88-input-review-v1.json`.
- Historical notebook audit:
  `reports/zenodo-20261118/notebook-source-audit-v2.json`,
  `reports/zenodo-20261118/cohort-audit-v4.json`.
- Final validation:
  `reports/task95-20261118/final-validation-v1.json`.

Raw datasets, gold files, private outputs, credentials and upstream image
references are intentionally excluded from this delivery package.
