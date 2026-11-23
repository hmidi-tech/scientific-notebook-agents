# D3-Gym Codex CLI workflow patch

Mohamed Yebari prepared this patch against D3-Gym commit
`5c981359b0e1cde597e7f1142bb8ddc7ea0c3cdb`. It adds a text-only Codex CLI
engine to the upstream `LLMEngine.respond` interface, routes Stage 1 through
the engine when requested, recognizes generated previews, and retains judge
responses with unknown token usage and cost recorded as null.
The portability update selects an explicit experimental CLI and uses the
final-message file. Codex runs need no LiteLLM import for cost tracking.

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

The reverse check applies to this patch revision. For an older patched checkout,
use the setup commands with a new ignored destination, such as
`external/D3-Gym-codex-research`, and point `D3_WORKFLOW` at its `workflow/`
directory. This preserves the previous checkout and its logs.

## Select the curator CLI

By default the engine resolves `codex` from `PATH` and requests an ephemeral
session. The executable's configuration supplies the provider and model.
For the observed experimental 0.93.0 installation, set these variables in
the shell that launches the approved workflow, or within its subshell.

```bash
export CODEX_CLI_EXECUTABLE="$HOME/.local/share/cs433-codex/node_modules/.bin/codex"
export CODEX_HOME="$HOME/.config/cs433-codex-alibaba"
export CODEX_CLI_ALLOW_PERSISTENT_SESSIONS=1
"$CODEX_CLI_EXECUTABLE" --version
"$CODEX_CLI_EXECUTABLE" exec --help
```

The last two commands are model-free checks. The executable override requires
an absolute path and an absolute `CODEX_HOME` containing `config.toml`. The
adapter resolves both paths and passes the resolved home to the child CLI.
It rejects the regular `~/.codex` home and aliases into it, including a
`config.toml` symlink into that directory. These checks use paths only.
An unavailable override fails directly. The legacy setting requires the
explicit executable and separate home. It omits `--ephemeral`, which 0.93.0 lacks.
Treat that CLI's session files as private curator artifacts and account for
their retention in run approval. Leave the legacy setting unset on versions
with ephemeral support. Verify the intended provider and exact model with the
operator before inference. `codex_cli` is the engine selector.

The adapter sends UTF-8 prompts through stdin and obtains the final response
with `--output-last-message`. Run from the writable workflow directory. Startup,
nonzero exit, timeout and missing or invalid final response are reported
without forwarding raw CLI streams. On POSIX systems, including Linux and WSL,
the CLI starts in its own session. A timeout sends `SIGTERM` to that process
group, allows a 0.5-second grace period and sends `SIGKILL` to remaining group
members before reaping the launcher and removing the temporary output directory.
Descendants that leave the group can outlive cleanup. On non-POSIX systems the
timeout kills and reaps the launcher only. Provider call and spending caps
require separate controls. The adapter does not forward D3-Gym's sampling
parameters. Token counts and costs remain unknown in workflow receipts.
See the [workflow audit](../../docs/D3_WORKFLOW_AUDIT.md).

Run approved creation stages from the patched checkout's `workflow/`
directory. They expect preassembled `matched_tasks/task_*` directories.
Task 389 uses the project's isolated Stage 2 runner and the patched driver
for Stages 1, 3 and 4. The patch's Codex sessions are for curators and may
receive reference material. Keep them outside benchmark-solving sessions.
See [Task 389's commands and receipts](../../docs/TRACK_A2_REAL_TASK_PLAN.md).

D3-Gym source uses the MIT license in [UPSTREAM_LICENSE](UPSTREAM_LICENSE).
Review the candidate repositories' code and dataset rights separately.
