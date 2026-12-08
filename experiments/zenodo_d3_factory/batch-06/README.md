# Zenodo task factory — Batch 06 (Swiss AI tranche, scientific acceptance)

Batch 06 converts the genuinely new, reference-validated candidates from the
Swiss AI production tranche `experiments/runs/swissai_20261206T001256Z/` into
fully accepted D3-Gym tasks, after per-candidate provenance, data-rights,
relevance and distinctness review. It also repairs the stale export that had
leaked an invalidated notebook-22604 describe into a delivery package.

Model recipes were produced by `SwissAI-Research/Qwen/Qwen3.8-27B` (the
`UNATTENDED_MODEL` experimental backend). Swiss AI remains experimental; Codex
is the independent blinded solver. No new Swiss AI inference was performed in
this acceptance pass — only the already-recorded proposals were reviewed.

## Delivered candidates (2)

| Task | Notebook / repo | Domain | Computation | Data-rights basis | Values |
|---|---|---|---|---|---|
| `task_zenodo_22642_model_192c0d5c94` | demotu/BMC `Optimization.ipynb` (cell 22) | Biomechanics | Pearson correlation of `r_elbow_flex` vs `BIClong` on `f_elbowflexors.mot` | Author-exported OpenSim arm26 model tables, Duarte & Watanabe (CC BY 4.0; arm26 CC BY 3.0) | 1 |
| `task_zenodo_22642_model_af4ab3e6d9` | demotu/BMC `Optimization.ipynb` (cell 22) | Biomechanics | Pearson correlation of `r_elbow_flex` vs `BIClong` on `r_elbowflexors.mot` | Same | 1 |

Both passed, with real evidence and no weakened gate:

- **Reference (Stage pre-gate):** two network-disabled Docker runs each,
  against the independent exact-rational oracle, with a rejected SYNTHETIC
  negative control (`evidence/`, `verification/`).
- **Stage G — validated evaluator:** `FACTORY_DETERMINISTIC` `eval_script.py`
  generated from the output schema and verified gold; **8/8 controls pass** in
  the hardened Docker sandbox
  (`experiments/runs/evaluator_stageG_batch-06/`).
- **Stage H — independent blinded solver:** a fresh, scrubbed-environment
  Codex session (throwaway HOME, `--sandbox workspace-write`, network off) that
  saw only `task_instruction.txt` and `benchmark/datasets/`; sentinel-decoy
  isolation verified; the produced program was executed network-disabled,
  read-only, cap-dropped in Docker and checked against the oracle.
  **Both SOLVED on the first attempt** (account-default model, medium
  reasoning; ~15.0k and ~17.2k tokens; ~23.5 s and ~27.2 s)
  (`experiments/runs/solver_stageH_batch06/`).

The two tasks are scientifically distinct from each other (different `.mot`
file: moment-arm profile vs maximum-force profile over elbow-flexion angle;
Pearson r −0.782 vs +0.897) and from the pre-existing accepted
`task_zenodo_22642_elbow_forces` (a different, paired computation). They
survive the three-level dedup in `reports/final-acceptance.json`.

Training permission for these model-synthesized recipes is
`PENDING_INSTITUTIONAL_PERMISSION`, tracked separately from scientific
acceptance.

## Blocked at delivery — third-party published reference tables (3)

`task_zenodo_22606_model_f961a2bbe3`, `task_zenodo_22606_model_d1d9c7c099` and
`task_zenodo_22606_model_2e75a3ae19` (describe of `Mass` over
`BSP_DempsterWinter.txt`, `BSPfemale_ZdeLeva.txt`, `BSPmale_ZdeLeva.txt`) are
**reference-valid but not delivered**. Their inputs are the canonical published
body-segment-parameter tables (Dempster 1955 / Winter; de Leva 1996 adjusted
from Zatsiorsky–Seluyanov) redistributed in the CC BY 4.0 BMC repository. The
repository content license covers the maintainers' own material but cannot
relicense these third-party textbook tables. This is the same data-rights
blocker already recorded for `task_zenodo_22606_bsp_mass_fractions` in batch-03
and is applied consistently here. These three recipes also carried the same
inherited metadata errors corrected below.

## Provenance metadata correction (verified from source)

The source catalog mislabeled every demotu/BMC notebook (22604, 22606, 22642)
with `article_doi` `10.1038/s41586-019-1563-y`, which is unrelated to this
biomechanics teaching repository. Verified against the repository README at
commit `dfe65e2652874c735cd917144cfb3f20f1bdb70a`, the delivered source blocks
were corrected:

- BMC has no single companion research article, so `article_doi` is set to
  `null` rather than fabricating one.
- The repository citation DOI is recorded in `repository_doi`:
  `10.5281/zenodo.4599319` (Marcos Duarte and Renato Naville Watanabe, *Notes
  on Scientific Computing for Biomechanics and Motor Control*).
- The archived `LICENSE.txt` is CC BY 4.0 and governs the non-software content
  we redistribute (the `.mot` tables); the software code is MIT.

The correction touches only the `source` provenance block; no recipe, dataset
hash, oracle, evaluator or solver evidence changed. Each corrected source block
carries a `provenance_correction` note.

## Rejected proposals from this tranche (not delivered)

- **Six multi-column `summary` proposals** (`19416_model_5545c70995`,
  `22606_model_a36370166c`, `22606_model_fbeaf54ae1`, `22606_model_cd5db11409`,
  `22642_model_96d5824186`, `22642_model_e65feef029`): a `summary`/`describe`
  reduces exactly one measured column to a scalar; naming 4–10 columns with a
  single `mean` metric is ambiguous. The column-arity rule
  (`recipes.require_column_arity`) rejects them at preparation, so they never
  reach `REFERENCE_VALIDATED`. They are **not** mechanically split into
  one-column tasks: doing so would inflate the count with computations the
  model did not actually specify. Several also rest on the blocked BSP tables.
- **Headerless matrix** `22624_model_0935c5823f` (`data/all.frc`): the
  proposed column name is literally a row of numbers
  (`0.0000…e+00  0.0000…e+00  …`), because `all.frc` has no header row. Its
  schema cannot be established from source evidence, so it is left BLOCKED, not
  guessed. Handled only "if its schema can be established from source
  evidence" — it cannot.

## Stale-export repair (notebook 22604)

`task_zenodo_22604_model_53ec7a5710` is a two-column describe
(`knee_angle_r`, `vas_int_r`) created before the single-column arity rule
existed. Its stale `REFERENCE_VALIDATED` state had been exported into the
committed `batch-05` package despite being invalidated, and its blinded
re-solve (Stage H) actually **failed with WRONG_ANSWER** — the ambiguous
instruction is not solvable as specified. It is now:

- marked invalidated in the factory state
  (`…/tasks/task_zenodo_22604_model_53ec7a5710/INVALIDATED.json`);
- removed from the `batch-05` package (`candidates.json`, `readiness.json`,
  `matched_tasks/`, and its reusable receipt), while the
  `evidence/…_53ec7a5710.INVALIDATED.json` audit record is preserved;
- excluded from `reports/final-acceptance.json` by two independent guards
  (an export-time re-validation of column arity, and a ledger-time skip of any
  task carrying an `.INVALIDATED.json` record).

The valid correlation `task_zenodo_22604_model_e0e6ccf2d5` (CC-BY OpenSim data,
blinded-solved and evaluator-validated) stays accepted in batch-05.

## Acceptance delta

Previous ledger: 27 FINAL_ACCEPTED / 29 candidates. This pass:
**29 FINAL_ACCEPTED / 30 candidates** — exactly **+2 newly accepted tasks**
(the two 22642 correlations). Removing the invalidated 22604 describe does not
reduce the accepted count: it was never accepted (evaluator-validated only).
