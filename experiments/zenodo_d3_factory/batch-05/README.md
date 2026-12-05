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

## Provenance of the model call

Real `codex exec` (account default `gpt-6.2-sol`), one call, via
`scripts/zenodo_synthesis_codex_cli.py {prompt_file}` (the `{prompt_file}`
placeholder is required; omitting it short-circuits the adapter to an empty
response without reaching the provider). The model saw the corrected column
schema (`time`, `knee_angle_r`, `vas_int_r`) and the dependency slice; it
chose correlation and describe. The factory attached the checksum-pinned
dataset, delimiter/skip projection and independent oracle. Raw run data is
under `experiments/runs/` (gitignored).
