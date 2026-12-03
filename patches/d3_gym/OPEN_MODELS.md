# D3-Gym open-model CLI integration

The reproducible source is `open_model_workflow.patch`, applied to upstream
[D3-Gym](https://github.com/OSU-NLP-Group/D3-Gym) commit
`5c981359b0e1cde597e7f1142bb8ddc7ea0c3cdb`. The upstream checkout stays
ignored under `external/`; no datasets, gold outputs, credentials, or run logs
are included. `UPSTREAM_LICENSE` retains the upstream MIT notice. The earlier
`codex_cli_workflow.patch` is retained for history. These patches are
alternatives; do not apply both.

## Setup

From the project root, with Git and the desired CLI installed:

```bash
bash scripts/setup_d3_gym_integration.sh
```

The script checks out the pinned commit and applies the patch to a **new**
`external/D3-Gym` directory. It refuses an existing destination, including
the current working checkout. Use `--destination /path/to/new/D3-Gym` for
another location. `--source /path/to/local/D3-Gym` permits an offline clone.
The upstream workflow imports its own Python dependencies; review and install
them only in an approved isolated environment.

## Alibaba-hosted models

Configure Claude Code in the launching shell with these variable **names**:
`ANTHROPIC_AUTH_TOKEN`, `ANTHROPIC_BASE_URL`, and `ANTHROPIC_MODEL`. The first
two provide the provider token and Anthropic-compatible endpoint. The workflow
passes the explicit model ID with `--model`. Keep credentials out of commands,
files, and logs.

Inputs must already contain prepared `matched_tasks/task_*` folders with
`task_instruction.txt`, `gold_program.py`, and datasets. The scripts enumerate
all matching folders; worker flags control concurrency. Use a separate input
copy and output directory per model because Stage 1 writes previews into inputs.
From the *patched checkout's* `workflow/` directory:

```bash
MODEL_ID=qwen3.7-plus
INPUT_DIR=/path/to/model-specific/matched_tasks
OUTPUT_DIR=/path/to/model-specific/output
ISOLATED_STEP2_DIR=/path/to/isolated/step2_executed

python run_d3_creation_workflow.py --start-from 1 --stop-at 1 \
  --input-dir "$INPUT_DIR" --output-dir "$OUTPUT_DIR" \
  --filter-backend claude_cli --filter-model "$MODEL_ID" --filter-workers 1

# Prepare ISOLATED_STEP2_DIR from validated Stage 1 tasks with an isolated
# reference runner. It must contain pred_results/ and reference copies.
python run_d3_creation_workflow.py --start-from 3 --stop-at 4 \
  --input-dir "$ISOLATED_STEP2_DIR" --output-dir "$OUTPUT_DIR" \
  --judge-engine "claude_cli:$MODEL_ID" --eval-engine "claude_cli:$MODEL_ID" \
  --judge-workers 1 --eval-workers 1
```

Repeat with `MODEL_ID=glm-5.3` and different input/output paths. Stage 3 and
Stage 4 use the text-only Claude CLI adapter. Stage 4 makes planner and coder
calls. For Codex, use `--filter-backend codex_cli`, `--judge-engine codex_cli`,
and `--eval-engine codex_cli`. The current Codex filter does not expose an
explicit model flag through the driver.

## Scope and evidence

The pinned upstream supplies all four stage scripts. Its Stage 2 uses host
Conda, `pipreqs`, and `pip install`, even with `--skip-env-setup`. Do not run it
on untrusted tasks without an isolated replacement. The Task 389 Docker runner
in `scripts/run_track_a2_task389_stage2.py` is task-specific, not a general
Zenodo runner. Conversion from raw Zenodo notebooks to `matched_tasks/` is not
implemented. The Claude adapter cannot send image attachments to the judge.
Task iteration alone is not a verified 900-task pipeline.

On 26 November 2026, both `qwen3.7-plus` and `glm-5.3` filtered Task 389,
judged its reused reference output as valid, and generated `eval_script.py`.
Each evaluator accepted the genuine 24-value CSV and rejected one deliberately
altered value in a bounded Docker check. These are two checks on one task, not
a reliability estimate or Zenodo result. Detailed receipts remain ignored
under `experiments/runs/`; the tracked Task 389 procedure is in
`docs/TRACK_A2_REAL_TASK_PLAN.md`.

Run offline package checks with
`python -m pytest -q tests/test_d3_gym_integration_package.py`. They clone
from the local pinned repository into a temporary directory, apply the patch,
compile workflow Python sources, and mock CLI calls. They make no model or
network requests.
