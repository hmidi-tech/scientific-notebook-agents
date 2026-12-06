# Batch-14 — Automated mass production V2 (generalized input adapters)

Eight genuinely new, reference- and evaluator-validated scientific tasks from
four notebooks that were previously blocked **only on file format**, not on data
rights or scientific content. They are produced by the new generalized
input-adapter layer (`scripts/zenodo_factory_adapters.py`, mission P2) driving
the existing deterministic factory unchanged.

## What made these recoverable

`experiments/runs/mass_production_05/RIGHTS_DECISIONS.md` had recorded these four
sources as "schema / format not establishable". The V2 mission reframes an
unsupported file format as a recoverable technical condition. The adapter layer
reads each real format into the *same canonical projected CSV* the independent
rational oracle and the generated gold program already consume, so the oracle,
reference runner, Stage G evaluator, deduplicator and blinded solver are reused
with no change.

| Notebook | Repo (license) | Format unlocked | Adapter |
|---|---|---|---|
| 18914 | flamholz/carboxecoli (MIT) | duplicated condition headers | `positional` |
| 18923 | flamholz/carboxecoli (MIT) | XLSX colony counts | `xlsx` |
| 19661 | basantab/NTF2Analysis (MIT) | numeric-indexed feature table | `positional` |
| 11264 | EnzoAndree/FastMLST-Concordance (MIT) | transposed benchmark matrix | `transpose` |

## Data rights (reviewed per file, not per repository)

A code license never grants data rights. Each input is author-generated
computational or experimental output in the authors' own permissively licensed
repository, matching precedent already **accepted** in the corpus:

* carboxecoli (18914 growth curves, 18923 colony counts): same
  author-generated-experiment basis as the accepted carboxecoli LC-MS tasks
  (notebook 18913, 3 accepted). Flamholz et al., eLife 2020.
* NTF2Analysis (19661 design features): same basis as the accepted NTF2
  stability task (notebook 19676). Basanta et al., PNAS 2020.
* FastMLST-Concordance (11264): the authors' own benchmark timings of software
  they wrote — author-generated tool output, not third-party data.

Per-file rights records: `experiments/runs/automated_mass_production_v2/rights_v2.json`.

## The eight tasks

* `task_zenodo_18923_v2_colony_cfu_by_condition` — describe CFU/OD/mL by growth condition (grouped)
* `task_zenodo_18923_v2_colony_cfu_by_strain` — describe CFU/OD/mL by strain (grouped)
* `task_zenodo_18914_v2_growth_od_describe` — describe a CAfree:pCCM growth-curve OD trace
* `task_zenodo_18914_v2_growth_time_od_correlation` — correlate time with growth OD
* `task_zenodo_19661_v2_design_stability_describe` — describe protease-assay stability_score
* `task_zenodo_19661_v2_total_vs_stability_correlation` — correlate Rosetta total_score with stability_score
* `task_zenodo_11264_v2_mlst_replicate_runtime_correlation` — correlate benchmark replicate runtimes (transposed)
* `task_zenodo_11264_v2_mlst_runtime_describe` — describe benchmark replicate-1 runtime (transposed)

## Evidence (measured)

* **Reference:** each task executed twice in isolated, network-disabled,
  cap-dropped Docker against an independent exact-rational oracle, with a
  rejected SYNTHETIC negative control. **8/8 REFERENCE_VALIDATED.** Receipts
  under `experiments/runs/automated_mass_production_v2/state/tasks/*/attempt_01/reference-receipt.json`.
* **Stage G:** FACTORY_DETERMINISTIC evaluator, 8 controls each. **8/8 pass.**
  Receipts: `experiments/runs/evaluator_stageG_batch-14/`.
* **Dedup:** authoritative three-level novelty check against the whole corpus.
  All 8 are unique; 0 duplicates, 0 redundant subsets. Four notebooks new to
  the corpus (32 → 36 distinct notebooks).
* **Stage H (blinded solving):** NOT_RUN in the curator session. No task is
  FINAL_ACCEPTED without independent solver evidence. The committed ledger stays
  at **103 FINAL_ACCEPTED**. Run `OPERATOR_SOLVE.sh` under operator approval.

Production report, run manifest and solver queue:
`experiments/runs/automated_mass_production_v2/`.
