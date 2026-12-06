# Swiss AI research-platform inference backend

A minimal OpenAI-compatible adapter for the EPFL/CSCS Swiss AI Research
Platform, wired into the existing unattended-synthesis abstraction
(`scripts/zenodo_factory_synthesis.ModelBackend`). It is an **experimental
backend**: Codex remains the official independent solver until Antonio
approves an alternative, so Swiss AI candidates are labelled and treated as
experimental backend results.

## What it is

* `scripts/zenodo_swissai_backend.py` — a focused HTTP client over `requests`:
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
| `DEPENDENCY_MISSING` | `requests` not importable |

A cache hit, a genuine subprocess invocation (CLI backend) and a provider
response stay distinguishable because the CLI path and the HTTP path are
separate `ModelBackend` branches, and the backend records the transport's last
outcome in `stats["last_outcome"]`.

## Credentials

The key is read from the environment by the client at call time. It is never
passed on a command line, never written to the response cache, never placed in
the prompt payload, and never committed. The adapter is deliberately
unauthenticated inside the Kiro research session; it was implemented and tested
entirely offline with a mocked `requests.post`.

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
