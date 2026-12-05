# Scaling toward 800 — measured tranche and the real blocker (5 December 2026)

A real attempt to grow the accepted corpus beyond 26, using the existing
factory with no infrastructure rebuild. Measured in `ml26`, Docker 29.9.3,
Codex CLI 0.173.0 (`gpt-6.2-sol`). Raw run data is under
`experiments/runs/production_800/` (gitignored); this document is the
committed evidence.

## What ran, and the measured outcome

1. **Acquired the 11 CC-licensed catalog notebooks** not yet in the phase-2
   state (ids 4667, 19416, 19420, 19422, 20049, 22597, 22601, 22604, 22612,
   22619, 22665). Phase-2 sources 125 -> 136; subtask signals 304 -> 318.

2. **Automated rights extraction** over all 136 sources
   (`zenodo_factory_rights.py --fetch-data`): 11 auto-rights records from
   **6 content-licensed sources**, 38 pending data review (code-licensed,
   not auto-clearable), 20 no license.

3. **Fixed the column-schema reader** for scientific tabular formats
   (`scripts/zenodo_factory_synthesis.py`, `scripts/zenodo_factory_rights.py`):
   OpenSim `.mot`/`.frc` files (metadata block ending in `endheader`, then a
   tab-delimited table) and `.tsv` now parse to real column names, and the
   asset records the correct `delimiter` and `skip_rows` so the independent
   oracle reads the table correctly. Before the fix the model prompt showed
   garbage columns (`"UNKNOWN"`, a numeric row, a joined header). After it,
   e.g. `vas_int_r.mot` -> `['time', 'knee_angle_r', 'vas_int_r']`. 366 tests
   still pass.

4. **Attempted model synthesis — ACCOUNTING CORRECTION (6 December 2026).**
   The earlier `--model-command` was `python scripts/zenodo_synthesis_codex_cli.py`
   with **no `{prompt_file}` placeholder**. The backend substitutes that token
   with the context path; without it the adapter received zero arguments, hit
   its `len(sys.argv) < 2` guard, printed `{"recipes": []}` and exited 0
   **without ever launching `codex exec`**. So the previous "model_calls"
   were adapter subprocesses that short-circuited: **no Codex provider
   inference occurred and no synthesis tokens were spent.** The earlier claim
   that "the model made sound judgments and declined" is unsupported and is
   retracted. The sub-second timings reflected the short-circuit, not
   inference. The correct command uses the placeholder, e.g.
   `--model-command python scripts/zenodo_synthesis_codex_cli.py {prompt_file}`.

## Honest result

- Unique FINAL_ACCEPTED is **unchanged at 26**. Nothing was fabricated or
  force-counted; `reports/final-acceptance.json` still reports 26.
- The schema-reader fix is a genuine, tested improvement that will convert
  motion/force/TSV tables for any future rights-cleared corpus that contains
  tidy, groupable data. It added no accepted tasks here only because the CC
  data available tonight is matrices/time-series/headerless dumps.

## Session continuation (6 December 2026): first new accepted task

After the accounting correction above, the `{prompt_file}` placeholder was
supplied and real Codex synthesis was run on notebook 22604 (musculoskeletal
modeling, CC-BY-4.0). With the corrected `.mot` schema the model proposed two
grounded computations beyond groupby/describe: a correlation and a describe of
knee angle vs. vastus intermedius muscle moment arm. Both passed reference
validation and the 8-control deterministic evaluator. The blinded independent
solver then accepted the correlation task and rejected the describe task
(ambiguous multi-column instruction, WRONG_ANSWER):

- Unique FINAL_ACCEPTED: 26 -> 27. The new accepted task is the biomechanics
  correlation (`task_zenodo_22604_model_e0e6ccf2d5`, batch-05).
- The describe task is held at EVALUATOR_VALIDATED, not inflated.
- The acceptance ledger now auto-discovers any `batch-*` package
  (`zenodo_factory_final.py`), so new batches need no hardcoded-path edit.
- The dedup subset rule was tightened: it only collapses a task whose per-key
  oracle values are a true sub-multiset of a wider task (count within
  describe), so correlation/regression on the same columns are not merged.

Measured real inference this continuation: 1 synthesis call (2 recipes) and
3 blinded solve calls (10.3k/9.8k/16.2k tokens, 24-30 s each).

## The binding blocker, quantified

Reaching 800-1,000 is gated by **dataset rights**, not inference or compute:

- The entire auto-clearable (CC-family) corpus in the 879-record catalog is
  **46 notebooks across 4 repos, 40 of them from `demotu/BMC`**. The other
  ~833 records are code-licensed (MIT 182, BSD 112, Apache 60, GPL 74, ...)
  or unlicensed (229). Their data rights cannot be auto-cleared, and an LLM
  cannot create a license grant.
- Within the CC corpus, most inputs are not tidy summarizable tables, so even
  a perfect parser yields far fewer than 800 tasks.

## What is required to reach the target (concrete)

1. **Supervisor/human data-rights decisions** on the code-licensed corpus, or
   an explicit author-generated-in-own-repo exception applied per repository
   (the precedent used for fingeRNAt/batch-04). This is the single highest-
   leverage unblock: it opens ~600 code-licensed notebooks.
2. **An authorized Codex budget** for synthesis at scale (tonight used an
   individual subscription; thousands of calls are not authorized).
3. Continued parser coverage for additional scientific formats as new
   rights-cleared repos are admitted.

## Exact resume command (no new authorization needed for the offline parts)

    # 1. acquire more rights-cleared notebooks (once rights are decided)
    python scripts/zenodo_task_factory.py acquire \
        --state data/raw/zenodo-task-factory-phase2 --id <ids...>
    # 2. automated rights extraction with data fetch
    python scripts/zenodo_factory_rights.py \
        --state data/raw/zenodo-task-factory-phase2 \
        --output experiments/runs/production_800/rights.json --fetch-data
    # 3. synthesis (template is free; model needs quota + budget)
    python scripts/zenodo_task_factory.py synthesize \
        --state data/raw/zenodo-task-factory-phase2 \
        --rights experiments/runs/production_800/rights.json \
        --output experiments/runs/production_800/proposals.json \
        --model-synthesis --execute-models \
        --model-command python scripts/zenodo_synthesis_codex_cli.py \
        --inference-budget 20 --model-timeout 240
    # 4. reference-validate, then Stages G/H/I
    python scripts/zenodo_task_factory.py batch \
        --state data/raw/zenodo-task-factory-phase2 \
        --recipes <reviewed-or-proposed-recipes>.json --output <delivery>
    python scripts/scientific_task_pipeline.py evaluate --package <delivery> --output <run>
    python scripts/scientific_task_pipeline.py solve --package <delivery> --output <run> \
        --execute --budget <n>
    python scripts/scientific_task_pipeline.py status
