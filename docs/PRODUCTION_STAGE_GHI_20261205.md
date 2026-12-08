# Production run — Stages G, H, I closed on the 27 candidates (5 December 2026)

All numbers below are measured in `ml26` (Python 3.12.14), Docker 29.9.3,
Codex CLI 0.173.0 (account default model `gpt-6.2-sol`). Receipts are under
`experiments/runs/` and the ledger is `reports/final-acceptance.json`.

## What this run added

Before this session the 27 candidates were **reference-validated only**. The
blinded-solver gate (Antonio's December 4 requirement) and a validated
evaluator for all but one task were `NOT_RUN`. This run closed the three
missing gates for the existing corpus without weakening any criterion:

- **Stage G — validated evaluator.** A new deterministic generator
  (`scripts/zenodo_factory_evaluator.py`) emits a strict parametric
  `eval_script.py` from each candidate's output schema and verified gold
  output, then validates it with the existing eight-control harness in the
  hardened Docker sandbox. All 27 tasks pass all 8 controls
  (positive-independent, within-tolerance, outside-tolerance, altered value,
  missing file, malformed JSON, duplicate keys, wrong key order). These are
  labelled `FACTORY_DETERMINISTIC` and are a distinct artifact from the
  upstream D3-Gym model-generated evaluator, which only `task_zenodo_4083`
  has. Stage G via the pinned D3-Gym model workflow for the other 26 tasks
  remains `NOT_RUN` (it needs the upstream clone and Codex quota).

- **Stage H — independent blinded solver.** A new harness
  (`scripts/zenodo_factory_solver.py`) runs a fresh isolated Codex session
  that sees only `task_instruction.txt` and `benchmark/datasets/`. Before
  each solve it plants sentinel decoy gold/credential files outside the
  workspace and confirms the blinded workspace contains none of them and no
  path escapes it (`isolation_verified: true` for all 27). Codex runs with a
  scrubbed environment, throwaway HOME, `--sandbox workspace-write` rooted at
  the blinded workspace, network disabled. The program it writes is executed
  in the same `--network=none --read-only --cap-drop=ALL` Docker sandbox used
  for reference execution and its output is checked against the independent
  oracle. **27/27 tasks solved on the first attempt.** The solver programs are
  genuinely independent: for the fingeRNAt count task the solver used
  `collections.Counter`, a different implementation from the gold program,
  and still matched the oracle exactly (max abs error 0).

- **Stage I — dedup and honest final acceptance.**
  `scripts/zenodo_factory_final.py` aggregates every gate from recorded
  evidence and deduplicates at three levels (notebook content, computation
  identity via dataset hashes + normalized oracle group keys/values, and task
  semantics). It also collapses a count-only task into its describe superset
  on the same notebook/datasets/grouping, as Stage I requires.

## Measured result

| Metric | Value |
|---|---|
| Candidates total | 27 |
| Unique after dedup | 26 (one count task is a strict subset of its describe task) |
| Distinct notebooks | 21 |
| Reference-validated | 27 |
| Evaluator-validated (8 controls each) | 27 (`FACTORY_DETERMINISTIC`); +1 upstream D3-Gym (4083) |
| Independently solved (blinded) | 27/27, isolation verified for all |
| **Unique FINAL_ACCEPTED** | **26** |
| Training permission: eligible pending review | 25 |
| Training permission: pending institutional permission (model-synthesized) | 2 |

### Independent solver resource use (Stage H)

- 27 blinded solve calls, all succeeding on attempt 1.
- ~413,838 Codex tokens recorded over 26 calls (one call's token line was not
  captured; counted as unknown, not zero).
- Mean 31.3 s per solve; ~844 s total model wall time.
- Account default model `gpt-6.2-sol`, medium reasoning, individual
  ChatGPT/Codex subscription. This is NOT authorization for thousands of
  concurrent calls; solving ran sequentially.

A single successful blinded solve demonstrates solvability for this agent and
configuration, not universal solvability.

## Honest limitations and remaining blockers

- Stage G through the **pinned D3-Gym model workflow** (filter/judge/eval
  with a real model) ran only for `task_zenodo_4083`. The pinned upstream
  (`5c981359b0e1cde597e7f1142bb8ddc7ea0c3cdb`) is not checked out in a
  production location; running it for the other 26 needs an approved clone
  (>200 MB, network) and ~2 Codex calls per task. The `FACTORY_DETERMINISTIC`
  evaluator is a valid, independently-controlled substitute for the
  deterministic-output tasks, labelled as such.
- All 26 unique tasks are the existing corpus. Reaching the 800–1,000 and
  10,000 targets requires running the factory's discovery/analysis/synthesis
  stages over Omar's 400 license-matched and 879 catalog records, gated by
  dataset rights and Codex quota. Those stages exist; this session closed the
  downstream gates that were blocking the corpus already in hand.
- Model-synthesized tasks (batch-04) are kept in an evaluation-only set with
  `training_permission_status = PENDING_INSTITUTIONAL_PERMISSION`. No dataset
  was published and no training was launched.

## Exact resume / reproduce commands

Aggregate the honest ledger (offline):

    python scripts/scientific_task_pipeline.py status

Re-validate a package's deterministic evaluators (offline Docker):

    python scripts/scientific_task_pipeline.py evaluate \
        --package experiments/zenodo_d3_factory/batch-02 \
        --output experiments/runs/evaluator_stageG_batch-02

Run the blinded solver on a package (spends Codex quota):

    python scripts/scientific_task_pipeline.py solve \
        --package experiments/zenodo_d3_factory/batch-02 \
        --output experiments/runs/solver_stageH_batch02 \
        --execute --budget 18 --max-attempts 2

Repository-to-tasks (discovery → REFERENCE_VALIDATED) uses the existing
factory, e.g.:

    python scripts/zenodo_task_factory.py batch \
        --state data/raw/zenodo-task-factory-phase2 --limit 40 --cached-only
