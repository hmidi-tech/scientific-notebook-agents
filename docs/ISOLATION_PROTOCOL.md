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

## Zenodo 22652 generated evaluator acceptance

This design is for a future curator-only run. The generated evaluator's
execution and the boundary below remain `NOT_RUN`.

1. Freeze the generated script and archived Stage 2 output by SHA-256. Review
   the script as text and check the zero-argument `eval()` interface and the
   two relative result paths statically. Require standard-library
   dependencies for this pilot. Import and execute the script inside the
   approved boundary only. Keep the oracle, fixture labels, expected
   verdicts and all other checkout files outside the boundary.
2. After approval, use a verified local digest of a minimal Python image
   with pulling disabled. The standalone Stage 2 Python image is a candidate
   for inspection. Create a fresh, non-root container for each control.
   Mount the script, small trusted runner, verified gold JSON and a single
   prediction directory read-only. Use
   `benchmark/eval_programs/gold_results/kinematics.json` and
   `pred_results/kinematics.json` inside the working directory. For the
   missing case, mount an empty prediction directory. Keep the container
   network disabled, the root filesystem read-only, all capabilities dropped,
   privilege escalation disabled and the default seccomp profile enabled.
   Exclude secrets, home, checkout, host devices and Docker socket. Audit the
   effective UID, isolation settings and mount inventory before starting.
3. Use one CPU, 128 MiB memory, no additional swap, 16 PIDs and one worker.
   Use a 15-second execution deadline and a separate bounded host watchdog.
   Cap captured stdout and stderr at 64 KiB each. The trusted runner calls
   `eval()` once and emits a structured verdict with a strict boolean and a
   bounded text reason. Exceptions, bad result shape, output overflow and
   timeout are execution failures. Require deterministic cleanup by run
   label or container ID and confirm absence even when the client is killed.
4. Use the existing scalar oracle and frozen pilot independently of the
   generated code to establish the following `SYNTHETIC` expectations.
   Retain full-precision values and the tolerance
   `abs(actual - reference) <= 1e-12 + 1e-12 * abs(reference)`.

   | Control | Construction | Expected evaluator verdict |
   | --- | --- | --- |
   | Correct | Copy the verified Stage 2 prediction bytes. The existing oracle checks all 15 scalars. | Accept |
   | Near-correct | Change the first frame's zero `time_s` to `5e-13` with every other value held fixed. | Accept |
   | Wrong | Change that zero to `2e-12`. | Reject |
   | Malformed | Use a truncated JSON document at the expected prediction path. | Reject |
   | Missing | Omit the prediction file under the otherwise valid layout. | Reject |

   Extend coverage with isolated wrong-schema, wrong-order, duplicate-key
   and nonfinite variants. All inputs are curator fixtures. The expected
   verdict and control name stay outside the container.
5. Record the image digest, container configuration, evaluator and input
   hashes, tolerance, per-control verdict and execution status, elapsed
   time, and cleanup proof. The minimum acceptance is 2/2 positive and
   3/3 negative controls with expected structured verdicts and successful
   execution and cleanup. A crash on a negative control is a failure.
   Report execution separately from the expected-verdict agreement on this
   fixed synthetic suite. It cannot establish correctness on other tasks.
