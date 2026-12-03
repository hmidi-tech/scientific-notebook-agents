# D3-Gym workflow integration patches

Both patches target D3-Gym commit
`5c981359b0e1cde597e7f1142bb8ddc7ea0c3cdb`. The upstream checkout is an
ignored external dependency. Apply **one** patch to a clean checkout; the two
patches are alternatives and must not be applied together.

## Open-model integration

For the complete Codex and Claude Code CLI integration, use
[`OPEN_MODELS.md`](OPEN_MODELS.md), `open_model_workflow.patch`, and the
[setup script](../../scripts/setup_d3_gym_integration.sh) from the repository
root. It checks out the pinned revision, checks the patch, and refuses to
replace an existing destination. The guide covers Alibaba-compatible
environment variable names, explicit Qwen and GLM model selection, multiple
prepared tasks, and the Stage 2 isolation and Zenodo preparation limits.

## Earlier Codex-only patch

Mohamed Yebari prepared `codex_cli_workflow.patch` against the same pinned
commit. It changes seven upstream workflow files:

- `workflow/engine/base_engine.py`
- `workflow/engine/codex_cli_engine.py` (new)
- `workflow/filter_tasks.py`
- `workflow/judge_results.py`
- `workflow/run_d3_creation_workflow.py`
- `workflow/utils/cost_tracking.py`
- `workflow/utils/file_utils.py`

It adds a text-only Codex CLI engine to `LLMEngine.respond`, routes Stage 1
through it when selected, reads generated dataset previews in Stages 3 and 4,
retains judge responses, and records unknown token usage and cost as null.
It contains no candidate datasets, reference programs, gold outputs,
evaluators, credentials, or model logs.

To reproduce this historical patch, run from the repository root. Use a fresh,
ignored `external/D3-Gym-codex` destination so an existing inspection checkout
stays intact:

```bash
upstream=external/D3-Gym-codex
pin=5c981359b0e1cde597e7f1142bb8ddc7ea0c3cdb
test ! -e "$upstream" &&
  git init -q "$upstream" &&
  git -C "$upstream" fetch --depth=1 https://github.com/OSU-NLP-Group/D3-Gym.git "$pin" &&
  git -C "$upstream" checkout --detach FETCH_HEAD &&
  test "$(git -C "$upstream" rev-parse HEAD)" = "$pin" &&
  test -z "$(git -C "$upstream" status --porcelain)" &&
  git -C "$upstream" apply --check ../../patches/d3_gym/codex_cli_workflow.patch &&
  git -C "$upstream" apply ../../patches/d3_gym/codex_cli_workflow.patch
```

For an already patched checkout, confirm the revision and check reverse
application without changing files:

```bash
git -C external/D3-Gym-codex rev-parse HEAD
git -C external/D3-Gym-codex apply --reverse --check ../../patches/d3_gym/codex_cli_workflow.patch
```

Run approved creation stages from the patched checkout's `workflow/`
directory. They expect preassembled `matched_tasks/task_*` directories.
Task 389 used the project's isolated Stage 2 runner and the patched driver
for Stages 1, 3, and 4. Curator sessions may receive reference material;
keep them separate from blinded benchmark-solving sessions. See
[Task 389's commands and receipts](../../docs/TRACK_A2_REAL_TASK_PLAN.md).

The upstream D3-Gym source uses the MIT license retained in
[UPSTREAM_LICENSE](UPSTREAM_LICENSE). Review candidate repository code and
dataset rights separately. Neither patch authorizes publication or a push.
