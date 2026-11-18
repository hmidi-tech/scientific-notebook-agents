# Current execution update — 18 November 2026

No Apertus/model call occurred. Task_95 trusted evaluation and verdict parsing now have real evidence; scientific acceptance, rights, gold-free solver provisioning and approved model transport remain blocked.

See [verified real results](TASK95_REAL_RESULTS.md) and [current status](STATUS.md).

---

## Historical observations and earlier protocol (retained)

The text below records the state before the current execution update. Statements
about missing Docker/images or unrun task_95 controls are historical. Current
authorization comes from the user, not this manual runbook.

# Apertus evaluation protocol — model-independent preparation, NOT_RUN

Accessed 17 November 2026: [Apertus project](https://apertus-ai.org/),
[CSCS Apertus 1.5 announcement](https://www.cscs.ch/science/computer-science-hpc/2026/apertus-15-building-the-next-generation-of-open-ai-infrastructure),
and [CSCS inference API documentation](https://docs.cscs.ch/services/inference/api/).
Apertus is a model family developed through the Swiss AI Initiative involving
EPFL, ETH Zurich and CSCS. An announcement or documentation example does not
establish account access or an exact available model ID. Current model ID,
endpoint access, credentials, quota and spend permission are UNKNOWN.
The project homepage and announcement show different release-date labels; no
release-date inference is needed for this protocol.

## Connection after explicit authorization

CSCS documents project-level eligibility and a project inference resource before
key creation. Its documented base URL is `https://api.inference.cscs.ch/v1`.
An approved trusted control process may query `/v1/models` and
record the exact returned model identifier, provider, deployment/revision if
available, context/tool support, access terms and retrieval timestamp. Account
eligibility and credential route must first be confirmed with the user/CSCS.
No active API, credentials or inference was used in this session. Never log keys,
copy host credential directories, or infer access from a public example name.

Reuse `agents.backends.Backend.generate` / `BackendResponse` for a thin model
adapter. The existing mock and D3 tuple adapter are engineering controls, not a
production Apertus adapter. A complete coding harness must implement conversation
state, explicit tool calls, response parsing, bounded shell/file operations,
stopping rules and output capture. Actual model transport and tool-loop isolation
are not implemented or claimed tested. Provider token/cost/seed fields remain
null where unavailable, not zero or guessed equivalents.

## Separation and lifecycle

`prepare_task -> provision_solver -> run_agent -> collect_artifacts ->
freeze_submission -> trusted_evaluate -> validate_verdict -> save_receipt -> clean_up`

| Transition | Existing component / gate |
|---|---|
| Prepare | Registry and existing TaskManifest/exporter verify allowlists, rights, paths and hashes; current real candidates BLOCKED |
| Provision | Existing OCI command plan; separate audited gold-free image and enforced read boundary required; NOT_RUN |
| Agent | Backend protocol/mock exists; real launcher/transport remain disabled pending authorization and isolation |
| Collect/freeze | Existing submission hashes and link/size checks; solver termination required before private scoring |
| Evaluate | Separate private lifecycle with limits/log capture/owned cleanup; only TESTED_SYNTHETIC |
| Verdict | Fixture json_v1 is not a D3 contract; reviewed task/image parser required |
| Receipt/cleanup | Keep source, environment, model/harness, sealed hashes, verdict, uncertainty and failures; retain logs before cleanup |

The trusted model transport owns approved credentials outside the untrusted tool
sandbox. Only allowlisted public instruction/data/previews and public tool
observations may leave for inference after data-egress approval. Task code has
network none; do not mount home, repository, Docker socket or original D3 image.
The current gold-exposed research session cannot become a blinded solver session.
An audited proxy/control plane is a proposal, not an implemented security boundary.

## Fair comparison and receipts

Freeze harness revision, prompt assembly, allowed tools, dependencies, dataset
hashes, context limits, sampling settings, total model/tool calls, token/wall-time
budgets, retry policy and spending cap before comparing models. Incompatible tool
interfaces or absent controls must be disclosed rather than described as parity.
Task environments and evaluator revisions must be identical across compared runs.
Use the [pilot endpoints and controls](BENCHMARK_METHODS.md); task acceptance comes
before agent success.

Each actual run needs task ID/revision/source commit, public bundle/dataset hashes,
private-side evaluator revision, image digest/architecture/runtime, resource and
network configuration, model/provider/inference settings, harness ID/revision,
seed/temperature/token/tool/time/spend caps, UTC start/end, exit codes, retries,
stdout/stderr artifact hashes, frozen solution/prediction hashes, parser version,
verdict/score/uncertainty, rights/reviewer evidence and failure taxonomy. Private
receipt fields never enter solver descriptors. Null means unknown, NOT_RUN means
not attempted. Infrastructure compatibility is not an Apertus performance result.
