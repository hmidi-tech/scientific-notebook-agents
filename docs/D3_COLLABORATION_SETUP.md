# Reproducing the D3-Gym creation pipeline

This procedure prepares a new macOS or Linux checkout for **curator-side task
creation**. It does not run a benchmark solver or validate generated evaluators.
The 1,958 Stage 4 PASS creations in Mohamed's two run directories are historical
results; they are not produced by this installation check.

## Versioned components

| Component | Version or immutable identity | Purpose |
| --- | --- | --- |
| Python | 3.12 (local smoke tested with 3.12.2; prior `ml26` runs used 3.12.14) | Intake and orchestration; the creation path uses the standard library |
| D3-Gym source | commit `5c981359b0e1cde597e7f1142bb8ddc7ea0c3cdb` | Four-stage workflow base |
| Workflow patch | `patches/d3_gym/creation_qwen_codex_workflow.patch` | Qwen Claude CLI route and strict Judge parser |
| Docker CLI/Engine | local CLI 29.3.0; compatible Docker Engine with Linux containers | Isolated Stage 2 reference runs |
| Reference image | `python@sha256:1aaa65a85fda306ffb8b910824d4e93bdce61e212c7e87168123ea3073b41a1a`, `linux/amd64` | Pinned reference dependencies |
| Claude Code CLI | 2.1.332 locally tested | Transports Qwen 3.7 Plus in Stages 1 and 4 |
| Codex CLI | **0.155.1 required by isolation preflight** | ChatGPT-authenticated `gpt-6-sol` Stage 3 Judge |
| Curator ZIP | SHA-256 `7f72a7bfc834bd94a27929f02f83a00426bb127b3945d281aa984d81812b7011` | 2,025 original task inputs |

Claude Code CLI and Codex CLI are external executables, not Python packages.
The pinned Judge requires a locally authenticated ChatGPT Codex session and its
version-matched model catalog. Stage 2's dependencies are inside the pinned
image. No `pip install` is needed for the standard-library creation path; run
the repository's pytest suite only in a development environment with pytest.
Install the named CLI releases and Docker using their official installers on
the target machine, then verify `python3 --version`, `docker --version`,
`claude --version`, and `codex --version`. Current or newer CLI versions are
not assumed compatible; rerun the offline smoke test and isolation preflight
after any version change.

## Prepare the checkout

Use a feature branch and a clean clone of this repository. From its root:

```bash
mkdir -p external data/raw
git init -q external/D3-Gym-creation
git -C external/D3-Gym-creation fetch --depth=1 \
  https://github.com/OSU-NLP-Group/D3-Gym.git \
  5c981359b0e1cde597e7f1142bb8ddc7ea0c3cdb
git -C external/D3-Gym-creation checkout --detach FETCH_HEAD
git -C external/D3-Gym-creation apply --check \
  ../../patches/d3_gym/creation_qwen_codex_workflow.patch
git -C external/D3-Gym-creation apply \
  ../../patches/d3_gym/creation_qwen_codex_workflow.patch
python3 -m scripts.d3_collaboration_smoke \
  --upstream external/D3-Gym-creation \
  --installed-workflow external/D3-Gym-creation/workflow
```

The smoke command clones the pinned commit into a temporary directory,
applies the committed patch there, checks Stage 1/3/4 CLI interfaces, Qwen
and Codex routing, and parses a `SYNTHETIC` Judge verdict. It does not invoke
`claude`, `codex`, Docker, a reference program, or a model. A `PASS_SYNTHETIC_OFFLINE`
receipt is only a compatibility check. The older
`patches/d3_gym/codex_cli_workflow.patch` is a historical partial patch; do
not apply both patches to the same checkout.

## Obtain and verify the task archive

Obtain `2025-d3gym-creation.zip` directly from the authorized curator or
colleague who supplied it. It is not in Git and is not a public download from
this repository. Place the compressed file at
`data/raw/2025-d3gym-creation.zip`, or pass `--archive /absolute/path/to/zip`
to intake commands. Keep the ZIP unchanged. Verify it with Python on macOS or
Linux before any preparation:

```bash
python3 -c 'import hashlib,sys; p=sys.argv[1]; h=hashlib.sha256(); f=open(p,"rb"); [h.update(b) for b in iter(lambda:f.read(8*1024*1024),b"")]; print(h.hexdigest())' \
  data/raw/2025-d3gym-creation.zip
python3 -m scripts.d3_collaboration_smoke \
  --upstream external/D3-Gym-creation \
  --installed-workflow external/D3-Gym-creation/workflow \
  --archive data/raw/2025-d3gym-creation.zip
python3 -m scripts.d3_archive_intake check \
  --archive data/raw/2025-d3gym-creation.zip
```

The expected intake count is 2,025: 106 prior tasks excluded, 1,895 eligible,
and 24 blocked for code-rights review. The 106-task accepted queue and its
task packages must be in the repository at their recorded paths; intake
verifies their bytes against the ZIP before selecting new tasks. The archive
is prepared in batches of 20 only when `prepare` or a live `run` is called.
`prepare` extracts just the selected batch under ignored `experiments/runs/`
and does not execute scientific programs:

```bash
python3 -m scripts.d3_archive_intake prepare --offset 0 \
  --archive data/raw/2025-d3gym-creation.zip
```

For a different archive of additional tasks, this adapter is intentionally
fail-closed: its SHA-256, layout, overlap, and admission rules must be reviewed
and updated before use. Do not override the pin to force unknown inputs through.
For one new candidate from a separate tracked factory package, see the
[portable single-task pilot](D3_NEW_TASK_PILOT.md).

## Credentials and live prerequisites

Set provider credentials in the terminal environment or a private secret
manager. Never put them in Git, shell history, command arguments, or runbooks.
For a pay-as-you-go Model Studio API key authorized for automated processing,
set `ANTHROPIC_AUTH_TOKEN` and the Anthropic-compatible
`ANTHROPIC_BASE_URL` matching the account region. The prior international
endpoint was `https://dashscope-intl.aliyuncs.com/apps/anthropic`; verify the
endpoint for Raffael's own account. Do not use an interactive-only Token Plan
for unattended batches. The Qwen route reads the Claude CLI's environment;
the code does not store or print the key.

The Codex Judge uses ChatGPT CLI login, not an API key. Its isolated session
reads the local Codex authentication file and a version-matched model catalog,
then runs with no model tools, no filesystem write access, and no network
tool. Do not copy another person's authentication file. Raffael must perform
his own CLI login. Before any live run, verify the pinned image is available
locally and run the offline Judge isolation probe:

```bash
docker image inspect \
  python@sha256:1aaa65a85fda306ffb8b910824d4e93bdce61e212c7e87168123ea3073b41a1a
python3 -m scripts.zenodo_codex_judge
```

The adapter never pulls Docker images implicitly. Acquiring a missing image
requires an explicit, separately approved pull. `docker image inspect` can
fail for the repository-qualified digest even when the pinned image is present;
the adapter accepts a local image ID only after verifying its digest and
`linux/amd64` platform.

## Run and resume

The following command is **dry-run only**. It reports the first 20 selected
tasks and does not call providers or Docker:

```bash
python3 -m scripts.d3_archive_intake run --offset 0 \
  --archive data/raw/2025-d3gym-creation.zip \
  --workflow external/D3-Gym-creation/workflow \
  --output experiments/runs/raffael_d3_creation_v1
```

For a separately authorized live run, supply the same archive, workflow and
output paths, explicit cumulative `--inference-budget` and `--judge-budget`,
an appropriate `--workers` count, `--model-timeout`, and both
`--external-inference-authorized --execute`. Record the approved limits and
account before launch. Use `--retry-failed` only after inspecting a failure;
successful stages are verified and reused. Keep the same output directory
for resumption. See [the campaign intake notes](D3_ARCHIVE_2025_INTAKE.md)
for the original experiment's measured configuration and budget behavior.

## Files and data boundaries

Commit the adapter, runner changes, supporting Judge and trace modules,
this patch, tests, and documentation. Leave `data/raw/`, `external/`, and
`experiments/runs/` excluded. The 1,958 combined creations contain reference
code, datasets and generated evaluators; they are not a solver input package
and must not be committed without a separate redistribution review. The run
receipts contain absolute paths from the producing host, so transfer of
historical outputs is separate from reproducing new creation runs.
