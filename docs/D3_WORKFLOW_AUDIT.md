# Stage 1 hardening — 24 November 2026

The pinned upstream source accepts some malformed or contradictory flags.
The current versioned patch and local parser now require four ordered
verdict lines, three binary flags and a nonempty reason. Contradictions
fail before a task can be copied. A consistent rejection with
`valid=0` is recorded as a rejection.

Future automated experiments use an authorized programmatic API. The
interactive-only Alibaba Token Plan is excluded. The model-free request
preparation and its Linux worker are described in the
[Stage 1 runbook](NOTEBOOK_PROTOCOL.md#stage-1-programmatic-api-runbook).
The curated request envelope contains no tools or model credentials.
The direct API transport has a SYNTHETIC loopback test through the `main()`
entry point of the exact pinned filter. The adapter substitutes the filter
completion callback and strict parser in memory. It keeps the upstream
rubric, one-worker processing and filtered copy/summary behavior. Real
Stage 1 and the provider-specific launcher remain pending.

# Current readiness audit — 23 November 2026

The editable `external/D3-Gym-codex` checkout is at
`5c981359b0e1cde597e7f1142bb8ddc7ea0c3cdb`. The incoming team patch
passed a reverse-application check there. `external/D3-Gym` is a separate
read-only source snapshot. The current patch was checked against a copy of
the pinned workflow. A SYNTHETIC smoke run passed Stages 1, 3 and 4 with
four fake CLI invocations and a fixture for the Stage 2 output. The regression
suite replays those stages when the pinned commit is available in the local
`external/D3-Gym-codex` Git object store. It blocks LiteLLM and other engines,
checks the stage artifacts and requires null usage and cost receipts. Historical
Task 389 evidence is contributor-reported.
[Task 389 run record](TRACK_A2_REAL_TASK_PLAN.md)

| Stage | Input and execution | Acceptance and evidence |
|---|---|---|
| 1. Filter and preview | `filter_tasks.py` gives a CLI agent the candidate directory. It asks the agent to inspect the prepared program and its data, flag dummy data and mocks, and write raw previews. Claude is the driver default. Codex uses workspace-write from the candidate directory. | The prompt requires `dummy_data=0` and `has_mock=0`. The upstream parser trusts an explicit `valid=1` even with contradictory flags, and the script copies the accepted directory without verifying preview coverage or contents. Filter summaries include parsed flags, explanations and errors. |
| 2. Execute reference | `execute_programs.py` creates or reuses `autosdt-worker-*` Conda environments, scans imports with `pipreqs`, may install dependencies, then runs `gold_program.py` from the candidate directory. It uses a 600-second program timeout and moves recently modified top-level files by extension into `gold_results/`. This stage uses scientific code. | Upstream treats exit 0 as success and records per-task execution time and errors. Task 389 instead used the hash-bound Docker runner, checked the output inventory and independently recomputed six statistics for four columns over 150 data rows. It used `rtol=1e-10`, `atol=1e-12`, and recorded hashes for matching copies in `pred_results/`, `gold_results/` and `benchmark/eval_programs/gold_results/`. |
| 3. Judge reference outputs | `judge_results.py` loads the instruction, previews, and recursive file inventory/content from `pred_results/`. It calls `LLMEngine.respond` once per submitted nonempty task with a system rubric and user content, at temperature 0.1 and top-p 0.9 where supported. Its preview and text-result budgets are 16,000 and 64,000 characters. It attaches recognized images as `image_url` blocks, which the Codex adapter rejects. | Missing/empty results fail before inference. The rubric asks for requested files and plausible, substantive results. The parser extracts JSON and coerces `valid` via `bool(...)`, so a string such as `"false"` can pass. The team patch saves raw responses and parsed verdicts to curator logs and copies passing tasks. The verdict and confidence are model judgments; validate against an independent oracle. |
| 4. Generate evaluator | `generate_eval_scripts.py` copies each task; a planner and coder each call the selected engine using instructions, previews, output names and gold content from `benchmark/eval_programs/gold_results/`. It saves plans under `planner_coder_logs/` and writes `eval_script.py`. | An existing evaluator is skipped and counted separately. Newly generated code is checked for nonzero size. The driver exit status can be 0 with per-task failures or zero accepted tasks. Review artifact-level receipts, parse the evaluator and exercise it against independent passing, wrong, malformed and missing-output controls in isolation. The archived Task 389 check used one positive and one SYNTHETIC altered output. |

The driver starts Python stage scripts from `workflow/`. It expects
preassembled `matched_tasks/task_*`, including an instruction, a reference
program and data. Task assembly precedes these stages. Stages 1, 3 and 4
use models. Stage 2 has no LLM in the pinned driver or Task 389 runner.
There are four CLI invocations per accepted candidate that reaches
generation without an existing evaluator: filter, judge, planner and coder.

## Codex subprocess and evidence

- Before the update, the process executed a bare `codex` using the parent
  environment, passed the prompt as a positional argument, read stripped
  stdout and could propagate up to 2,000 raw diagnostic characters. Python in
  the workflow directory resolved the regular CLI (0.171.0). Its inherited
  `CODEX_HOME` did not select the experimental config. The separately installed
  0.93.0 CLI was executable. Its help supports stdin and
  `--output-last-message` and lacks `--ephemeral`.
- The general preflight uses a deliberately minimal `PATH` and reported
  `NONZERO_EXIT` for the regular Codex npm launcher. Reproducing that
  environment gave exit 127 because Node is installed through NVM. The
  curator workflow inherits the launcher's environment and resolved Node
  in the model-free version test. Run the version/help checks from the
  actual workflow shell.
- The updated `CodexCliEngine` flattens text message roles into one prompt.
  It invokes `codex exec` with an argument list, explicit Stage 1 working
  directory and sandbox, or the inherited workflow directory and read-only
  sandbox for Stages 3 and 4. It sends UTF-8 stdin, reads only the temporary
  final-message file, and returns `(text, None, None, None)`. It reports
  timeouts, nonzero exit and malformed final-message transport without raw
  subprocess output. The default timeout is 300 seconds per invocation.
  On Linux/WSL it sends `SIGTERM` to the CLI's dedicated process group on
  timeout, gives the group a 0.5-second grace period, then sends `SIGKILL`
  to remaining group members before reaping the launcher. A synthetic
  launcher regression checks that a descendant which keeps running after
  `SIGTERM` is stopped and its scheduled file write never occurs.
  Detached descendants and provider-side requests require separate controls.
  A terminal interrupt of the workflow may leave a worker running until its
  per-invocation deadline because the CLI has its own session.
- A workflow-local executable override and `CODEX_HOME` select the intended
  installation and config location. The provider and default model come
  from that configuration. This audit checked path presence and executable
  CLI flags; the config contents and authenticated Alibaba endpoint remain
  operator-confirmed prerequisites. Explicit configuration paths are resolved
  and checked for aliases into the regular Codex home. CLI session persistence
  requires an explicit executable, separate home and legacy selection.
  See the [CLI setup](../patches/d3_gym/README.md) and
  [OpenAI CLI reference](https://learn.chatgpt.com/docs/developer-commands?surface=cli).
- The adapter does not implement upstream temperature, top-p or max-token
  settings. Cost reports for Stages 3 and 4 use null for missing token counts
  and pricing. Their call counts record tracked responses, and omit failed or
  untracked invocations and internal CLI model turns. Stage 1 has per-task
  results and no token/cost receipt. A 300-second CLI timeout is not a
  provider turn or spending cap. Lazy pricing allows Codex stages to import
  and record unknown usage without LiteLLM.
- Creation stages operate on curator material. Judge and generator prompts
  include reference outputs. The CLI inherits its process environment and
  may access files readable under its runtime policy. Keep reference,
  evaluator, project history, host home and secrets outside a fresh solving
  environment's OS read boundary. Review release previews/data for leakage
  and control tool access and egress independently of the curator CLI.
  [Isolation protocol](ISOLATION_PROTOCOL.md)

---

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
