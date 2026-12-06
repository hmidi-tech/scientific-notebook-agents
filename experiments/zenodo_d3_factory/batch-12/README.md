# Batch-12 — campaign 05 curator tasks (reference + evaluator validated)

11 genuinely new scientific tasks over rights-cleared, author-generated inputs
from three Zenodo notebooks. Curator-authored (`CURATOR_REVIEWED`), oracle-
checked recipes; **zero model-inference calls**. Each task is:

* REFERENCE_VALIDATED — two network-disabled, cap-dropped Docker runs against an
  independent exact-rational oracle, byte-identical reruns, with a rejected
  SYNTHETIC negative control (max abs error ~1e-16).
* EVALUATOR_VALIDATED — Stage G `FACTORY_DETERMINISTIC` evaluator, 8/8 isolated
  controls (`experiments/runs/evaluator_stageG_batch-12`).
* Stage H blinded workspace PREPARED, isolation verified, 0 model calls
  (`experiments/runs/mass_production_05/solver_stageH`).

These tasks are **not FINAL_ACCEPTED**. Acceptance needs the independent blinded
Stage H solver pass, run in a fresh session, which this curator session did not
perform. The committed 91-task acceptance ledger is unchanged.

## Tasks

| Task ID | Notebook | Repo (license) | Computation |
|---|---|---|---|
| task_zenodo_5862_mp05_pose_ligand_rmsd_describe | 5862 | n-szulc/fingeRNAt-supplementary (Apache-2.0) | describe of redocked ligand RMSD (401 poses) |
| task_zenodo_5862_mp05_tanimoto_describe | 5862 | fingeRNAt | describe of Tanimoto fingerprint similarity |
| task_zenodo_5862_mp05_rmsd_tanimoto_correlation | 5862 | fingeRNAt | Pearson r of ligand RMSD vs Tanimoto similarity (r=-0.77) |
| task_zenodo_5862_mp05_rmsd_tanimoto_regression | 5862 | fingeRNAt | OLS of Tanimoto on ligand RMSD (R²=0.59) |
| task_zenodo_5862_mp05_cosine_tversky_correlation | 5862 | fingeRNAt | Pearson r of cosine vs Tversky similarity (r=0.99) |
| task_zenodo_5862_mp05_rna_rmsd_describe | 5862 | fingeRNAt | describe of RNA RMSD across 31 submitted models |
| task_zenodo_5862_mp05_di_inf_correlation | 5862 | fingeRNAt | Pearson r of deformation index vs interaction fidelity (r=-0.80) |
| task_zenodo_19676_mp05_design_stability_describe | 19676 | basantab/NTF2Analysis (MIT) | describe of designed-protein stability score (3729 designs) |
| task_zenodo_18913_mp05_arg_f13c_describe | 18913 | flamholz/carboxecoli (MIT) | describe of arginine 13C fraction |
| task_zenodo_18913_mp05_arg_glu_correlation | 18913 | carboxecoli | Pearson r of arginine vs glutamate 13C fraction |
| task_zenodo_18913_mp05_f13c_by_condition | 18913 | carboxecoli | glutamate 13C fraction by bioreactor condition (grouped) |

Scientific domains: structural bioinformatics (RNA-ligand docking), structural
biology (de novo protein design), microbial physiology (13C metabolic labeling).

## Provenance and rights

Full per-input reasoning: `../../runs/mass_production_05/RIGHTS_DECISIONS.md`.
Each input is an author-generated computational or experimental output table in
the authors' own permissively licensed repository, verified against the pinned
LICENSE at the acquired commit. Human-subject and third-party reference inputs
in the same queue were held or blocked, not used.

## Reproduce (free, offline-safe, no quota)

```bash
# 1. Re-author + oracle-check the reviewed recipes
python experiments/runs/mass_production_05/build_recipes_mp05.py

# 2. Stage 3 reference (Docker, free)
python -m scripts.zenodo_task_factory batch \
  --state data/raw/zenodo-task-factory-phase2 \
  --recipes experiments/runs/mass_production_05/recipes_mp05.json \
  --id 5862 18913 19676 \
  --cached-only --attempts 2 --execution-seconds 30 --execution-workers 4 --retry-failed

# 3. Stage G evaluator (Docker, free)
python -m scripts.zenodo_factory_evaluator \
  --package experiments/zenodo_d3_factory/batch-12 \
  --output experiments/runs/evaluator_stageG_batch-12
```
