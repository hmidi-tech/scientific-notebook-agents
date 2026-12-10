# Accepted Zenodo tasks: D3-Gym creation handoff

This runbook prepares 106 `FINAL_ACCEPTED`, model-inference-eligible tasks for
the existing patched D3-Gym Claude CLI workflow. It runs only Filter, Reference,
Judge and Evaluator Generation. A generated evaluator is **not** an independently
validated evaluator. No solver is launched.

The authoritative inputs are `reports/zenodo-accepted-tasks.json` and
`reports/zenodo-runnable-queue.json`. The preparation command verifies the
original package manifest and every instruction, dataset and gold-program hash.
It excludes all six `PENDING_INSTITUTIONAL_PERMISSION` tasks. The two prepared
directories under `experiments/runs/` are curator inputs and contain gold
programs. They must never be handed to a solving agent. No oracle or evidence
receipt is copied into them; the creation runner reads trusted verification
material from the original packages.

## Offline preparation

```bash
cd /path/to/scientific-notebook-agents
python -m scripts.zenodo_accepted_inventory --check
python -m scripts.zenodo_runnable_queue --check
python -m scripts.zenodo106_creation check
python -m scripts.zenodo106_creation prepare
```

The runner checks the existing D3-Gym checkout's pinned commit and strict
Judge-parser hash before any live call. It does not install, clone or patch
D3-Gym. Set `D3_WORKFLOW` to the existing patched workflow:

```bash
D3_WORKFLOW="$(pwd)/external/D3-Gym-creation/workflow"
```

## Five-task pilot

The tasks cover MLST runtime correlation, microbial OD600 endpoints, cropland
data joining, climate-emulator bias and protein-design stability summaries.
Dry-run first by omitting `--execute` from either command. The commands below
make **up to 20 CLI model calls per model** and run isolated Stage 2 references;
execute them only after the model transport, spending and time budgets have
been approved. Confirm the provider's exact GLM model alias before launch.

```bash
PILOT=(
  task_zenodo_11264_v2_mlst_replicate_runtime_correlation
  task_zenodo_18910_co2_od600
  task_zenodo_19519_crop_join
  task_zenodo_4256_climate_baselines
  task_zenodo_19661_v2_design_stability_describe
)
TASK_FLAGS=()
for task in "${PILOT[@]}"; do TASK_FLAGS+=(--task "$task"); done

python -m scripts.zenodo106_creation run \
  --model-key qwen --model qwen3.7-plus --workflow "$D3_WORKFLOW" \
  --output experiments/runs/zenodo106_qwen_creation \
  --inference-budget 20 --workers 1 --execute \
  "${TASK_FLAGS[@]}"

python -m scripts.zenodo106_creation run \
  --model-key glm --model glm-5.3 --workflow "$D3_WORKFLOW" \
  --output experiments/runs/zenodo106_glm_creation \
  --inference-budget 20 --workers 1 --execute \
  "${TASK_FLAGS[@]}"
```

The array syntax works in Bash and zsh. Keep the same output directory for a
resumed model run; changing the model or queue requires a new output directory.

## Remaining batches

After reviewing the pilot receipts, process offsets `0 20 40 60 80 100` with
`--limit 20` and the same output directories. Offset 100 contains six tasks.
The pilot's passed stages are skipped. A ceiling of 424 reserves at most four
CLI calls per task across the entire model run. The Stage 4 upstream log writer
is serialized across workers because its filenames have one-second precision.
Use a smaller approved cumulative ceiling if appropriate.

```bash
for offset in 0 20 40 60 80 100; do
  python -m scripts.zenodo106_creation run \
    --model-key qwen --model qwen3.7-plus --workflow "$D3_WORKFLOW" \
    --output experiments/runs/zenodo106_qwen_creation \
    --offset "$offset" --limit 20 --workers 2 \
    --inference-budget 424 --execute
done
```

Repeat with `--model-key glm --model glm-5.3` and
`experiments/runs/zenodo106_glm_creation` after confirming that provider alias.
A failure does not stop other tasks. Failed or interrupted stages stay frozen
until `--retry-failed` is explicitly supplied. Each retry preserves the prior
stage receipt in `attempt_history`; passed stages are never repeated. For
retries, rerun only the failed task IDs with `--retry-failed` and a revised
explicit cumulative `--inference-budget` ceiling. The 424-call initial ceiling
can be raised up to 1000 for explicitly chosen retries.

## Reports

```bash
python -m scripts.zenodo106_creation report --model-key qwen \
  --output experiments/runs/zenodo106_qwen_creation
python -m scripts.zenodo106_creation report --model-key glm \
  --output experiments/runs/zenodo106_glm_creation
```

Each run receives `creation-report.json` and `creation-report.tsv` with all
106 task rows. The runner saves raw CLI stdout and a call-start marker for each
Filter, Judge and Evaluator Generation request in its private per-stage output.
Calls are reported as observed CLI starts and a reserved maximum; exact paid
provider calls remain unknown if an invocation is interrupted. The reports
make no evaluator-correctness claim.

## Judge comparison conditions

`--judge-mode original` is the default and calls the pinned D3-Gym Judge with
its unchanged system prompt and strict verdict parser. `relaxed` uses the
versioned `zenodo-relaxed-v1` system prompt in
`scripts/zenodo_judge_condition.py`; it retains the same user message, input
files and strict JSON parser, and additionally requires the entire response to
be one plain JSON object without prose or markup. `closed` retains the original
Judge criteria but uses a separately selected GPT or Claude model **only for
task/output validation**. Its transport sends one HTTPS
request with no automatic retry to the fixed official OpenAI or Anthropic API
endpoint. It does not read an Alibaba endpoint or key. Choose a provider/model
for which the 106 eligible tasks are authorized for external API transfer,
provide that provider's key in its normal environment variable, and pass
`--closed-data-authorized`. The runner does not inspect or print the key.
Stage 4 always uses the experiment's Qwen or GLM model. The closed model is
never asked to generate an evaluator, code or a prompt.

Closed responses are parsed in memory as one plain JSON verdict. The transport
stores only call timing, usage and status metadata; it never writes the HTTP
response body, model-authored reason, code or prompt suggestions. The D3-Gym
Judge log is reduced to a decision and a fixed reason. The separate
`validation-provenance.json` records task ID, Judge model and provider,
verdict, timestamp, reference fingerprint and `NOT_REVIEWED` status. These
records and the pinned prompt hash support a reproducible validation audit
without retaining closed-model-authored text. Existing original Qwen receipts
are not rewritten. Do not point a new closed run at an older closed cache:
the cache requires the `closed-validation-v1` sanitized format.

Every model × Judge mode needs its own output directory. Changing the Judge
configuration in a directory is an error; old receipts remain intact. The
relaxed and closed conditions require `--reference-baseline`, pointing to an
original-condition run. Before Judge inference, the runner
checks that the instruction, previews and reference outputs match every
available baseline by hash. For a closed run with tasks absent from a partial
baseline, `--allow-missing-reference-baseline` must be explicit. Those tasks
still execute Stage 2 in isolated Docker and record `NOT_AVAILABLE` with their
reference fingerprint. Existing baseline receipts must match even with this
flag. This option does not establish matched references for a three-condition
comparison; complete the original-condition baseline first for that study. The
shared closed cache accepts only a strict positive verdict with matching task,
reference input, prompt, model, provider and endpoint configuration. The first
model to validate it pays for the Judge call; the second model can reuse that
same positive verdict. Negative and malformed verdicts are never promoted.
The six `PENDING_INSTITUTIONAL_PERMISSION` tasks are excluded by the verified
106-task queue before any model call.

### Five-task comparison pilot

Use the `PILOT` and `TASK_FLAGS` arrays above. These commands leave the
historical `zenodo106_qwen_creation` run untouched. The example closed model
is `gpt-4.1` on OpenAI; confirm that exact model, endpoint access, data-transfer
authorization and budget before using `--execute`. Replace the closed model
and provider together if the approved choice is Claude on Anthropic.

```bash
D3_WORKFLOW="$(pwd)/external/D3-Gym-creation/workflow"
BASELINE=experiments/runs/zenodo106_qwen_original_v1
CLOSED_CACHE=experiments/runs/zenodo106_closed_judge_cache_v1

for spec in qwen:qwen3.7-plus glm:glm-5.3; do
  key=${spec%%:*}; model=${spec#*:}
  python -m scripts.zenodo106_creation run \
    --model-key "$key" --model "$model" --workflow "$D3_WORKFLOW" \
    --judge-mode original --output "experiments/runs/zenodo106_${key}_original_v1" \
    --inference-budget 20 --workers 1 --execute "${TASK_FLAGS[@]}"
done

for spec in qwen:qwen3.7-plus glm:glm-5.3; do
  key=${spec%%:*}; model=${spec#*:}
  python -m scripts.zenodo106_creation run \
    --model-key "$key" --model "$model" --workflow "$D3_WORKFLOW" \
    --judge-mode relaxed --reference-baseline "$BASELINE" \
    --output "experiments/runs/zenodo106_${key}_relaxed_v1" \
    --inference-budget 20 --workers 1 --execute "${TASK_FLAGS[@]}"
done

for spec in qwen:qwen3.7-plus glm:glm-5.3; do
  key=${spec%%:*}; model=${spec#*:}
  python -m scripts.zenodo106_creation run \
    --model-key "$key" --model "$model" --workflow "$D3_WORKFLOW" \
    --judge-mode closed --judge-model gpt-4.1 --judge-provider openai \
    --closed-data-authorized --judge-inference-budget 5 \
    --closed-cache "$CLOSED_CACHE" --reference-baseline "$BASELINE" \
    --output "experiments/runs/zenodo106_${key}_closed_v1" \
    --inference-budget 20 --workers 1 --execute "${TASK_FLAGS[@]}"
done
```

To inspect a plan without making calls, remove `--execute`. Each fresh pilot
directory reserves at most 20 calls. The closed provider has its own five-call
ceiling per model run; cached positive verdicts reserve no new closed call.
For full-corpus batches, use the same condition-specific output directories,
offsets `0 20 40 60 80 100`, `--limit 20`, and explicit cumulative budgets.

### ChatGPT-authenticated Codex CLI Judge (0.155.1)

The `codex_cli_chatgpt` provider pins `gpt-6-sol` and uses the local ChatGPT
login, without `OPENAI_API_KEY`. It receives the original Judge criteria and
the task/reference text on stdin. The CLI is configured with an empty temporary
workspace, a model catalog without shell tools, disabled tool features, a
filesystem deny profile, `--ephemeral`, and a JSON output schema. Only a
sanitized verdict, usage counts when present, CLI version and validation
provenance are retained. No Codex response, session transcript, generated code
or prompt suggestion is saved. The original Qwen Judge run is unchanged.

Before any model stage starts, the runner performs an offline Codex isolation
preflight. It checks the pinned CLI version, configured features, the exact
model-visible tool list, repository and credential-file read denial, workspace
write denial, and blocked loopback networking for sandboxed commands. CLI
0.155.1 reports `features.unified_exec` as enabled even when configured false,
but the restricted model catalog exposes zero tools to the model. The check
therefore requires zero model-visible tools and a passing operating-system
sandbox probe rather than treating that feature report as the boundary. The
probe passed on the host on 7 December 2026 with zero model calls. It may fail
inside another sandbox that blocks nested Seatbelt execution; run it from a
normal terminal before starting the pilot. The `codex exec` command does not
pass `--sandbox`, because that flag would override the restrictive permission
profile. A cached model entry does not establish live model access.

```bash
python -m scripts.zenodo_codex_judge

D3_WORKFLOW="$(pwd)/external/D3-Gym-creation/workflow"
BASELINE=experiments/runs/zenodo106_qwen_creation
CODEX_CACHE=experiments/runs/zenodo106_codex_cli_chatgpt_cache_v1
PILOT=(
  task_zenodo_11264_v2_mlst_replicate_runtime_correlation
  task_zenodo_18910_co2_od600
  task_zenodo_19519_crop_join
  task_zenodo_4256_climate_baselines
  task_zenodo_19661_v2_design_stability_describe
)
TASK_FLAGS=()
for task in "${PILOT[@]}"; do TASK_FLAGS+=(--task "$task"); done

python -m scripts.zenodo106_creation run \
  --model-key qwen --model qwen3.7-plus --workflow "$D3_WORKFLOW" \
  --judge-mode closed --judge-provider codex_cli_chatgpt --judge-model gpt-6-sol \
  --closed-data-authorized --reference-baseline "$BASELINE" \
  --closed-cache "$CODEX_CACHE" --judge-inference-budget 5 \
  --output experiments/runs/zenodo106_qwen_codex_cli_chatgpt_v1 \
  --inference-budget 15 --workers 1 --execute "${TASK_FLAGS[@]}"

python -m scripts.zenodo106_creation run \
  --model-key glm --model glm-5.3 --workflow "$D3_WORKFLOW" \
  --judge-mode closed --judge-provider codex_cli_chatgpt --judge-model gpt-6-sol \
  --closed-data-authorized --reference-baseline "$BASELINE" \
  --closed-cache "$CODEX_CACHE" --judge-inference-budget 5 \
  --output experiments/runs/zenodo106_glm_codex_cli_chatgpt_v1 \
  --inference-budget 15 --workers 1 --execute "${TASK_FLAGS[@]}"
```

The five tasks have PASS reference receipts in the baseline. Stage 2 uses the
existing isolated Docker reference executor. Before Stage 3, the runner checks
that each new reference input has the same task identity, candidate hash and
reference fingerprint as the baseline. The cache may reuse only a sanitized
positive verdict with matching task, reference and Judge condition. Stage 4
still uses Qwen or GLM and stops after evaluator generation. Authorization
remains restricted to the verified 106-task queue.
Run original Qwen across all 106 before a controlled three-condition comparison
so each task has a baseline. The initial per-condition maximum is 424 total calls; for a closed
condition, set `--judge-inference-budget 106` as a separate provider ceiling.

The comparison report uses the same accepted 106 task IDs in every condition,
lists per-task stages, failures, retries and available call/cost metadata, and
flags any unequal reference fingerprints:

```bash
python -m scripts.zenodo106_creation compare \
  --condition qwen original experiments/runs/zenodo106_qwen_original_v1 \
  --condition glm original experiments/runs/zenodo106_glm_original_v1 \
  --condition qwen relaxed experiments/runs/zenodo106_qwen_relaxed_v1 \
  --condition glm relaxed experiments/runs/zenodo106_glm_relaxed_v1 \
  --condition qwen closed experiments/runs/zenodo106_qwen_closed_v1 \
  --condition glm closed experiments/runs/zenodo106_glm_closed_v1 \
  --output experiments/runs/zenodo106_judge_comparison_v1
```

The comparison reports Stage 4 generation, not evaluator correctness.

### Human review of Judge disagreements

The offline review command compares a Qwen original run with a closed-Judge
run only when task and reference fingerprints match. Its report contains
decisions and hashes, no closed-model response text. `QWEN_INVALID_RESPONSE`
is reported separately from a disagreement between two valid verdicts.

```bash
python -m scripts.zenodo_closed_judge_review report \
  --original-output experiments/runs/zenodo106_qwen_creation \
  --closed-output experiments/runs/zenodo106_qwen_closed_v1
```

After inspecting the task instruction, reference outputs and Qwen receipt,
record a human decision for one task that has two disagreeing valid verdicts:

```bash
python -m scripts.zenodo_closed_judge_review record \
  --original-output experiments/runs/zenodo106_qwen_creation \
  --closed-output experiments/runs/zenodo106_qwen_closed_v1 \
  --task TASK_ID --reviewer REVIEWER_ID --status UNRESOLVED
```

The other review statuses are `QWEN_CONFIRMED` and `CLOSED_CONFIRMED`.
Review records are append-only and do not change either Judge verdict or
automatically advance a task to Stage 4.
