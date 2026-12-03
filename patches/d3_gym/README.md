# D3-Gym Codex CLI workflow patch

For the complete Codex and Claude CLI integration, use
[`OPEN_MODELS.md`](OPEN_MODELS.md) and `open_model_workflow.patch` instead.
The two patches are alternatives against the same upstream commit; do not
apply them together. This file documents the earlier Codex-only patch.

This directory is the pushable source for the local D3-Gym task-creation
changes. The upstream checkout under `external/D3-Gym/` is intentionally
ignored by the parent repository. The patch was prepared against D3-Gym commit
`5c981359b0e1cde597e7f1142bb8ddc7ea0c3cdb`.

`codex_cli_workflow.patch` changes these seven workflow files:

- `workflow/engine/base_engine.py`
- `workflow/engine/codex_cli_engine.py` (new)
- `workflow/filter_tasks.py`
- `workflow/judge_results.py`
- `workflow/run_d3_creation_workflow.py`
- `workflow/utils/cost_tracking.py`
- `workflow/utils/file_utils.py`

The changes add the Codex CLI backend, route Stage 1 and the main workflow to
it, handle missing CLI token usage, read the generated dataset previews in
Stages 3 and 4, and retain the Stage 3 judge response. They do not include
candidate datasets, reference programs, gold outputs, generated evaluators,
credentials, or planner/coder logs.

Apply only to a **clean** checkout at the pinned commit:

```bash
git -C external/D3-Gym rev-parse HEAD
git -C external/D3-Gym status --short
git -C external/D3-Gym apply --check ../../patches/d3_gym/codex_cli_workflow.patch
git -C external/D3-Gym apply ../../patches/d3_gym/codex_cli_workflow.patch
```

The current local external checkout already contains these changes. Do not
apply the patch to it again. To check that the patch corresponds to that
checkout without changing files, run:

```bash
git -C external/D3-Gym apply --reverse --check ../../patches/d3_gym/codex_cli_workflow.patch
```

The upstream D3-Gym source is MIT-licensed. Its permission notice is retained
in `UPSTREAM_LICENSE`. Dataset rights must be checked separately. This patch
does not authorize publication or a push; follow the project's review and
sharing workflow.
