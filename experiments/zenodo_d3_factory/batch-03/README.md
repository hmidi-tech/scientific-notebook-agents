# Zenodo task factory — Batch 03

Batch 03 adds three D3-Gym matched tasks from two distinct notebooks, in two
scientific domains new to the factory (microbial physiology, structural
biology). Each reference ran twice in network-disabled Docker against the
Python standard library, matched an independent exact-rational oracle, and
rejected a SYNTHETIC perturbed negative control. Receipt:
[`production-batch-03.json`](../production-batch-03.json).

Batch 01, batch 02 and the pilot are preserved unchanged. Total available
curator candidates: **25** (3 pilot + 10 batch-01 + 9 batch-02 + 3 batch-03).

## Candidates

| Task | Notebook / repo | Domain | License basis | Rows | Values |
|---|---|---|---|---|---|
| `task_zenodo_18910_co2_ph` | flamholz/carboxecoli | Microbial physiology | MIT, author wet-lab data | 2 | 20 |
| `task_zenodo_18910_co2_od600` | flamholz/carboxecoli | Microbial physiology | MIT, author wet-lab data | 2 | 20 |
| `task_zenodo_5859_xray_resolution` | n-szulc/fingernat-supplementary | Structural biology | Apache-2.0, public PDB metadata | 1 | 10 |

6 accepted Docker runs, 50 numerical values checked, maximum absolute error
5.6e-17. Two scientifically distinct tasks (pH and OD600) come from one
notebook (18910), demonstrating multiple tasks per source. No external model
invocations contributed to this batch.

## Blocked at delivery

`task_zenodo_22606_bsp_mass_fractions` was prepared and passed two Docker
reference runs, but is **not delivered**: the Dempster-Winter body-segment
parameter table is third-party published reference data (Dempster 1955;
Winter 2009 textbook) redistributed in the CC-BY-4.0 BMC repository. The
repository's content license covers the maintainer's own material but cannot
relicense the underlying textbook table, so redistribution rights for the
third-party values are uncertain. Kept blocked per the project's separate
dataset-license rule.

## Data-rights discipline

Eligibility was produced by `scripts/zenodo_factory_rights.py`, which never
infers data rights from a code license: only Creative-Commons content
licenses auto-cover data. The two code-licensed sources here were reviewed
individually and documented in each recipe's `rights_scope`:

- carboxecoli pH/OD600: the authors' own endpoint measurements committed to
  their MIT-licensed paper repository (figure 4S2 source data).
- fingernat resolutions: public RCSB PDB structure metadata (experimental
  method and resolution), factual public-domain data redistributed in the
  Apache-2.0 repository.

## Resume or extend

```bash
# Re-verify the batch-03 references (deterministic, reuses frozen receipts):
python scripts/zenodo_task_factory.py export \
  --state data/raw/zenodo-task-factory-phase2 \
  --output experiments/zenodo_d3_factory/batch-03 \
  --id 18910 5859 --incremental

# Continue cached-only validation of additional reviewed recipes:
python scripts/zenodo_task_factory.py batch \
  --state data/raw/zenodo-task-factory-phase2 \
  --recipes experiments/zenodo_d3_factory/batch-03-recipes.json \
  --cached-only --attempts 2 --execution-seconds 30
```

## Simo's resumable D3-Gym creation

`create` is the resumable per-stage batch entry point (filter, reference,
judge, evaluator) with a file-locked budget, raw-evaluator preservation and
`--retry-failed`:

```bash
python scripts/zenodo_task_factory.py create \
  --package experiments/zenodo_d3_factory/batch-03 \
  --output experiments/runs/batch03_creation \
  --workflow "$D3_WORKFLOW" --backend claude_cli --model "$MODEL_ID" \
  --execute-models --inference-budget 16 --execution-workers 1
```

Start a blinded solver in a separate filesystem and tool boundary with only
`task_instruction.txt` and `benchmark/datasets/`; keep `gold_program.py`,
`verification/`, `evidence/` and oracles outside it. Candidate production,
D3-Gym creation and blinded solving stay in separate states.
