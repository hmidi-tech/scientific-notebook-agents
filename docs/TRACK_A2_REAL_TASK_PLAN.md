# Track A2 real task preparation — 19 November 2026

Mohamed Yebari reported **Task 389 Stages 1–4 complete** on 19 November 2026.
Tasks 207 and 525 remain `NOT_RUN`. The task IDs identify published D3-Gym
metadata and each candidate uses an adaptation of its upstream analysis.
The [integration receipt](../reports/d3-team-integration-20261119.json)
summarizes the reported results. The raw receipts and reference artifacts are
kept in the originating curator workspace and are unavailable in a fresh clone.

## Preparation for the next model runs

Use one rights-cleared prepared text candidate to check the full creation
contract before expanding to two open-weight task-creation runs. Task 207
is a text-output lead. Notebook 22652's numeric slice is the Zenodo
integration lead. Task 389's file-level data rights remain unresolved and
Task 525 requires image-capable judging. Review Stage 1 previews, require
isolated reference execution and independent checks at Stage 2, then
inspect Stage 3/4 verdicts, outputs and evaluator controls for each task.
[Notebook protocol](NOTEBOOK_PROTOCOL.md) · [D3 workflow audit](D3_WORKFLOW_AUDIT.md)

Freeze the model release and weight license, transport, CLI version, exact
provider model identifier, matched-task hashes, prompts, tool policy,
retry rules and budgets. Run one worker per model stage. Plan for one
filter, one judge and one planner/coder pair per attempted complete
candidate, with independent provider turn/time/spending limits. Obtain
approval for the selected candidate material and egress. Use an authorized
programmatic API for future automated runs. The reported interactive
Qwen3.7-Plus connection used Alibaba Token Plan, whose interactive-use
scope excludes the automated workflow. Confirm a specific licensed
open-weight model separately before counting a run toward the open model
objective. All new runs are `NOT_RUN`.
[Current Stage 1 runbook](NOTEBOOK_PROTOCOL.md#stage-1-programmatic-api-runbook)

## Source and candidate selection

D3-Gym repository: [OSU-NLP-Group/D3-Gym](https://github.com/OSU-NLP-Group/D3-Gym/tree/5c981359b0e1cde597e7f1142bb8ddc7ea0c3cdb).
Published metadata: [osunlp/D3-Gym](https://huggingface.co/datasets/osunlp/D3-Gym/tree/8499689ac98882a7cac9b5ef9e93365cc37df57e),
Parquet SHA-256 `a749576292494b301093fb8f037e2cf61016d89ffab86f3482e7aa27557423a9`
(2,254,947 bytes). The table has 565 rows and gives task ID, instruction, previews,
evaluator text, source repository name, and discipline. It does **not** give a
source commit or original reference program. The complete table remains ignored
under `data/raw/` because it includes evaluator text.

| Priority | Published task / original repository and commit | Relevant original analysis | Required data and dependencies | Rights and status |
|---|---|---|---|---|
| 1 | [task_389](https://huggingface.co/datasets/osunlp/D3-Gym), [hkaneko1985/python_data_analysis_ohmsha](https://github.com/hkaneko1985/python_data_analysis_ohmsha/tree/ca7497ebdc93a97a2477a54283a38690bf23b691) `ca7497ebdc93a97a2477a54283a38690bf23b691` | [sample_program_3_1.py](https://github.com/hkaneko1985/python_data_analysis_ohmsha/blob/ca7497ebdc93a97a2477a54283a38690bf23b691/sample_program_3_1.py): six column statistics, CSV output | `sample_data/iris_without_species.csv` (4,002 bytes); pandas | Source MIT. The data resembles the [UCI Iris dataset](https://archive.ics.uci.edu/dataset/53/iris-) (CC BY 4.0), but the exact transformed file's provenance is not documented in the source repository. Local inspection only; attribution retained. |
| 2 | [task_207](https://huggingface.co/datasets/osunlp/D3-Gym), [alan-turing-institute/TCPD](https://github.com/alan-turing-institute/TCPD/tree/e8f19a3635e3b7f1a8aff59ce7f4d9bea17525c0) `e8f19a3635e3b7f1a8aff59ce7f4d9bea17525c0` | [datasets/unemployment_nl/convert.py](https://github.com/alan-turing-institute/TCPD/blob/e8f19a3635e3b7f1a8aff59ce7f4d9bea17525c0/datasets/unemployment_nl/convert.py): unemployment percentage and 2001 revision, JSON output | The repository's Dutch unemployment CSV (13,961 bytes); clevercsv | Source MIT. The [dataset README](https://github.com/alan-turing-institute/TCPD/blob/e8f19a3635e3b7f1a8aff59ce7f4d9bea17525c0/datasets/unemployment_nl/README.md) names Statistics Netherlands and permits redistribution; [CBS Open Data](https://opendata.cbs.nl/portal.html?_catalog=CBS&_la=en) states CC BY 4.0. |
| 3, conditional | [task_525](https://huggingface.co/datasets/osunlp/D3-Gym), [scikit-mobility/scikit-mobility](https://github.com/scikit-mobility/scikit-mobility/tree/9433d05a4cf7f42144e2e92279098740521493e2) `9433d05a4cf7f42144e2e92279098740521493e2` | [examples/scikit-mobility_paper_code.ipynb](https://github.com/scikit-mobility/scikit-mobility/blob/9433d05a4cf7f42144e2e92279098740521493e2/examples/scikit-mobility_paper_code.ipynb) and [FlowDataFrame.to_matrix](https://github.com/scikit-mobility/scikit-mobility/blob/9433d05a4cf7f42144e2e92279098740521493e2/skmob/core/flowdataframe.py): county flow loading and matrix | `examples/NY_commuting_flows_2011.csv` (29,783 bytes), `examples/NY_counties_2011.geojson` (163,736 bytes); scikit-mobility, GeoPandas, Matplotlib and transitive dependencies | Source BSD-3-Clause. Upstream [documentation](https://scikit-mobility.github.io/scikit-mobility/reference/data_structures.html) calls these real flows, but separate dataset origin/license is not established. Stage 3 Codex image support and Stage 2 dependencies are unresolved. |

A fourth lead, `xiejx5/baseflow` / task_212, was excluded because the
source repository has no detected license. The `flee-release` task_465 uses
`test_data/` fixtures and was not prioritized as real scientific input.

## Prepared inputs and adaptations

Local private inputs are under `data/raw/matched_tasks/`, excluded from Git.
`data/raw/first_candidate/matched_tasks/task_389/` is a separate copy for
the first one-call Stage 1 run. No A1 solver solution was used.

```text
data/raw/matched_tasks/
  task_389/
    gold_program.py
    task_instruction.txt
    benchmark/datasets/python_data_analysis_ohmsha/sample_data/iris_without_species.csv
  task_207/
    gold_program.py
    task_instruction.txt
    benchmark/datasets/TCPD/datasets/unemployment_nl/Beroepsbevolking__vanaf_1800__12_uursgrens___1800_2013_04042019_154346.csv
  task_525/
    gold_program.py
    task_instruction.txt
    benchmark/datasets/scikit-mobility/examples/NY_commuting_flows_2011.csv
    benchmark/datasets/scikit-mobility/examples/NY_counties_2011.geojson
```

Instructions are the published metadata strings plus a final newline. Data
files are byte-for-byte copies from pinned source archives. Adaptations:

- task_389 preserves the source's pandas statistics and row labels; input and
  output paths changed to the published task paths, and output directory creation
  was added.
- task_207 preserves the source's `clevercsv` parser, percentage calculation,
  2001 revision handling, and JSON schema. Positional CLI paths became fixed
  published task paths, and output directory creation was added.
- task_525 preserves the source's `GeoDataFrame` and `FlowDataFrame.from_file`
  loading and `to_matrix()`. A deterministic matrix image and CSV/JSON exports
  were added to meet the published task instruction. This is a larger adaptation
  and is not claimed to be the original D3-Gym reference implementation.

The preparation step parsed all three programs with `ast.parse`. Task 389's
reference was subsequently executed in the isolated Stage 2 run below.
Input file SHA-256 values: Iris `4139c757d09d9d57535ba5755363ee34b7ee17a44331211f3df638860e3d8773`;
unemployment `0202dc579b564021dd96f418a39323ed33564c27baf0196cad96e0a7119180bd`;
flow CSV `ba36209bd56388f45967928a20d366c6828c4c72ff89191d73752e37d147cd45`;
county GeoJSON `9e428cbeab4882930b334abd972b9ca39c2d2e606c04f0653e2cd39902581084`.

## Workflow compatibility

- The main driver now accepts `--filter-backend codex_cli` and forwards it
  to `filter_tasks.py --backend codex_cli`. A synthetic command-plan check
  confirmed this with one worker. Claude remains the default.
- Stages 3 and 4 already accept `--judge-engine codex_cli` and
  `--eval-engine codex_cli`, respectively. The Codex adapter accepts text
  message blocks and returns four values with unknown usage as `None`.
- Stage 3 attaches `image_url` blocks for image results. The Codex adapter
  rejects these, so task_525 cannot pass Stage 3 as currently implemented.
  task_389 and task_207 have text outputs only.
- Stage 4 reads `benchmark/eval_programs/gold_results`, while Stage 2
  creates `gold_results/` and the adapted programs write `pred_results/`.
  Without reconciliation, Stage 4's gold content is `(not available)`.
  Resolve and verify this path contract before Stage 4.
- Stage 2 invokes `pipreqs`, may install dependencies using `pip`, and runs
  the program in a Conda environment. `pipreqs`, `clevercsv`,
  `geopandas`, and `skmob` are absent from the observed base environment.
  Docker daemon version 29.3.0 was available on the originating host. The
  upstream Stage 2 runner provides no OS security boundary. Task 389 used the
  isolated runner below.

## Historical Task 389 command record

Follow the [pinned checkout and patch instructions](../patches/d3_gym/README.md).
Set these paths from the project root after preparing reviewed private inputs.
The CLI commands below document the historical pilot. Future automated
experiments follow the programmatic API runbook above. The original run directory was
`experiments/runs/track_a2_task_389`. Set `D3_WORKFLOW` first if you prepared
a different pinned checkout.

```bash
PROJECT_ROOT=$(pwd -P)
D3_WORKFLOW="${D3_WORKFLOW:-$PROJECT_ROOT/external/D3-Gym-codex/workflow}"
RUN_DIR="$PROJECT_ROOT/experiments/runs/track_a2_task_389_$(date -u +%Y%m%dT%H%M%SZ)"
```

First Stage 1 run, **one task, one Codex CLI invocation, 300-second adapter timeout**.
The CLI agent can make multiple internal model turns; a separate turn/call cap
must be established before this real run:

```bash
(cd "$D3_WORKFLOW" && python run_d3_creation_workflow.py \
  --start-from 1 --stop-at 1 \
  --input-dir "$PROJECT_ROOT/data/raw/first_candidate/matched_tasks" \
  --output-dir "$RUN_DIR" \
  --filter-backend codex_cli --filter-workers 1)
```

Inspect `step1_filtered/logs/filter_results_*.json`, the filter log, the
copied `task_389/`, and any `*_preview.txt` in the input and output. Record
the model/version, command, runtime, source/data hashes, and verdict. A model
verdict is not independent validation of scientific validity.

Stage 1 completed for task_389 on 19 November 2026: 1/1 valid in 44.7 s.
The verdict and preview are under
`experiments/runs/track_a2_task_389/step1_filtered/`. This is a model verdict,
not an independent scientific validation. Stage 2 subsequently succeeded in
1.917 s; its execution receipt is in `step2_isolated_work/logs/` and its gold
CSV has SHA-256 `60f8affa2022d3a5ef7198336646d17b084583fe95b565ac22d3b33269cc31ea`.

The upstream Stage 2 runner must not run on the host. It creates or reuses
`autosdt-worker-*` Conda environments, runs `pipreqs`, and may call `pip install`
even with `--skip-env-setup`. For task_389, use the isolated one-task runner:

```bash
cd "$PROJECT_ROOT"
docker build --pull=false \
  -f scripts/docker/track_a2_task389.Dockerfile \
  -t d3gym-stage2-task389:pandas-2.2.3 scripts/docker
python scripts/run_track_a2_task389_stage2.py --run-dir "$RUN_DIR" --execute
```

The cached `python:3.12-slim` image (local ID
`sha256:5e2bdb1b0d542d5039cffb8181c65930093949194a65c365dfb1b0fe13a4fa5b`)
is the base. Building installs pinned
`numpy==1.26.4` and `pandas==2.2.3` into the image, not the host; request
authorization before this dependency installation. The runner checks the
reviewed Stage 1 hashes, copies the task to `step2_isolated_work/task_389`,
and runs `gold_program.py` in Docker with one worker, no network, a read-only
root and task mount, a writable `pred_results/` mount, 1 CPU, 1 GiB memory,
64 processes, a 1 MiB per-file limit, and a 300 s timeout. It retains stdout, stderr, image ID,
input/output hashes, and success/failure in `step2_isolated_work/logs/`.
Only successful, structurally validated results are copied to
`step2_executed/task_389`. The program's output remains in `pred_results/`
for Stage 3 and is copied byte-for-byte to `gold_results/` and
`benchmark/eval_programs/gold_results/` for provenance and Stage 4. This
reconciles the downstream path mismatch without changing the computation.

The runner independently recomputes the six statistics for each of the four
columns with Python's standard library and checks all 24 numeric cells before
copying the output. It checks the recorded Stage 1 hashes, so a newly generated
preview with different bytes requires curator review. After
execution, inspect `step2_isolated_work/logs/execution_summary.json`, verify
`status=SUCCESS`, and inspect the six-row CSV and its SHA-256 hash in all
three locations. Mark failures and missing
outputs explicitly; never infer success from Docker exit code alone.

Stage 3 was run with one task and one worker using the main workflow:

```bash
(cd "$D3_WORKFLOW" && python run_d3_creation_workflow.py --start-from 3 --stop-at 3 \
  --input-dir "$RUN_DIR/step2_executed" \
  --output-dir "$RUN_DIR" \
  --judge-engine codex_cli --judge-workers 1)
```

The first two Stage 3 attempts failed before a model response because the
restricted command sandbox prevented Codex CLI initialization. Their logs and
failure verdicts remain in `step3_validated/logs/`. The escalated attempt
returned PASS with confidence 0.99 in 9.4 s of judge processing. The complete
raw response and parsed verdict are in `task_389_judge.json`. Codex CLI did not
report token usage, so the cost receipt records null counts/cost, not zero.
This is an LLM judgment; independent numeric checking was done in Stage 2.

Stage 4 completed for task_389 with two Codex CLI invocations (planner and
coder), one worker, and no other tasks. Its preview helper was extended to
read `dataset_previews/*.preview.txt`; the Stage 2 copy already supplied the
expected gold-results path. The command run from `external/D3-Gym/workflow` was:

```bash
(cd "$D3_WORKFLOW" && python run_d3_creation_workflow.py --start-from 4 --stop-at 4 \
  --input-dir "$RUN_DIR/step3_validated" \
  --output-dir "$RUN_DIR" \
  --eval-engine codex_cli --eval-workers 1)
```

The generated `step4_final/task_389/eval_script.py` passed Python syntax
parsing. It was executed only in the existing no-network, read-only Docker
image: genuine gold output returned True with maximum absolute error 0; a
SYNTHETIC wrong output with one statistic changed from 4.3 to 0.0 returned
False with error 4.3. Commands, hashes, outputs, image ID, and logs are in
`step4_final/logs/stage4_validation.json`. These two checks do not establish
general evaluator reliability. Codex token usage/cost remains unavailable.

Review the first result and resource budget before attempting task_207, then
task_525 after its image and data-rights
issues are resolved. Do not feed these reference programs, gold outputs, or
evaluators to a solver session.
