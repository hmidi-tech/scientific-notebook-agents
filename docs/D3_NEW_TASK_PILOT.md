# Portable D3-Gym creation pilot on one new task

This pilot selects `task_zenodo_19673_model_1374bf77b5` from the tracked
`experiments/zenodo_d3_factory/batch-10/` package. Its ID is absent from the
2,025-task curator ZIP and from all 2,001 task IDs attempted in the two prior
creation experiments. The archive has no unattempted eligible task. The
batch-10 candidate has a `REFERENCE_VALIDATED` factory receipt, and its source
records separate MIT code and author-generated data terms with attribution.
It was synthesized by an unattended model and is a **new curator creation
candidate**, not a `FINAL_ACCEPTED` scientific task. Stage 1 and Judge can
reject it. The factory's prior reference validation is evidence about its
candidate preparation; this creation pilot still runs its own Stage 2 Docker
reference twice.

The original ZIP and both prior runs are read-only. The pilot uses the complete
portable workflow patch in the ignored checkout
`external/D3-Gym-creation/workflow` and writes only below the new ignored
run directory `experiments/runs/d3_portable_pilot_19673_v1/`. The prepared
input copy contains one instruction, one gold program, and one dataset. The
new `run-identity.json` pins the candidate, source archive, workflow patch,
models and Judge condition. No existing experiment output is reused.

## Offline commands

Run from the repository root. `check` verifies the ZIP identity, unique task
ID, source bytes and rights records, patched workflow, CLI versions, pinned
Docker image, Qwen routing, and the Codex Judge isolation probe. It makes no
model call or scientific execution. The Codex filesystem probe may need a
normal terminal outside an enclosing sandbox.

```bash
python3 -m scripts.d3_new_task_pilot check \
  --workflow external/D3-Gym-creation/workflow \
  --output experiments/runs/d3_portable_pilot_19673_v1
python3 -m scripts.d3_new_task_pilot prepare \
  --workflow external/D3-Gym-creation/workflow \
  --output experiments/runs/d3_portable_pilot_19673_v1
python3 -m scripts.d3_new_task_pilot run \
  --workflow external/D3-Gym-creation/workflow \
  --output experiments/runs/d3_portable_pilot_19673_v1
```

The last command is a dry run unless `--execute` is supplied. The offline
preflight passed on 10 December 2026 using Claude Code CLI 2.1.332, Codex CLI
0.155.1 and the pinned local `linux/amd64` image. `ANTHROPIC_AUTH_TOKEN` and
`ANTHROPIC_BASE_URL` were absent in that terminal; Qwen authentication and
provider availability remain **NOT_VERIFIED**. No Stage 1–4 run has started.

## Live command, pending explicit authorization

After configuring a pay-as-you-go Qwen endpoint authorized for automated
processing, using the correct `ANTHROPIC_AUTH_TOKEN` and
`ANTHROPIC_BASE_URL` environment variables, and confirming the local ChatGPT
Codex login, run exactly one task:

```bash
python3 -m scripts.d3_new_task_pilot run \
  --workflow external/D3-Gym-creation/workflow \
  --output experiments/runs/d3_portable_pilot_19673_v1 \
  --inference-budget 4 --judge-budget 1 \
  --model-timeout 240 --execution-seconds 40 \
  --external-inference-authorized --execute
```

The ceiling reserves one Qwen Filter call, one Codex Judge call, and two Qwen
Evaluator calls. One worker runs the task. Stage 2 uses the digest-pinned
Docker image with no network, a read-only source mount, dropped capabilities,
resource limits and two deterministic reference runs. Stage 3 retains only a
sanitized Judge decision and keeps Codex isolated. Stage 4 generates the
evaluator; independent evaluator validation is **NOT_RUN**.

After the live command, inspect each stage and verify the frozen raw evaluator
and final `eval_script.py` hashes without rerunning any stage:

```bash
python3 -m scripts.d3_new_task_pilot verify \
  --workflow external/D3-Gym-creation/workflow \
  --output experiments/runs/d3_portable_pilot_19673_v1
```

If a stage fails or is interrupted, inspect its receipt before using
`--retry-failed` with the **same** output directory. Additional attempts need
an explicitly increased cumulative budget. A Stage 4 PASS and file hashes
establish successful evaluator generation, not evaluator correctness.
