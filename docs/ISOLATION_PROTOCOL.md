# Current execution update — 18 November 2026

Trusted task_95 controls have now executed under the private evaluator boundary. The original image remains gold-bearing and prohibited for untrusted solvers. A diagnostic confirmed ordinary host-home/socket paths absent, but this is not a blinded solver boundary. No real solver/model was launched.

See [verified real results](TASK95_REAL_RESULTS.md) and [current status](STATUS.md).

The Task 389 creation workflow subsequently used Codex in the curator context.
It may see private reference material. The project checkout and its history
also contain former solver files and restricted benchmark artifacts. A fresh
benchmark solver must receive only the reviewed exported inputs in a separate
read boundary. See the [creation record](TRACK_A2_REAL_TASK_PLAN.md).

---

## Historical observations and earlier protocol (retained)

The text below records the state before the current execution update. Statements
about missing Docker/images or unrun task_95 controls are historical. Current
authorization comes from the user, not this manual runbook.

# Real-experiment isolation protocol — proposed, not executed

The research preparation session has inspected evaluator code and synthetic
references. It cannot serve as a benchmark-solving session. Start a fresh session
without inherited history or session resumption.

1. Record task, source repository/commit, image/digest, separate licenses,
   model/version, date, configuration, budgets and hashes. Review instructions,
   previews and selected datasets for answer leakage.
2. `export_solver_inputs()` creates a fresh directory containing only
   `task_instruction.txt`, `datasets/` and `*_preview.txt`. Keep hash receipts and
   the private manifest outside it. Links are rejected.
3. Before a real CLI run, establish and verify an OS **read boundary**. The solver
   must not see this checkout, its parent, home, gold outputs, evaluator or original
   code. A workspace-write policy alone does not establish this blinding.
4. Use a separate solver image without gold content. Disable inherited web/MCP
   tools, external tool networking, host secrets and Docker-socket access. Approved
   model authentication must stay outside tools and scientific code. Do not mount home.
5. After approval, start with one task, one session, concurrency one and explicit
   call/turn/runtime/spending caps. The real launcher is not implemented;
   `CodexCliBackend.generate()` refuses to execute.
6. Freeze and hash the solution and predictions, then stop the solver.
   `freeze_submission()` and `evaluate_submission()` are IMPLEMENTED and
   TESTED_SYNTHETIC. The private process mounts predictions read-only and calls
   `eval`, without executing the solution inside the gold image. This differs
   from the requested `run_and_eval`; obtain Antonio's agreement. Never infer
   a verdict from exit 0. Capture logs before forced container removal; real
   nonroot compatibility and verdict contracts remain untested.
7. Record authorship, execution, judging, failures, runtime, score and reruns
   separately. Do not return gold feedback to the same solving attempt. Flag a
   contaminated attempt and exclude it from the primary analysis.

`run_bounded()` is for trusted finite diagnostics and fixture scripts. Its stream
limit applies to returned output, not to capture memory during execution.
`run_streamed()` bounds streams while reading and terminates its process group,
including descendants of an exited parent. The evaluator separately terminates
its Docker container: killing a client is insufficient.

The solver plan mounts only public inputs at `/inputs`, with a separate tmpfs
workspace. No real agent launcher or isolated model transport is available.
The local simulation executes inspected synthetic code only and does not claim
an OS read boundary.

Notebook execution requires the same disposable bounded isolation. The current
JSON/AST audit executes nothing. Extracting a cell's text does not make that cell
independent of earlier state or unavailable data.
