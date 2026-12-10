# 2025 D3-Gym curator archive intake

`scripts/d3_archive_intake.py` reads the immutable, gitignored
`data/raw/2025-d3gym-creation.zip` (or a ZIP selected with `--archive`) and feeds the existing pinned D3-Gym
creation runner in batches of 20. It never starts a solver or evaluator
controls. `check`, `report`, and a `run` without `--execute` are read-only.
For a clean-machine installation, use the [collaboration setup](D3_COLLABORATION_SETUP.md).

## Admission and identity

The archive SHA-256 is pinned to
`7f72a7bfc834bd94a27929f02f83a00426bb127b3945d281aa984d81812b7011`.
The adapter requires the inspected 2,025-task structure, safe member names,
task files, and exact byte agreement for the previous 106 accepted inputs.
Those 106 are excluded. The remaining 1,919 divide into 1,895 eligible for
this creation run and 24 blocked pending review of nonstandard code license
notices. The admitted set comprises 1,893 tasks with explicit public code and
data terms plus two additional Zenodo ledger tasks carrying
`ELIGIBLE_PENDING_REVIEW`. Missing or restrictive terms fail closed.

This is permission screening for the configured external model inference,
not final scientific acceptance, redistribution permission, or permission for
model training. The source ZIP and its attribution/provenance stay private to
the curator. The prepared task copy contains only the instruction, reference
program, required computation configuration, dataset files, and bundled input
preview. No provenance sidecar is copied into model input. The archive is not
modified.

## Stages and evidence

The adapter calls the existing `zenodo_factory_creation` runner for Filter,
Judge, and Evaluator Generation. Stage 1 and Stage 4 use the configured
`claude` CLI transport with `qwen3.7-plus`. Stage 3 uses the existing isolated
`codex_cli_chatgpt` Judge with pinned `gpt-6-sol`, strict structured verdict,
sanitized retention, and a preflight isolation probe. Stage 2 runs the gold
program twice in the pinned Python Docker image with read-only source, a
temporary output directory, no network, and resource limits. Output files
must exist and agree byte for byte on both runs. The receipt says
`REFERENCE_EXECUTED_DETERMINISTIC` and `oracle_status: NOT_AVAILABLE`:
repeatability does not establish scientific correctness. The Stage 3 model
judges the resulting reference outputs. A generated Stage 4 evaluator is not
validated by this workflow.

The pinned reference image is
`python@sha256:1aaa65a85fda306ffb8b910824d4e93bdce61e212c7e87168123ea3073b41a1a`,
the same image recorded in the 106-task reference receipts. Some local Docker
stores list that digest but fail to resolve the repository-qualified name.
The adapter then uses the local image ID only after checking that its ID,
repository digest, and `linux/amd64` platform match the pin. It never pulls
an image implicitly.

The original 106-task output and input directories are never used for writes.
New per-task state, retries, and cumulative reservations live under a separate
run directory. Failed or interrupted stages remain frozen until `--retry-failed`.
The pinned workflow revision and strict Judge patch are checked before live
execution. The Codex isolation probe, Qwen CLI presence, and pinned Docker
image/daemon check also run before the first model call. Existing stage states
are reused on resume, with reference outputs checked against their frozen
receipt.

## Concurrency and provider scope

The 20-task pilot has `PASS` at all four stages. Successful-attempt stage
durations, in seconds, were: Filter mean 50.95, median 50.35, p90 63.10,
total 1019.10; Reference mean 1.43, median 1.30, p90 1.59, total 28.55;
Judge mean 6.59, median 6.60, p90 7.03, total 131.77; Evaluator mean
59.87, median 55.05, p90 83.20, total 1197.40. The p90 uses the nearest
rank. Filter and Evaluator times come from workflow logs; Judge uses the
attempt-directory birth time and driver-log modification time, while Reference
uses the attempt-directory birth time and completion-receipt modification time. The sum of
stage work is 2376.82 seconds; the successful-attempt calendar span was
2411.36 seconds. Earlier failed attempts are excluded from those timings.

For archive intake, each Stage 4 attempt now gets its own working directory
with links to the pinned workflow code. This isolates upstream planner logs
that otherwise collide when started within the same second. Existing 106-task
runs retain their shared-workflow lock. Archive Codex Judge sessions are
serialized by a run-wide file lock; their sandbox, authentication and retained
trace behavior are unchanged. Per-task state and attempt history are protected
by a task lock; cumulative budgets and Judge cache keys have file locks.
Prepare one batch at a time. Existing prepared batches are verified and reused,
and passed stages are verified rather than executed again. Filter verdicts,
reference receipts, Judge inputs and verdicts, and both evaluator copies are
checked before reuse. A dry-run `run` reports the selection without creating
the prepared batch; the live command prepares it once before starting workers.

Across the 20 successful tasks, the traced Qwen calls occupied 1017.4 of
1019.1 Filter seconds and 1168.2 of 1197.4 Evaluator seconds. The remaining
driver time was 1.7 and 29.2 seconds, respectively (0.2% and 2.4%). These
trace intervals include Claude CLI startup and model latency, so they do not
separate CLI initialization from provider response time. A local `claude
--version` probe had a 0.01-second warm median over five launches, but is not
a model-call benchmark. Removing the trace shim or combining the evaluator's
two planner/coder calls would change the bounded, auditable workflow without
evidence of a useful speedup. Two workers instead overlap separate tasks.
With the serial Codex Judge portion at about 5.5% of successful stage work,
the idealized upper speedup is about 1.9x; allow roughly 1.6–1.9x (about
21–25 minutes for another 20 tasks) pending provider-side rate limits and
the controlled two-worker measurement.

Alibaba's Token Plan permissions restrict it to interactive coding/agent use
and exclude non-interactive batch scripts. The commands below require a
pay-as-you-go Model Studio API key authorized for automated processing;
do not use a Token Plan or Coding Plan key for the batch commands. Set the
Claude CLI auth token from that key and use the matching Anthropic-compatible
pay-as-you-go endpoint. The account's current
rate/concurrency quota and Credits balance are not recorded in these receipts.
Use two workers for the next 20-task measurement; four require a separate
successful load test and confirmed provider quota. Eight exceed the adapter's
worker limit and would approach Docker Desktop's 3.83 GiB memory allocation
if all 512 MiB reference containers overlapped.

## Operator commands

Run from the project root in the working CLI/Docker environment. The Codex
preflight can fail inside an outer filesystem sandbox; run it in the normal
terminal used for the prior creation run. These checks do not call a model:

```bash
python -m scripts.d3_archive_intake check
python -m scripts.zenodo_codex_judge
python -m scripts.d3_archive_intake run --offset 0
```

The first 20-task pilot is complete. It has 104 cumulative reservations,
including earlier failed attempts. The remaining 1,875 tasks require at most
7,500 additional CLI invocations if every stage is reached: 1,875 Filter,
1,875 Codex Judge, and 3,750 Evaluator planner/coder. Thus 7,604 is the
minimum total reservation ceiling for a no-retry full run. Provider-side
requests and Credits within a Claude CLI invocation are not measured.

After provider authorization for non-interactive batch processing, use a
controlled two-worker test on the next 20 tasks:

```bash
D3_WORKFLOW="$(pwd)/external/D3-Gym-creation/workflow"
export ANTHROPIC_BASE_URL="https://dashscope-intl.aliyuncs.com/apps/anthropic"
export ANTHROPIC_AUTH_TOKEN="$MODEL_STUDIO_PAYGO_KEY"
unset ANTHROPIC_API_KEY
python -m scripts.d3_archive_intake run --offset 20 \
  --workflow "$D3_WORKFLOW" \
  --output experiments/runs/d3_archive_2025_qwen_codex_v1 \
  --inference-budget 7604 --judge-budget 1895 --workers 2 \
  --model-timeout 240 \
  --external-inference-authorized --execute
python -m scripts.d3_archive_intake report
```

After reviewing its receipts, rate-limit responses, provider usage, and disk
space, run the later batches sequentially:

```bash
for offset in $(seq 40 20 1880); do
  python -m scripts.d3_archive_intake run --offset "$offset" \
    --workflow "$D3_WORKFLOW" \
    --output experiments/runs/d3_archive_2025_qwen_codex_v1 \
    --inference-budget 7604 --judge-budget 1895 --workers 2 \
    --model-timeout 240 \
    --external-inference-authorized --execute
done
python -m scripts.d3_archive_intake report
```

The last batch has 15 tasks. Use the same output, model, archive, and Judge
condition when resuming. Retry only after inspecting a failure, with
`--retry-failed`; additional attempts may need higher explicit cumulative
ceilings. The adapter does not automatically delete prior evidence.
Use `run --offset N --task TASK_ID` to retry one eligible task from a batch.

## Interruption audit at offset 180 (8 December 2026)

The eight completed two-worker batches at offsets 20–160 took 17.52–22.24
minutes per 20 tasks (median 19.68 minutes; latest three mean 18.47 minutes).
The first one-worker batch took 40.19 minutes. No account rate-limit response
was identified in the completed batch driver logs. Three Evaluator attempts
timed out at the 240-second driver limit, and one produced an empty evaluator;
one Codex Judge attempt recorded a provider failure. These five failed tasks
remain failed at offsets 20, 60, 80 and 160, with prior PASS stages intact.

At offset 180, two tasks had completed both Qwen evaluator calls and the
workflow but were left `STARTED` by Ctrl+C before the state write. The offline
`reconcile` action verified Filter, Reference and Judge receipts, two exit-zero
Qwen traces, the workflow completion log and the evaluator file, then froze
the raw evaluator and marked both attempts `PASS`. It did not reserve budget
or call a provider. The other 18 tasks at offset 180 remain `NOT_RUN`.
Successful artifacts verified across the attempted corpus: 182 Filter,
182 Reference, 181 Judge and 175 Evaluator before reconciliation, with no
hash mismatch. Cumulative reservations remained 750 across 569 entries after
reconciliation (182 Codex Judge reservations). The run still contains the
five earlier failed stages, and their attempt directories remain intact.

Four-worker synthetic tests exercise independent Qwen trace directories,
independent Stage 4 planner logs, serialized Codex Judge calls, and atomic
budget reservation. The pinned Claude CLI calls use
`--no-session-persistence`; Stage 4 has no CLI tools. Docker Desktop exposes
8 CPUs and 3.83 GiB of memory, with no running container at audit time. Four
reference containers have a combined 2 GiB memory cap. Host memory was 39%
free and disk had about 13 GiB available. The provider's published Singapore
limit for `qwen3.7-plus` is 15,000 RPM and 5 million TPM, subject to account
and workspace limits; a live four-worker throughput measurement remains
`NOT_RUN`. The first resumed batch should therefore be inspected for timeout
or throttling growth before continuing with four workers.

The previous 7,604-call total ceiling is short of the no-further-failure
projection for all 1,895 eligible tasks: 750 already reserved, 1,713
untouched tasks at four reservations each, and 11 further reservations to
retry the five earlier failures, totaling 7,613. A 7,650 total inference
ceiling and 1,900 Codex Judge ceiling preserve the existing ledgers and
provide bounded retry headroom. They are ceilings, not new allocations.

After setting a pay-as-you-go Model Studio key as described above, resume the
18 untouched offset-180 tasks with four workers. The two reconciled tasks are
verified and skipped. Inspect its receipts, timeouts and account usage before
running later offsets:

```bash
python -m scripts.d3_archive_intake run --offset 180 \
  --workflow "$D3_WORKFLOW" \
  --output experiments/runs/d3_archive_2025_qwen_codex_v1 \
  --inference-budget 7650 --judge-budget 1900 --workers 4 \
  --model-timeout 240 \
  --external-inference-authorized --execute
```
`--model-timeout` sets the creation runner's outer per-stage timeout in seconds
(default 120, maximum 240); the upstream Stage 1 Claude CLI call has its own
300-second timeout. A retry records the old stage in `attempt_history` and
does not repeat passed stages.

The ZIP is 358 MiB and its uncompressed members total 403 MiB. On-demand
20-task preparation avoids a full second copy before execution. Stage copies,
logs, Docker storage, and possible dependencies need additional space. Inspect
free space after the pilot and between batches. No full-run time, cost, success
rate, or evaluator quality is claimed before the run.
