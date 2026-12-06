# Batch 05 — model-synthesized non-groupby computations (6 December 2026)

Two candidates from notebook 22604 (`demotu/BMC`,
`MusculoskeletaModelingSimulation.ipynb`, CC-BY-4.0), produced by a real
unattended Codex call and gated by the independent exact-rational oracle in
network-disabled Docker. Input: `vas_int_r.mot`, an OpenSim motion file
(knee angle vs. vastus intermedius muscle moment arm, 100 rows), read with
the new `.mot` header-skip + tab-delimiter projection (`skip_rows=6`).

| Task | Computation | Reference | Evaluator (8 controls) | Blinded solve | Status |
|---|---|---|---|---|---|
| `task_zenodo_22604_model_e0e6ccf2d5` | Correlation of knee_angle_r vs vas_int_r (r≈0.944) | VALIDATED (2 Docker runs) | PASS | SOLVED, isolation verified | **FINAL_ACCEPTED** |
| `task_zenodo_22604_model_53ec7a5710` | Describe (count/mean/std/min/max) of both columns | VALIDATED (2 Docker runs) | PASS | WRONG_ANSWER (ambiguous instruction) | EVALUATOR_VALIDATED |

## Why one is accepted and one is not

The correlation task is a genuine, non-groupby scientific computation
grounded in the notebook's plotting of the angle/muscle relationship. It
passed every gate, including a fresh blinded Codex solve that produced an
independent program matching the oracle.

The describe task passed reference and evaluator controls but **failed the
blinded solve**: the instruction ("Report count, mean, std, min, max in that
order" for two columns, empty group) is ambiguous about how the two columns'
statistics are interleaved, so the independent solver produced a different
value count. This is the blinded-solver gate working as intended — the task
is held at EVALUATOR_VALIDATED, not inflated into the accepted count. It is a
candidate for an instruction-clarity fix, after which it can be re-solved.

## Instruction-ambiguity repair (6 December 2026)

The describe ambiguity is now fixed structurally and the affected evidence is
invalidated.

* Root cause: the single-column `describe` template reduces one column to five
  scalars, but the recipe named two columns (`knee_angle_r`, `vas_int_r`). The
  oracle and gold program silently used only the first column, so the
  instruction's output width was undefined for a blinded solver.
* Structural fix: `recipes.require_column_arity` now rejects a
  `describe`/`summary` recipe with other than one column (and the relational
  templates with other than two), called from `deterministic_oracle`. The
  `describe` instruction also states explicitly that the five statistics
  describe a single named column and that exactly five values are emitted per
  row. This ambiguity can no longer be synthesized.
* Invalidation: `evidence/task_zenodo_22604_model_53ec7a5710.INVALIDATED.json`
  records that the original reference/evaluator evidence no longer
  substantiates acceptance. The original candidate files are preserved as an
  audit record; the task was never FINAL_ACCEPTED.
* Fresh candidate: `task_zenodo_22604_knee_angle_describe` describes exactly
  one column (`knee_angle_r`, right knee flexion angle in degrees) with an
  unambiguous instruction and explicit output structure. It is
  REFERENCE_VALIDATED by two network-disabled Docker runs against the
  independent exact-rational oracle (10 values checked, byte-identical reruns,
  rejected SYNTHETIC negative control). Evidence:
  `evidence/task_zenodo_22604_knee_angle_describe.json`. Its blinded re-solve
  (Stage H) and evaluator (Stage G) are NOT_RUN, so it is not yet counted as
  FINAL_ACCEPTED.
* Regenerate:
  `python -m scripts.zenodo_repair_batch05_describe`
  (deterministic except the two Docker reference runs).

The correlation task `e0e6ccf2d5` is unaffected: it genuinely uses both
columns (Pearson's r) and remains FINAL_ACCEPTED.

## Provenance of the model call

Real `codex exec` (account default `gpt-6.2-sol`), one call, via
`scripts/zenodo_synthesis_codex_cli.py {prompt_file}` (the `{prompt_file}`
placeholder is required; omitting it short-circuits the adapter to an empty
response without reaching the provider). The model saw the corrected column
schema (`time`, `knee_angle_r`, `vas_int_r`) and the dependency slice; it
chose correlation and describe. The factory attached the checksum-pinned
dataset, delimiter/skip projection and independent oracle. Raw run data is
under `experiments/runs/` (gitignored).
