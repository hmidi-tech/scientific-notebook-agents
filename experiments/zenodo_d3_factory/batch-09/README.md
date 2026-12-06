# Zenodo task factory — Batch 09 (mass_production_03)

Continuation of `mass_production_01`/`02`. Batch 09 converts 26 distinct,
curator-reviewed scientific computations over inputs already recovered into the
phase-2 cache (by `scripts/zenodo_resolve_inputs.py`) but not yet turned into
tasks by batches 01–08. No model inference was run; recipes are
`CURATOR_REVIEWED` and each was oracle-checked before execution.

## Validation (real evidence, no weakened gate)

- **Reference:** each task ran twice in network-disabled, read-only,
  cap-dropped Docker against an independent exact-rational oracle
  (`evidence/`, `verification/`). 27 recipes executed; 26 REFERENCE_VALIDATED.
- **Oracle-fingerprint dedup:** one recipe
  (`task_zenodo_22604_mp03_knee_vas_correlation`) produced an output
  byte-identical to the already-accepted batch-05
  `task_zenodo_22604_model_e0e6ccf2d5` and was removed as a true duplicate.
- **Stage G evaluator:** all 26 pass `FACTORY_DETERMINISTIC`, 8/8 controls
  (`experiments/runs/mass_production_03/evaluator_stageG`).
- **Stage H:** all 26 blinded solver workspaces prepared, isolation verified,
  0 model calls (`experiments/runs/mass_production_03/solver_stageH`). Blinded
  Codex solving needs authorized quota — see
  `experiments/runs/mass_production_03/OPERATOR_COMMANDS.md`.

## Tasks (26) by notebook

| Notebook / repo | Domain | Computations |
|---|---|---|
| 22604 demotu/BMC `MusculoskeletaModelingSimulation` (CC-BY-4.0) | Musculoskeletal biomechanics | vastus force describe; vastus force ∫dt; BRA/BICshort describe; BIClong–BRA correlation |
| 22662 demotu/BMC `AngularVelocity3D` (CC-BY-4.0) | Classical mechanics | pendulum bob-3 Z describe; bob-2/bob-3 X correlation |
| 19673 basantab/NTF2Analysis (MIT) | Structural biology | pocket volume describe; surface-area–volume correlation + OLS; native pocket volume describe |
| 2827 avsastry/modulome-workflow (MIT) | Genomics QC | percent-assigned describe; processed–aligned reads correlation |
| 2826 avsastry/modulome-workflow (MIT) | Microbial genomics | culture growth-temperature describe |
| 6990 akanksha-r/modulome_paeru1.0 (MIT) | Genomics QC | insert-size describe |
| 20784 LAMPSYORKU/OntarioClimateDataPortal (MIT) | Climate projection | first/mid-horizon warming by RCP (grouped describe); early–late horizon OLS |
| 19519 LobellLab/csdl (MIT) | Agricultural remote sensing / climate | blue-band harmonic constant describe; EVI–GCVI harmonic correlation; July precip describe; June–August precip correlation; water-deficit–aridity correlation; precip→GDD OLS |
| 18912 flamholz/carboxecoli (MIT) | Microbial physiology | ambient-CO2 O2 ∫dt; ambient-CO2 CO2–O2 correlation |

Data rights were decided per input from real provenance (never inferred from
the code license); the de Leva / Dempster-Winter body-segment-parameter tables
stay BLOCKED (third-party published). The acceptance ledger
(`reports/final-acceptance.json`) is unchanged at 43 until Stage H runs.
