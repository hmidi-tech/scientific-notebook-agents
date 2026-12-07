# Swiss AI research-platform inference backend

A minimal OpenAI-compatible adapter for the EPFL/CSCS Swiss AI Research
Platform, wired into the existing unattended-synthesis abstraction
(`scripts/zenodo_factory_synthesis.ModelBackend`). Swiss AI candidate records
identify the model backend. Independent Stage H solving on SCITAS requires the
protocol approval from Antonio and Simo.

## What it is

* `scripts/zenodo_swissai_backend.py` provides an HTTP client with a standard-library
  transport on the existing Jed runtime:
  * configurable model id and base URL (default
    `https://api.swissai.svc.cscs.ch/v1`);
  * environment-only authentication via `SWISSAI_RESEARCH_API_KEY`;
  * thinking enabled or disabled through
    `chat_template_kwargs={"enable_thinking": <bool>}` (default **off**, because
    thinking returns `null` final content and we need structured JSON);
  * configurable `max_tokens` and `timeout`;
  * structured JSON validation (the parsed body must carry a `recipes` array);
  * a typed `SwissAIOutcome` for every attempt.
* `make_transport(config)` returns a callable the `ModelBackend` uses as its
  inference transport, reusing the content-addressed cache, the file-locked
  single-call budget ledger, request/token accounting, resume, and the
  structured-proposal validation already in `ModelBackend`.

## Failure modes are distinct, never faked

Each attempt resolves to exactly one terminal kind. None is ever silently
turned into an empty scientific proposal:

| Kind | Meaning |
|---|---|
| `OK` | valid completion with non-empty content |
| `MISSING_CREDENTIALS` | `SWISSAI_RESEARCH_API_KEY` absent (explicit failure) |
| `MISSING_ARGUMENT` | empty `messages` (explicit failure) |
| `TRANSPORT_FAILURE` | connection/TLS/DNS/read-timeout |
| `HTTP_ERROR` | provider returned status ≥ 400 |
| `INVALID_JSON` | body or model content was not usable JSON |
| `EMPTY_COMPLETION` | no choices, or null/blank final content |
| `TOKEN_BUDGET_EXHAUSTED` | `finish_reason == "length"` |
| `INPUT_CONTEXT_TOO_LARGE` | serialized prompt exceeds the configured byte ceiling; no API request is sent |

A cache hit, a genuine subprocess invocation (CLI backend) and a provider
response stay distinguishable because the CLI path and the HTTP path are
separate `ModelBackend` branches, and the backend records the transport's last
outcome in `stats["last_outcome"]`.

## Credentials

The key is read from the environment by the client at call time. It is never
passed on a command line, never written to the response cache, never placed in
the prompt payload, and never committed. The adapter is deliberately
unauthenticated inside the Kiro research session; it was implemented and tested
offline with mocked HTTP responses for both transports.

## Model selection

The verified model is `SwissAI-Research/Qwen/Qwen3.8-27B`. Other listed models
are selectable via `--model` (reference set in `KNOWN_MODELS`), including
`CSCS-Inference/Qwen/Qwen3.8-Flash-Next-FP8`,
`CSCS-Inference/zai-org/GLM-5.3`, `CSCS-Inference/zai-org/GLM-5.3-Flash`,
`RCP-AIaaS/moonshotai/Kimi-K3.1-Pro`, `RCP-AIaaS/openai/gpt-oss-120b`. The
backend never iterates over this set and never calls a model it was not asked
to call; per-model request fields can be adjusted via `SwissAIConfig.extra_body`
because the platform does not accept identical parameters for every model.

## Exact commands (run from your authenticated terminal)

One real connectivity smoke test (one tiny request, thinking off):

```bash
export SWISSAI_RESEARCH_API_KEY=...      # set in your shell, not in Git
python -m scripts.zenodo_swissai_backend \
  --model SwissAI-Research/Qwen/Qwen3.8-27B --max-tokens 70
```

One bounded production synthesis tranche (budget-capped, cached, resumable;
reference-validated in isolated Docker; experimental backend):

```bash
export SWISSAI_RESEARCH_API_KEY=...
bash scripts/run_swissai_synthesis.sh \
  experiments/runs/production_five/rights.json 2 \
  SwissAI-Research/Qwen/Qwen3.8-27B 5859 18910
```

`run_swissai_synthesis.sh` checks the env key, `requests`, Docker and the
rights file; runs synthesis with `--backend-provider swissai`; validates each
proposal with the independent oracle and two network-disabled Docker runs; and
incrementally exports validated `UNATTENDED_MODEL` candidates. Re-runs reuse the
cache and bill no new calls for answered contexts.

## Resource constraints

The academic API is not assumed unlimited. The synthesis budget is capped
(`--inference-budget`, 1–200) through the same file-locked reservation ledger
as the CLI backend. No credits are purchased, no quota bypassed, no dataset
published, no training launched.

## SCITAS production integration and approval gate

The Jed worker now uses this existing `ModelBackend` as an opt-in Stage-G
proposal source. It receives only the factory's rights-filtered notebook
analysis and approved dataset schemas; it does not receive dataset values,
gold programs, or evaluator internals. Model recipes share the existing
reference, independent-oracle, eight-control Stage-G, and semantic-dedup
gates. The independent Kuma L40S advisory remains a separate local-model path;
it never proxies Swiss AI. Stage H remains `QUEUE_ONLY`, and this integration
does not modify the 114-task `FINAL_ACCEPTED` ledger.

Live SCITAS synthesis is disabled unless the deployment policy contains a
source-scoped `model_synthesis` block with separate external-inference and
API-budget approval references. The validator pins the model and endpoint to
`SwissAI-Research/Qwen/Qwen3.8-27B` and the verified Swiss AI endpoint. The
API key is never part of policy/configuration files; the Jed submission passes
only `SWISSAI_RESEARCH_API_KEY` (and a fixed `PATH`) to the trusted coordinator.
The Apptainer reference/evaluator path uses `--cleanenv`; the independent Kuma
job remains credential-free.

Proposed first tranche, **for approval only** (not executed):

```json
{
  "model_synthesis": {
    "notebook_ids": [
      21, 2826, 2827, 4253, 4256, 4678, 5859, 5861, 5862, 6270,
      6990, 18910, 18912, 18913, 18914, 19416, 19519, 19661, 19673,
      20779, 20784, 22662
    ],
    "source_scope_sha256": "872fb31ffbcd18f9aa408163c7761abec8a6b33045b71201d1dc3bd3a980332d",
    "max_requests": 24,
    "max_tokens": 2048,
    "timeout_seconds": 120,
    "external_inference_approval_reference": "<separate approval for transmitting this source scope>",
    "api_budget_approval_reference": "<approval for the 24-request ceiling>"
  }
}
```

This inference scope contains 22 notebooks from the approved 26-source release
scope and excludes the four paired-pilot sources, so the required Stage-G pilot
consumes no Swiss AI requests. `source_scope_sha256` must match these exact
sorted source-ID/notebook-hash pairs, and both approvals must explicitly bind
to that hash. The broader inventory reaches 27 only when the two canonical
rights receipts are supplied; notebook 19676 is quarantined from this release
until its source-specific rights receipt is verified. Pending-data-rights and
no-license sources remain excluded. The 879 catalog entries and 384 identified
computation opportunities are discovery records, not blanket authorization to
acquire, transmit, or execute source content.

The controller enforces at most **24 cumulative reserved requests** per new
campaign, **2,048 output tokens per request** (at most 49,152 output tokens),
a **16 KiB serialized input-context limit per request**, and a 120-second
request timeout. Reservations and successful response caches persist across
resumes; the ceiling cannot be raised in place. Actual input/output token usage
is reported when the provider supplies it, otherwise it remains
`NOT_REPORTED`. No production credential was accessed, no live request was
sent, and no remote deployment or Slurm submission was performed while
preparing this approval proposal. Offline tests use dummy credentials only.
No monetary rate or CHF total is assumed; the API owner must confirm quota and
billing terms when approving the token/request limits.

After approval, deploy the changed, checksum-pinned code as a **new release**
(never modify `intake-03` in place), revalidate its manifest and policy on Jed,
and launch a campaign capped at 72 cumulative hours, up to 8 Jed CPUs/16 GiB,
and one Kuma L40S. The Swiss AI ceiling is 24 cumulative reserved requests at
up to 2,048 output tokens each (49,152 total), with a 16 KiB serialized input
limit and 120-second timeout. The source-scope and inference ledgers remain
immutable across resumes; do not raise or reset either budget. No CHF rate is
assumed: obtain provider billing/quota approval before enabling the key.

## Activate a verified SCITAS tranche

Sign in to Swiss AI Serving to confirm the account's available budget and any
rate limit for the selected model. The service applies per-user or institutional
limits. Record the verified account allowance and the exact source-scope
authorization in the private deployment and production policies. The configured
campaign ceiling must fit the verified allowance. Keep the key out of both
policies. [Swiss AI Serving FAQ](https://serving.swissai.svc.cscs.ch/faq#are-there-rate-limits-or-usage-budgets)

Intake-09 can reuse the paired scientific evidence from intake-08. Set
`validated_pilot_release` to `intake-08`, `validated_pilot` to
`synthesis-replay-02` and `pilot_report_sha256` to
`01618fc425b818cd3f269069942ec52356b8f2390b990cda77156e08b20f9a53` in the
approved production policy. The launcher checks the exact scientific pipeline,
runtime and source scope before using this receipt. The remaining production
policy fields retain the approved account, scope, CPU and GPU window and
`QUEUE_ONLY` Stage H disposition.

The private intake-09 activation helper verifies the production policy and
Stage G receipt, installs the 24-request model policy after the operator
confirms the account terms, and then prompts for the existing key with echo
disabled. It submits one Jed worker for at most 120 minutes. The complementary
Kuma job uses its own 45-minute window and 24 local advisory reservations.
Run the commands from the operator terminal.

```bash
ssh -t -o 'ControlPath=~/.ssh/scitas-%r@%h-%p' -o StrictHostKeyChecking=yes \
  hmidi@jed.hpc.epfl.ch \
  'cd /home/hmidi/scientific-factory/releases/intake-09 && bash .runtime/activate_swissai_jed.sh' &&
ssh -T -o 'ControlPath=~/.ssh/scitas-%r@%h-%p' -o StrictHostKeyChecking=yes \
  hmidi@kuma.hpc.epfl.ch \
  'cd /home/hmidi/scientific-factory/releases/intake-09 && PRODUCTION_PYTHON=/home/hmidi/scientific-factory/.runtime/jed/bin/python ./production.sh pair _kuma --campaign synthesis-swissai-01 --minutes 45'
```

From the curator checkout, verify the job IDs and request accounting.

```bash
./production.sh pair status --release intake-09 --campaign synthesis-swissai-01
```

If Slurm accepts the allocation, the trusted coordinator gets the key by
environment for that job. The reference sandbox and the Kuma allocation remain
credential-free. For an interrupted Jed allocation, use
`bash .runtime/activate_swissai_jed.sh --resume` on Jed to reuse the same
campaign and its reservation ledger, within the original deadline. The
keyless `--check` option verifies the staged inputs and policy without
submitting a job. At the 7 December activation preparation checkpoint, the
account budget and provider call remained `NOT_RUN`. Stage H is queue-only.
