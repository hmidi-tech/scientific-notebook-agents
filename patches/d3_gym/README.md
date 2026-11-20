# D3-Gym Codex CLI workflow patch

Mohamed Yebari prepared this patch against D3-Gym commit
`5c981359b0e1cde597e7f1142bb8ddc7ea0c3cdb`. It adds a text-only Codex CLI
engine to the upstream `LLMEngine.respond` interface, routes Stage 1 through
the engine when requested, recognizes generated previews, and retains judge
responses with unknown token usage and cost recorded as null.

## Obtain and apply the pinned checkout

Run from this repository's root. Use a fresh, ignored destination named
`external/D3-Gym-codex` so any existing inspection snapshot stays intact.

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

For an already patched checkout, confirm its revision and check the reverse
application without changing files.

```bash
git -C external/D3-Gym-codex rev-parse HEAD
git -C external/D3-Gym-codex apply --reverse --check ../../patches/d3_gym/codex_cli_workflow.patch
```

Run approved creation stages from the patched checkout's `workflow/`
directory. They expect preassembled `matched_tasks/task_*` directories.
Task 389 uses the project's isolated Stage 2 runner and the patched driver
for Stages 1, 3 and 4. The patch's Codex sessions are for curators and may
receive reference material. Keep them outside benchmark-solving sessions.
See [Task 389's commands and receipts](../../docs/TRACK_A2_REAL_TASK_PLAN.md).

D3-Gym source uses the MIT license in [UPSTREAM_LICENSE](UPSTREAM_LICENSE).
Review the candidate repositories' code and dataset rights separately.
