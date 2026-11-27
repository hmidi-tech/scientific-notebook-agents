# Notebook protocol — available tools and proposed real experiments

The repository tools inspect JSON/AST and database metadata. Three metadata
candidates have pinned source inspections and no execution receipts. The
separate notebook 22652 archive includes a contributor's isolated recovery
pilot. Run notebook code only in the reviewed disposable environment.

After rights review, record repository URL/commit, approximate historical date
and justification, notebook path/SHA-256, kernel/Python metadata, dependencies at
the commit, required data/licenses, cell IDs, stored order, logs and per-attempt
status. Repository, article and dataset licenses are different objects.

Proposed paired experiment on a small sample selected before analysis:

1. Baseline: whole notebook, specified environment and exact comparison.
2. Historical environment: versions supported by commit files only; record
   assumptions and conflicts. Build a disposable container after approval for
   installations/downloads.
3. Cell recovery: examine dependencies, side effects and external inputs; require
   human review before declaring a subtask independent.
4. Tolerant outputs: fix atol/rtol per variable with domain justification before
   comparison; verify that scientifically wrong outputs are still rejected.
   Integers/IDs/categories remain exact. Images are outside scope.

AST analysis detects definitions/uses, imports, calls, augmented assignments and
some literal open paths. It approximates scope/order and does not resolve
functions, mutations, dynamic files, magics or hidden state. All cells remain
independence=UNPROVEN; it is not a complete proven DAG. A seed call is not proof
of determinism.

Retain the taxonomy DEPENDENCY_INSTALL, ENVIRONMENT_MISMATCH, MISSING_DATA,
CELL_STATE_DEPENDENCY, EXECUTION_ERROR, TIMEOUT, MISSING_OUTPUT,
NUMERIC_MISMATCH, UNSUPPORTED_OUTPUT, LICENSE_UNKNOWN and LEAKAGE_RISK.
For each intervention record eligible/recovered/rejected counts, cost/runtime
and verifier errors against independent annotations. A zero denominator is N/A.
Stochastic reruns and image evaluation are not implemented.

## Next recovery and conversion experiments

Use notebook 22652 for integration. The archived result covers 15 values per
run across two runs of a hand-selected rigid-body numerical slice and frame
bounds for two repaired animations. The replay is pinned to Linux ARM64.
The 23 November host's Docker daemon reports x86_64. Verify an ARM64 runtime
or independently validate a hash-pinned native rebuild before comparing
results. Preserve the published notebook version, source/data rights and
attribution. [Notebook 22652 receipt](../experiments/track_b_notebook_22652/README.md)

### Curator task for notebook 22652

Cell 17's first motion follows one fixed material point on an ellipse. Let
`p_body = (a cos(phi), b sin(phi))` and let `r = R(omega t) p_body` be the
rotated offset in the laboratory frame. At time `t`, the position is
`v_center t + r` and the instantaneous velocity is
`v_center + omega (-r_y, r_x)`. The recovered slice follows the same material
point through translation and positive counterclockwise rotation. The
animations and the second motion case are outside the output contract.

| Contract field | Definition |
|---|---|
| Time and requested frames | 40 equally spaced samples over 0 to 13 seconds, inclusive. Emit zero-based frames 0, 13 and 39 in that order. |
| Body geometry | Semiaxes 2 and 6 m. Use index 75 of a 100-point contour angle grid over 0 to 2π radians, including both endpoints. |
| Motion | Center at the laboratory origin and axes aligned at time zero. Center velocity (0.7, 0.5) m/s, angular speed π/10 rad/s. |
| Output | `pred_results/kinematics.json` contains three rows with exactly `frame`, `time_s`, `position` and `velocity`. Frame indices are integers. Position and velocity are `[x, y]` in m and `[vx, vy]` in m/s. All 15 scientific scalars must be finite numbers. |
| Acceptance | Exact keys, row order and vector lengths. Each scalar must satisfy `abs(actual - reference) <= 1e-12 + 1e-12 * abs(reference)` against both the scalar oracle and the frozen pilot values. This preserves the pilot tolerance. |
| Controls | Accept the frozen values and a SYNTHETIC perturbation of half the absolute tolerance. Reject a wrong velocity sign, missing file or row, duplicate JSON key, non-integer frame index, reordered rows, wrong vector size and nonfinite numbers. |

The parameters in `datasets/kinematics.json` are transcribed from the pinned
CC BY 4.0 notebook by Renato Naville Watanabe and Marcos Duarte. These are
documented analytic example parameters. The experiment uses no external
tabular data or physical ground-truth measurements. Preserve attribution
with any approved sharing. [Source and license record](../experiments/track_b_notebook_22652/README.md)

Prepare a fresh ignored curator directory from the repository root.

```bash
python scripts/prepare_zenodo_22652_d3.py --output experiments/runs/zenodo_22652_offline
```

The builder checks the repaired notebook and numeric extraction hashes using
JSON and AST, checks the local license hash, and copies the instruction, JSON
input and input-only preview to `matched_tasks/task_zenodo_22652/`. Its
`gold_program.py` is for curators. A separate trusted Python invocation runs
the authored complex-number reference on the transcribed parameters. The
checker compares it with Omar's scalar oracle and frozen pilot values in
`verify.py` and `protocol.json`. The `offline_reference/` directory holds the
verified result in `pred_results/` and an identical copy at
`benchmark/eval_programs/gold_results/` to exercise the Stage 3 and Stage 4 path
contract. The receipt records hashes, tolerances and comparison counts. The
checker can also inspect a result file with `--check-prediction PATH`.

Keep the notebook, oracle, evaluator, reference program and all result files
outside any solver workspace. A future solver-facing bundle may include
only the designated instruction, dataset and input preview. This case and
its oracle are already visible in the curator repository, so it is suitable
for curator integration. A blinded benchmark requires a separate case and a
verified solver read boundary. The trusted local reference run, static AST
probe and SYNTHETIC evaluator controls leave notebook replay, D3-Gym creation
and solver evaluation `NOT_RUN`.

### Stage 1 programmatic API runbook

Alibaba Token Plan is restricted to interactive coding-tool use in this
project. Automated task creation requires an approved programmatic API.
Prepare a fresh offline envelope from the candidate already created above.

```bash
python scripts/prepare_zenodo_22652_stage1.py \
  --candidate experiments/runs/zenodo_22652_offline/matched_tasks/task_zenodo_22652 \
  --output experiments/runs/zenodo_22652_stage1_api_preflight
```

The launcher checks the approved five-file SHA-256 index and passes the
snapshot to a one-shot Linux worker. The worker receives an allowlisted
environment, enters a separate user, mount, PID and network namespace, changes
its filesystem root to the candidate snapshot and drops its capabilities
before reading it. It checks that host paths and the regular home are absent.
The provider-neutral `request.json` contains a fixed review prompt, the five
approved files and an empty tool list. The input preview is already authored
locally. `preflight.json` records the boundary checks and file hashes. The
launcher fails closed if the boundary cannot be established. This is a
confinement check for the trusted serializer. It provides no arbitrary-code
execution service.

The pinned upstream filter (`5c981359b0e1cde597e7f1142bb8ddc7ea0c3cdb`,
`workflow/filter_tasks.py`) explicitly requires `valid=1` when both evidence
flags are `0`, and `valid=0` otherwise. This gives one acceptance and three
well-formed rejections. A `0/0/0` verdict fails closed as a protocol error and
leaves the candidate uncopied. A curator may independently withhold approval.
Accepting additional model rejection reasons would require a versioned change
to both the prompt and parser.

#### Direct API call design

The serializer and a SYNTHETIC loopback HTTP transport are implemented in
[`stage1_zenodo_22652_api.py`](../scripts/stage1_zenodo_22652_api.py). The mock
uses one tool-free, nonstreaming Chat Completions-style `POST`, with a fixed
mock model, one completion, temperature `0` and a 512-token output limit. It
checks the envelope and five-file index before connecting. It rejects HTTP
errors, redirects, oversized or malformed completions, model mismatches,
truncation, refusals and tool calls. It applies `parse_filter_response` to
the resulting assistant text. The mock has no credential or remote endpoint
input and cannot produce a real acceptance or copy files. Run its local
server tests with `python -m pytest -q tests/test_zenodo_22652_stage1_api.py`.

The [pinned Stage 1 adapter](../scripts/run_zenodo_22652_pinned_stage1.py)
loads the SHA-256-checked `filter_tasks.py` blob from the pinned commit and
calls its actual `main()` with `--max-workers 1`. The pinned filter calls
`call_claude_headless(prompt, cwd)` directly. Its `base_engine.LLMEngine`
router is outside this stage. The adapter replaces the callback and permissive
parser only in memory. Both upstream check phases remain in the system prompt
verbatim. A short note maps filesystem inspection to the attached five files
and Phase 2 writing to the already validated input-only preview. The original
reviewed envelope and actual wire request have separate SHA-256s.

The rehearsal uses one private five-file snapshot and the pinned filter writes
`step1_filtered/` and its `filter_results_*.json` summary. A coherent `0/0/1`
copies all five bytes-for-byte. A coherent rejection, contradictory flags and
malformed text produce zero copies. The receipt remains `SYNTHETIC` even with
the reviewed candidate bytes. The accepted tree contains `gold_program.py`
and stays curator-only. A future solver export includes only its permitted
instruction, dataset and input preview. No existing upstream or Codex CLI
files are altered by this adapter.

The shortest real path is to select an authorized API whose documented wire
contract matches the tested encoder and decoder, then bind a one-shot HTTPS
launcher to that endpoint and model. Real Stage 1 remains `NOT_RUN`, with a
current request limit of zero. Approve these items before enabling transmission.

| Field | Required value |
| --- | --- |
| Transport | `direct_programmatic_api`, one nonstreaming HTTPS `POST` to an approved programmatic endpoint. Record the exact origin, path and API version. |
| Model and license | Exact provider model ID and deployment or weights revision, with the reported model ID pinned. Record whether the weights are open and link the exact version's model card and weights license. Approve the hosted terms separately. |
| Schema | Confirm the documented tool-free request and response fields, fixed sampling, output-token budget and completion reason. Rehearse any provider-specific mapping on the loopback mock before sending. |
| Data | The two frozen message bodies with the five named files including `gold_program.py`, plus required protocol fields. Bind the envelope SHA-256, candidate index SHA-256 and each file SHA-256. No notebook, oracle, evaluator, gold results or extra context. |
| Credential | A dedicated scoped credential in an explicitly approved secret channel to the transport, such as a protected inherited descriptor. Keep it out of argv, receipts and the serializer. Start the transport with an allowlisted environment. |
| Limits | One approved request for one candidate, with no automatic retries or redirects. Require an externally enforced provider or gateway hard spending cap with approved amount and currency. Freeze request and response size limits and a local deadline. |

Approve transmission of `datasets/kinematics.json`, `gold_program.py`,
`kinematics_preview.txt`, `manifest.json` and `task_instruction.txt` to that
provider. The existing envelope SHA-256 is
`5637c8702cfb252d611b8d6e38d4ec412157a522d1c561ad67d3a6ec1907d3b5` and
the candidate index SHA-256 is
`df82262acbf7c09f639f8b52e71d65a3e967f8f5024cf546ab449e152c90305e`.
Review provider retention and use terms for these files. A local deadline
only bounds local waiting. Alibaba Token Plan is outside this automated
protocol.

The real launcher still needs to verify approval and hashes before reading the
dedicated credential. Freeze the exact wire-body hash before transmission.
Record provider request ID, reported model, elapsed time, attempted request
count, token counts and reported cost in a private receipt. Represent missing
usage and cost as `null`. Preserve the raw response and hash privately. Any
ambiguous delivery, invalid response or rejection stops the run without copying
the candidate. Verify the hashes and inspect the input preview before copying
an accepted candidate. Treat an ambiguous send as a consumed attempt.

Record this treatment as `direct_programmatic_api` with its frozen prompt and
envelope hash. Simo's patched `codex exec` adapter is a separate treatment with
its own prompt construction, provider configuration and evidence. Attribute each
result to its actual transport.

#### Model Studio provider check and conditional authorization

Public documentation checked on 24 November 2026. `Qwen/Qwen3-32B` is an
Apache-2.0 open-weight release. Alibaba's retirement notice lists the hosted
`qwen3-32b` service with an end date of 10 October 2026. The legacy card and
fine-tuning listings do not establish current pay-as-you-go inference.
No current rate, callable quota, or served weights revision was verified
for that hosted ID. This model/provider pairing is `NO_GO`.
[Qwen3-32B model card](https://huggingface.co/Qwen/Qwen3-32B) · [Retirement notice](https://www.alibabacloud.com/en/notice/model_studio_notice_on_the_postponed_retirement_of_selected_legacy_models_7d0?_p_lc=1)

A separate candidate, if approved as a model change, is the documented
Singapore International pay-as-you-go ID `qwen3.6-27b`. Its public weights
are Apache-2.0. No official source establishes that the hosted checkpoint is
byte-identical to a pinned public revision. The account owner must confirm
workspace access and either obtain a served revision or explicitly accept
an alias-only pilot with the revision recorded as unknown. Current public
rates are USD `0.60` input and `3.60` output per million tokens. The model
page documents 260,096 max input tokens in non-thinking mode, 65,536 max
output tokens and a 262,144-token context. The published Singapore rate limits
are 600 RPM and 1,000,000 TPM at the account level.
[Model details](https://www.alibabacloud.com/help/en/model-studio/qwen3-6-27b) · [Pricing](https://www.alibabacloud.com/help/en/model-studio/model-pricing) · [Rate limits](https://www.alibabacloud.com/help/en/model-studio/rate-limit) · [Qwen3.6-27B weights](https://huggingface.co/Qwen/Qwen3.6-27B)

Before one real Stage 1 send, require explicit agreement on all of the following.

1. Bind the chosen model and exact workspace origin to
   `https://{WorkspaceId}.ap-southeast-1.maas.aliyuncs.com/compatible-mode/v1/chat/completions`
   using the OpenAI-compatible `v1` Chat API. Use only a Singapore pay-as-you-go
   workspace key scoped to that model, injected into the HTTPS sender or a
   dedicated gateway through a protected credential channel. Exclude credentials
   from the envelope, filter process, argv, logs and repository. Token Plan is excluded.
   [Chat API](https://www.alibabacloud.com/help/en/model-studio/qwen-api-via-openai-chat-completions) · [Key permissions](https://www.alibabacloud.com/help/en/model-studio/get-api-key)
2. Freeze the provider-specific body before the call. Send the pinned rubric,
   the tool-free note, the five scoped file contents above and required wire
   fields. The documented Chat schema supports `model`, `messages`,
   `stream: false`, `temperature`, and `max_tokens`. Propose one completion
   (`n` defaults to one), `temperature: 0`, `max_tokens: 512`, and
   `enable_thinking: false` for the Qwen3.6 alternative. Omit `tools` from the
   provider request. Confirm non-streaming support for this exact model/mode
   and rehearse the mapping before enabling HTTPS. Require a
   single `chat.completion` with matching `model`, `id`, assistant text at
   `choices[0]` with `finish_reason: stop`, and no tool calls or refusal.
   Record `usage.prompt_tokens` and `usage.completion_tokens` when reported.
   [Chat request and response schema](https://www.alibabacloud.com/help/en/model-studio/qwen-api-via-openai-chat-completions)
3. Approve the five-file transfer and standard retention. Alibaba documents
   up to 30 days for inference prompts and replies, with law and security
   exceptions. The Qwen3.6-27B alternative is outside the current documented
   ZDR model list. Use a stateless request with no files API or stored sessions.
   [Retention policy](https://www.alibabacloud.com/help/en/model-studio/data-retention-policy)
4. Approve a single attempt with no retry or redirect and a hard total cap of
   USD `0.01` as a proposal. An enforceable pre-send gateway must atomically
   consume that attempt, verify a bound of 8,192 input and 512 output tokens and
   reserve the maximum charge, including any applicable fees and taxes. At
   the listed rates the token-only ceiling is USD `0.0067584`. Rate limits
   and Alibaba's delayed monthly auto-stop cannot enforce the proposed per-run cap.
   An ambiguous delivery consumes the attempt. A missing enforceable cap keeps
   the experiment `NO_GO`.
   [Budget management](https://www.alibabacloud.com/help/en/model-studio/budget-management)

The real request limit remains zero. The HTTPS launcher, exact wire-body hash,
account access, revision decision, transfer consent and enforced cap remain open.

### Standalone Stage 2 reference rehearsal

Prepare an offline plan and exercise the verifier controls against the reviewed
candidate. Use a fresh ignored output directory for each invocation.

```bash
python scripts/rehearse_zenodo_22652_stage2.py \
  --candidate experiments/runs/zenodo_22652_offline_20261123/matched_tasks/task_zenodo_22652 \
  --output experiments/runs/zenodo_22652_stage2_plan
```

The runtime needs an approved official Python 3.12 slim Linux/amd64 image with
its exact platform-manifest digest, no declared volumes, and `/usr/bin/env`,
`/usr/bin/timeout` and `/usr/local/bin/python3` at those paths. The reference
uses only the Python standard library. No custom build or pip install is needed.
The proposed image is the official `library/python:3.12.14-slim-bookworm`
Linux/amd64 platform manifest pinned below. Docker Hub lists 45,443,850
compressed bytes for this manifest. The official build specification points
to the Python 3.12.14 Dockerfile on Debian Bookworm slim. Debian's coreutils
package provides `env` and `timeout`. The first standalone execution passed on
24 November 2026. The private receipt and results are recorded in the
[experiment log](EXPERIMENT_LOG.md#2026-11-24--zenodo-22652-standalone-stage-2-reference-rehearsal).
[Docker Hub tag metadata](https://hub.docker.com/v2/namespaces/library/repositories/python/tags/3.12.14-slim-bookworm) · [Official build manifest](https://github.com/docker-library/official-images/blob/0e9b3e128d9661a728655f72526cfe3a8ef8f2c9/library/python#L165) · [Dockerfile](https://github.com/docker-library/python/blob/688a0b86bb44289df16a363e9f41d90514c1a5f9/3.12/slim-bookworm/Dockerfile) · [Debian coreutils file list](https://packages.debian.org/bookworm/amd64/coreutils/filelist)

The commands below document the pull, inspection and rehearsal. A future
repetition would require separate approval and a fresh output directory. The
cached D3-Gym benchmark images contain private benchmark assets and are excluded.

```bash
image='docker.io/library/python@sha256:1aaa65a85fda306ffb8b910824d4e93bdce61e212c7e87168123ea3073b41a1a'
mkdir -p .local
docker_config=$(mktemp -d "$PWD/.local/stage2-docker-config.XXXXXX")
docker --config "$docker_config" --host unix:///var/run/docker.sock pull --platform linux/amd64 "$image"
docker --config "$docker_config" --host unix:///var/run/docker.sock image inspect \
  --format '{{.Id}} {{.Os}}/{{.Architecture}} {{json .RepoDigests}} {{json (index .Config "Volumes")}}' \
  "$image"
python scripts/rehearse_zenodo_22652_stage2.py \
  --candidate experiments/runs/zenodo_22652_offline_20261123/matched_tasks/task_zenodo_22652 \
  --output experiments/runs/zenodo_22652_stage2_docker_01 \
  --image "$image" --execute
```

The runner checks the local image digest, platform and immutable image ID with
pulling disabled. It mounts only the trusted program and kinematics JSON read
only, plus a separate writable results directory. The container uses the local
non-root user and group, a read-only root, no network, no added privileges or
host home, token, or socket mounts. Limits are one CPU, 128 MiB RAM with no
extra swap, 16 PIDs and a 64 KiB per-file output cap. The in-container timeout
is 15 seconds, and the attached Docker client deadline is 20 seconds. The
runner verifies the actual bind inventory, network mode and root filesystem
setting from Docker before it starts the container. It requires exit code zero
and confirms the container was removed before accepting any output. Client
errors or `Ctrl+C` trigger a bounded daemon-side removal attempt limited to the
run's label. The receipt records unconfirmed cleanup. A hard kill or daemon
failure can prevent host-side cleanup, including for a container that was
created but never started.

`stage2_rehearsal.json` records the candidate and per-file hashes, verifier and
protocol hashes, image identity, commands and tolerances. A completed run adds
the inspected container settings and ID, exit code, absence check, elapsed
time, output size and hash, and comparison of all 15 quantities with
both the independent scalar oracle and the frozen pilot values. The oracle and
the SYNTHETIC positive, wrong, malformed and missing controls stay outside
the container. A fresh plan without execution remains `NOT_RUN`. The completed
standalone run leaves D3-Gym creation and notebook replay `NOT_RUN`.

### Reuse the verified Stage 2 result after Stage 1

1. Require a real Stage 1 receipt with the accepted `0/0/1` verdict from the
   strict parser, its raw response hash, and its frozen envelope and five-file
   hashes. A rejection, a malformed response or a SYNTHETIC receipt stops the
   handoff.
2. Match the candidate index and each file hash against the Stage 2 receipt
   recorded in the experiment log. Confirm that receipt's checksum, `PASS`,
   exit code `0`, confirmed removal and both `15/15` comparisons. Read the
   saved Stage 2 `pred_results/kinematics.json` and require the recorded
   SHA-256 `e2c8f62fbe2b90ba13dea07f2f285e45d64e8f3b77025610d953e0cf08ac11bb`.
   Stop on any mismatch and preserve both original receipts.
3. In a fresh private curator run directory, copy the accepted candidate into
   `step2_executed/task_zenodo_22652/`. Place identical output bytes at
   `pred_results/kinematics.json` for Stage 3 and
   `benchmark/eval_programs/gold_results/kinematics.json` for Stage 4 within
   that task. Verify both copies against the recorded output hash. Record the
   two source receipt hashes, destination hashes and `REUSED_VERIFIED_REFERENCE`
   in the handoff receipt. Start an authorized Stage 3 from `step2_executed/`.
   This reuses the reference without executing `gold_program.py` again.

### Minimum Stage 3 and Stage 4 requirements

| Stage | Minimum input, call budget and acceptance |
| --- | --- |
| 3. Judge | One separately authorized curator call for the instruction, input-only preview and verified `pred_results/kinematics.json`. Require strict `parse_judge_response` JSON with a boolean verdict, reason and finite confidence in `[0, 1]`. Preserve raw response and input hashes. Advance only on `valid: true`. The judge supplies a plausibility verdict. The independent oracle supplies scientific verification. |
| 4. Planner and coder | Two separately authorized curator calls. The planner sees the instruction, preview, output names and hash-bound gold JSON. The coder sees that context and the accepted plan. Keep the returned Python private, inspect it statically, and require the pinned `eval()` interface and relative result paths. Approve an offline, no-network execution boundary before running generated code. |
| Evaluator acceptance | In isolation, accept independently computed correct values and an in-tolerance perturbation. Reject an out-of-tolerance value, wrong schema or frame order, malformed JSON, duplicate keys, nonfinite numbers and missing output. Freeze the tested script, fixtures, tolerances and decisions. A nonempty script alone is insufficient. |

Record stage-specific authorization, model, input and output hashes, attempted
calls, and usage or cost. Reference data and generated evaluation code stay in
the curator branch of the experiment. Simo's Codex CLI workflow remains a
separate transport with its own evidence.
[D3 creation audit](D3_WORKFLOW_AUDIT.md) · [Isolation protocol](ISOLATION_PROTOCOL.md)

Estimate recovery with a separate probability sample. Before inspecting
individual outcomes, freeze the SQLite/schema hashes, versioned SQL, sample
size, seed, and rule for selecting distinct notebook IDs. Define an archived
failure population such as active attempts with no clean completion flag.
Record frame counts. If stratifying by failure mode, define exclusive group
assignments and sampling fractions before selection. Track rights/availability
and execution blockers for sampled IDs without replacing those IDs.

Measure two notebook-level endpoints on the frozen sample: successful recovery
of at least one predeclared scientifically verified output, and conversion of
at least one such output into a D3 task that passes independent controls.
Report each endpoint over the sampled failures, report conversion conditional
on verified recovery, and retain full-notebook and slice recovery separately.
Use design weights and intervals suited to the recorded sample. If outcomes
are unresolved, report the unresolved count and bounds that count these
outcomes first as failures and then as successes. Report costs and failure
reasons by intervention. The purposive integration case and the three
source-inspection cases do not estimate the corpus rate. The estimate is
`NOT_RUN`.

## Initial metadata sample — 18 November 2026

After the approved database inspection, select the smallest notebook ID in each
of three historical failure classes, with `skip=0`, a nonempty notebook and no
explicit skipping reason. There is no license filter. This is a deterministic
convenience sample for investigation, not a representative recovery-rate sample.
Exact SQL, repository commits, paths, publication DOIs, recorded source SHA-1,
cell counts and historical flags are in the
[aggregate receipt](../reports/zenodo-20261118/cohort-audit-v4.json).

| Class | Notebook ID / repository | Recorded Python | Code cells | Recorded repository license |
|---|---|---|---:|---|
| Dependency installation (`mode=3`, `processed=0`) | 18 / draeger-lab/pymCADRE | 3.7.4 | 16 | gpl-3.0 |
| Missing data (`FileNotFoundError` or `IOError`) | 1727 / dvdylus/read2tree_paper | 3.10.0 | 11 | NULL / UNKNOWN |
| Timeout (E_TIMEOUT bit set) | 242 / rionbr/CANA | 3.7.7 | 12 | mit |

Candidate 242 is particularly useful for verifier review: its stored reason is
NULL and diff_count is zero, but its flags include TIMEOUT. These are upstream
observations, not a newly measured failure. Historical duration fields in the
receipt must not be presented as our runtimes.

The recorded source SHA-1 is not an independently verified original `.ipynb`
SHA-256. Original notebook bytes, imported-module inventory, external input
inventory, exact dependency versions, data rights and environment reconstruction
remain unverified. No code-cell extraction was promoted to a standalone task.
Review original files and rights before freezing the actual execution pilot.


## Pinned source inspection — current follow-up, 18 November 2026

All three original notebook files are now retrieved at the archived repository
commits and verified against the corresponding Git blob SHA-1. Raw-file SHA-256,
kernel metadata, cell counts, dependencies, file reads and static parse findings
are in [the source audit](../reports/zenodo-20261118/notebook-source-audit-v2.json).
Raw notebooks and stored outputs remain private; none was executed.

ID 18 has an unterminated CSV filename string in its first code cell. Removing
one quote makes that cell AST-parse, but is only a static repair probe. Its pinned
setup.py also lists the standard-library os module as an installation requirement
and a pmCADRE_code package path; dependency failure causality is not reproduced.
ID 1727 reads unavailable absolute author-machine paths and uses r2t without a
prior textual definition. Its complete pinned tree has no license file. ID 242
uses CANA 0.2.0, Cython extensions and unpinned scientific dependencies, plus
potentially expensive attractor/brute-force searches. Its repository MIT license
does not independently establish biological-data rights.

No sample substitution occurred. Environment reconstruction, baseline execution,
recovery execution and scientific-output comparison remain NOT_RUN. Successful
source retrieval and syntax parsing are not notebook recovery results.

## Objective 3 — one-shot HTTPS and verified reference handoff

Public provider documentation was checked on 27 November 2026. The current
authorization covers offline preparation. Live Stage 1 is blocked. The
checkout contains the frozen request and synthetic receipts. It has no
verified API project binding, billable input-token upper bound, or issued
reservation enforcing the USD 0.01 cap for this request.

| Route | Endpoint, model and remaining blockers |
| --- | --- |
| **OpenAI API, offline preflight** | `POST https://api.openai.com/v1/chat/completions` with the proprietary snapshot `gpt-5.4-mini-2026-03-17` and an authorized API project bearer key scoped to Chat Completions. Confirm snapshot entitlement, billing, the five-file disclosure, project retention and the spending control below. ChatGPT subscription billing is separate. [Model and rates](https://developers.openai.com/api/docs/models/gpt-5.4-mini) · [Chat schema](https://developers.openai.com/api/reference/resources/chat/subresources/completions/methods/create) · [Keys](https://developers.openai.com/api/docs/guides/api-keys) · [Billing](https://help.openai.com/en/articles/9039756-managing-billing-for-chatgpt-and-the-api-platform) |
| **Alibaba Model Studio, conditional** | The hosted `qwen3-32b` retired on 10 October 2026. The `qwen3.6-27b` alternative uses `POST https://{WorkspaceId}.ap-southeast-1.maas.aliyuncs.com/compatible-mode/v1/chat/completions` with a Singapore pay-as-you-go workspace bearer key. Confirm exact workspace and account access, served revision or explicitly record alias-only identification, approve the same files and standard inference retention up to 30 days subject to exceptions, and approve a separate cost control. Rates are USD 0.60 input and 3.60 output per million tokens with no free quota. The non-thinking wire mapping still needs its own offline test. Token Plan automation is excluded. [Retirement](https://www.alibabacloud.com/en/notice/model_studio_notice_on_the_postponed_retirement_of_selected_legacy_models_7d0) · [Chat schema](https://www.alibabacloud.com/help/en/model-studio/qwen-api-via-openai-chat-completions) · [Rates](https://www.alibabacloud.com/help/en/model-studio/model-pricing) · [Retention](https://www.alibabacloud.com/help/en/model-studio/data-retention-policy) |
| **Bedrock, upstream default retired** | Pinned Stage 3/4 uses `us.anthropic.claude-sonnet-4-20250514-v1:0` on AWS Bedrock Runtime. AWS lists end of life on 14 October 2026. A replacement such as `eu.anthropic.claude-sonnet-4-6` via `https://bedrock-runtime.eu-central-2.amazonaws.com` and the Converse API requires a lab AWS identity with invocation and model access, approval of cross-region processing and retention settings, and a quote for the selected region and tier with an enforced budget. Stage 1 would need a separate adapter. [Pinned model](https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-anthropic-claude-sonnet-4.html) · [Replacement and routing](https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-anthropic-claude-sonnet-4-6.html) · [Access](https://docs.aws.amazon.com/bedrock/latest/userguide/model-access.html) · [Retention](https://docs.aws.amazon.com/bedrock/latest/userguide/data-retention.html) · [Pricing](https://aws.amazon.com/bedrock/pricing/) |
| **Codex CLI, separate treatment** | The team patch uses its own CLI session and provider configuration. The authorized programmatic endpoint, exact model, payload egress and per-attempt billing remain unverified for this candidate. Local command availability and CLI session controls do not establish a one-request provider budget. [Team adapter](../patches/d3_gym/README.md) |

### Freeze and approve the Stage 1 request

The archived body is 8,191 bytes, with SHA-256
`2913c5817ca3bf6b814e9764e78a86d66c025ab06ba61d0de5a4a5627e576158`.
It has two text messages. The `system` message carries the pinned rubric and
tool-free note, and the `user` message carries the five named candidate files
including the curator reference program. The reference output, original
notebook, oracle and evaluator are outside this disclosure. The other fields
are the pinned `model`, `stream: false`, `reasoning_effort: "none"`,
`service_tier: "default"`, `store: false`, `n: 1`, and
`max_completion_tokens: 512`. There are no tools. OpenAI lists this snapshot
for Chat Completions. The generic schema includes `system`, and the API
reference directs newer models to use `developer` for instructions. The
frozen role's live behavior is unverified. Confirm support or freeze and
approve a new body with the documented role before counting and sending it.
[Model card](https://developers.openai.com/api/docs/models/gpt-5.4-mini) · [Chat request and message roles](https://developers.openai.com/api/reference/resources/chat/subresources/completions/methods/create)

The transport primitive targets one TLS host and path, verifies TLS through
the local trust store, follows no redirects, sets a 15-second socket timeout,
caps the response at 32 KiB and makes no automatic retry. Its unit test uses a
fake connection. A future caller also needs an outer wall-clock deadline.
The decoder requires the exact reported model and one normally finished
assistant text choice. Provider token usage is collected after a response.
The Stage 1 runner currently permits offline preflight and synthetic
callbacks. It rejects live arguments before any credential read or send.

Confirm the candidate attribution and approve disclosure of the exact
files. OpenAI documents no training use by default unless the organization
opts in, standard abuse monitoring retention of up to 30 days subject to
exceptions, and prompt caching rules. The body sets `store: false` for
opt-in storage and leaves prompt-cache retention unspecified. Obtain the
specific project's retention, sharing and any residency settings from its
administrator before approving egress. Default behavior is insufficient to
establish Zero Data Retention on that project.
[OpenAI data controls](https://developers.openai.com/api/docs/guides/your-data) · [Prompt caching](https://developers.openai.com/api/docs/guides/prompt-caching) · [Candidate license and provenance](../experiments/track_b_notebook_22652/README.md)

### Verify the project spend and token bounds

- **Project evidence.** Ask the authorized API owner for a dated, redacted
  extract of the intended organization and project, exact model availability,
  the approved credential's endpoint scope and project binding, project
  retention and data sharing, account tier and active billing, currency, and
  organization and project spend settings. The owner's dashboard or the
  read-only admin endpoints `GET /v1/organization/projects/{project_id}/spend_limit`,
  `/model_permissions` and `/data_retention` can establish configuration.
  A monthly `threshold_amount` of 1 represents one cent. Even a returned
  `enforcement.status` of `enforcing` establishes monthly configuration
  only. The model card lists no Free-tier
  access and public availability does not confirm access for a particular
  key. No authenticated check was performed.
  [Project spend-limit response](https://developers.openai.com/api/reference/typescript/resources/admin/subresources/organization/subresources/projects/subresources/spend_limit/methods/retrieve) · [Project administration API](https://developers.openai.com/api/reference/typescript/resources/admin/subresources/organization/subresources/projects) · [Model access checks](https://developers.openai.com/api/docs/guides/rate-limits)
- **Per-request enforcement.** OpenAI's hard monthly setting blocks after
  tracked usage propagates and can overshoot. Prepaid balances can also
  overshoot. Rate limits and spend alerts do not reserve money. The prior
  approval schema bound an endpoint, model and request hash, with two
  operator-supplied reference strings. It had no project ID, authenticated
  reservation, or billable input bound. The local exclusive marker controls
  replay for that reference within this checkout.
  [Spend limits](https://developers.openai.com/api/docs/guides/spend-limits) · [Prepaid cutoff behavior](https://help.openai.com/en/articles/8264644-setting-up-and-managing-prepaid-api-billing)
- **Input bound.** The archived 8,191 bytes measure the escaped HTTP body.
  A provider counts the rendered messages, which include message framing
  and may include provider-added content. The proposed 8,192 input tokens
  are a budgeting assumption. The API request controls up to 512 generated
  tokens including reasoning, and `usage.prompt_tokens` arrives after
  inference. Local string tokenization or the published context window
  provides no request-specific billable guarantee at this budget. OpenAI
  documents `POST /v1/responses/input_tokens` for Responses inputs. It
  requires authorization and sends the inputs to OpenAI. A Responses count
  cannot establish the bound for this Chat Completions body.
  [Chat token fields](https://developers.openai.com/api/reference/resources/chat/subresources/completions/methods/create) · [Token counting API](https://developers.openai.com/api/docs/guides/token-counting)
- **Required reservation.** At USD 0.75 input and USD 4.50 output per
  million tokens, 8,192 input and 512 output would cost USD 0.008448 in
  uncached standard-tier tokens. The amount is conditional and excludes
  charges such as tax. To enable the call, obtain a conservative billable
  input bound for the approved route and a trusted external controller that
  binds the payer/project, exact wire hash, endpoint, snapshot, prices,
  token limits and all-in USD maximum. The controller must reserve the
  amount atomically before dispatch and enforce one attempt using an
  exclusively controlled credential. Verify the issued reservation and
  rejection of replay or over-budget requests without inference. A model
  timeout or ambiguous send consumes the attempt.
  [Model rates](https://developers.openai.com/api/docs/models/gpt-5.4-mini)

The shortest route is an existing project-owner-controlled endpoint or
gateway that already provides this evidence. If the owner cannot establish a
Chat Completions bound, the documented alternative is to freeze a new
stateless Responses payload, obtain separate egress and credential approval
for the token-count request, and bind its result to the new request and
reservation. Review pricing and retention for both operations. This
alternative requires a new encoder/decoder test and has no live evidence.

Regenerate the preflight from the existing envelope in a fresh ignored
directory. The preflight records both the input bound and verified cap as
`null`.

```bash
envelope=experiments/runs/zenodo_22652_stage1_api_preflight_20261124_final/request.json
python scripts/run_zenodo_22652_pinned_stage1.py \
  --envelope "$envelope" --output experiments/runs/zenodo_22652_stage1_openai_preflight_review
```

After a separately authorized and accepted real Stage 1, keep the
controller's reservation and settlement evidence, raw response, request ID
when present, completion ID, reported model and service tier, token counts,
hashes and pinned filter result in the private run directory. Keep actual
billing `null` until known. Pass the trusted Stage 1 receipt hash to the
handoff command.

```bash
stage1_run='<private Stage 1 run directory>'
sha256sum "$stage1_run/stage1_receipt.json"
stage1_receipt_sha256='<reviewed SHA-256>'
python scripts/run_zenodo_22652_followup.py \
  --stage1-run "$stage1_run" --stage1-sha256 "$stage1_receipt_sha256" \
  --output experiments/runs/zenodo_22652_handoff_01
```

### Continue after real acceptance

The handoff validates the raw accepted response, pinned filter summary,
accepted candidate inventory and all five hashes, archived receipt checksum,
container outcome and both independent comparisons. It recreates
`step2_executed/task_zenodo_22652` with the same 605 bytes at both
`pred_results/kinematics.json` and
`benchmark/eval_programs/gold_results/kinematics.json`. The handoff receipt
identifies the archived execution as a reused verified reference. It remains
a standalone Stage 2 execution, with no new Stage 2 run.

The offline integration loads `judge_results.py::evaluate_task` and
`generate_eval_scripts.py::process_task` from the pinned Git objects and
uses the pinned file utilities. Stage 3 inspects the instruction, input
preview and `pred_results` and stops on rejection or invalid JSON. Stage 4
uses the instruction, preview, expected filename, gold-result bytes and
planner text. Its output is `step4_final/task_zenodo_22652/eval_script.py`.
The exact-candidate tests require the local pinned Git objects, five-file
candidate, frozen Stage 1 envelope and archived Docker receipt and output.
The injected completion boundary is mock-only. It disables upstream
provider imports, returns null usage, and emits `TESTED_SYNTHETIC` receipts.
The tested call sequence is a judge, then a planner and coder on acceptance.
Before a real continuation, integrate an authorized, single-attempt
transport for each call and record real receipts. Freeze the exact judge
body for the text-content message array, then the planner body on judge
acceptance, then the coder body after the planner text is available. Approve
the additional disclosure of the verified output and planner text, check
message roles, apply stage-specific input, output and response byte bounds,
and reserve each call before dispatch. The Stage 1 attestation, token budget
and response cap do not cover these payloads. The upstream OpenAI wrapper
has automatic retries.

Run the generated evaluator only after approval of the curator boundary and
the prespecified acceptance controls. [Evaluator execution design](ISOLATION_PROTOCOL.md#zenodo-22652-generated-evaluator-acceptance)
