# Current execution update — 18 November 2026

The workflow source audit below is historical. Task_95 image entrypoint/evaluator are now inspected and trusted native controls executed; this does not reproduce the four-stage creation workflow. Tasks 88/290 image sources are inspected without execution.

See [verified real results](TASK95_REAL_RESULTS.md) and [current status](STATUS.md).

---

## Historical observations and earlier protocol (retained)

The text below records the state before the current execution update. Statements
about missing Docker/images or unrun task_95 controls are historical. Current
authorization comes from the user, not this manual runbook.

# D3-Gym audit — source read, not executed

Pinned source: [OSU-NLP-Group/D3-Gym](https://github.com/OSU-NLP-Group/D3-Gym/tree/5c981359b0e1cde597e7f1142bb8ddc7ea0c3cdb),
commit `5c981359b0e1cde597e7f1142bb8ddc7ea0c3cdb`, inspected 16 November 2026.
File/blob hashes and URLs are in the [receipt](sources/d3_upstream.json).
The local snapshot contains selected text files, not a complete runnable clone.

| File under workflow/ | Inputs → outputs | Dependencies / observed failure modes | Filtering and leakage |
|---|---|---|---|
| run_d3_creation_workflow.py | matched_tasks/task_* → four stage directories | Relative subprocess script paths require workflow/ as cwd; stops on nonzero exit | Does not create instructions/gold programs from raw GitHub URLs |
| filter_tasks.py | Prepared program/data → valid copies/previews | claude -p, Bedrock environment variables, 300 s timeout, text verdict | LLM dummy_data/has_mock/valid decisions are not objective proof; stage sees gold |
| execute_programs.py | Filtered tasks → successfully executed copies | Conda, pipreqs, pip, 600 s timeout; autosdt-worker-* environments | Success based on exit code; some pip failures only warn; no exhaustive output checks |
| judge_results.py | Instruction/previews/pred_results → judged-valid copies | LLMEngine.respond, possible images, CostTracker | Requires pred_results; LLM presence/plausibility judgment is not scientific annotation |
| generate_eval_scripts.py | Instruction/previews/outputs/gold → eval_script.py | Planner and coder calls; utils/ and engine dependencies | Skips existing evaluator; accepts new nonempty scripts without testing rejection of wrong solutions |
| engine/base_engine.py and engine/bedrock_engine.py | Messages/parameters → text, input_tokens, output_tokens, stop_reason | Prefix routing, otherwise Bedrock/boto3; not equivalent to Codex CLI | External calls need approval; multimodal/system-message compatibility needs testing |
| utils/cost_tracking.py and utils/file_utils.py | Tokens/files → cost tracking/truncated context | LiteLLM, token multiplication for priced models, image/text reads | Unknown None token counts unsupported; previews need review; original code excluded from solver |

The reference program and instruction exist **before** the four stages. The
paper describes AutoSDT preparation in section 2.1; see the
[literature notes](LITERATURE_NOTES.md). Request prepared matched_tasks and
provenance from Antonio rather than passing raw repositories to this driver.

Issues to investigate on a real task, without silently patching upstream:

- Stage 2 creates gold_results and may move recently modified files by extension/
  mtime; stage 3 reads pred_results; stage 4 reads
  benchmark/eval_programs/gold_results. The image README describes /task/gold_results.
  Preparation/packaging may reconcile them, but this has not been established.
- Concurrent tasks may share Conda environments despite worker assignment. Start
  with one worker. Never run these installations in ml26; an environment alone is
  not a security boundary for unknown code.
- The upstream judge uses bool(...) on valid; a nonempty string could pass. Our
  parser requires a JSON boolean without modifying upstream.
- Generation does not validate evaluator false acceptance/rejection. Our authored
  good/near-good/wrong/missing matrix does not validate a real D3 evaluator.
- Paper section 2.1 names GPT-5.2 for judging; the pinned driver defaults to Claude
  Sonnet on Bedrock. Record actual versions and the discrepancy.

Commands actually printed/exercised as plans only:

```bash
python scripts/workflow_plan.py --matched-tasks tests/fixtures/d3
python scripts/d3_smoke.py --dry-run --image hananemoussa/d3-gym:task_1 --solution experiments/synthetic_solution/solution.py
```

The first shows one SYNTHETIC task, one worker per stage, and null/NOT_RUN real
counts. The second checks local Docker and prints inspect/run_and_eval with added
limits. The authored demo solution is not a task_1 solution and must not be scored
as one.

M1 is partial: manifest/export/mock tested; real image/task/session/execution/score
NOT_RUN. Real A3 is BLOCKED by prepared tasks, engine approval, isolation and licenses.

The follow-up d3/submission.py and d3/evaluator.py implement freezing and the private
create/start/wait/logs/rm lifecycle for eval. Tests run an independent synthetic
evaluator through a simulated Docker protocol. Real agent launching and
run_and_eval remain NOT_RUN. See the [integration audit](INTEGRATION_AUDIT.md).

## Current task-specific extension — 17 November 2026

The pinned public tree was freshly inspected and has no image entrypoint or
Dockerfile. HF metadata at revision 8499689ac98882a7cac9b5ef9e93365cc37df57e
provides task-specific evaluator strings, which were read statically only.
The new [pilot audit](PILOT_EVALUATOR_AUDIT.md) documents differing stdout formats,
scientific limitations, rejected candidates and why native/separated equivalence
remains unverified. No upstream code was changed or executed. Existing json_v1
remains synthetic; no production parser was guessed from these text snippets.

## Workflow integration update — 19 November 2026

The audit above describes the pinned upstream source. Mohamed Yebari's
[Codex CLI patch](../patches/d3_gym/README.md) adds an upstream engine for
Stages 1, 3 and 4. The [Task 389 creation record](TRACK_A2_REAL_TASK_PLAN.md)
describes the isolated Stage 2 runner and the gold-results path reconciliation.
