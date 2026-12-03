# Current execution update — 18 November 2026

Task_95 private eval is TESTED_REAL under nonroot/read-only limits. Its digest-bound text parser and trusted-control role are implemented. Native run_and_eval output hash/verdict match for the trusted reference. Real agent launcher/transport remain absent.

See [verified real results](TASK95_REAL_RESULTS.md) and [current status](STATUS.md).

---

## Historical observations and earlier protocol (retained)

The text below records the state before the current execution update. Statements
about missing Docker/images or unrun task_95 controls are historical. Current
authorization comes from the user, not this manual runbook.

# Integration audit — supervisor requirements and production boundary

Implemented milestone: private evaluation of frozen predictions after the solver
has stopped. D3 validation remains **TESTED_SYNTHETIC**; no real D3 score is
available. The approved real corpus was inspected and queried on 18 November;
see [funnel evidence](FUNNEL_ANALYSIS.md). Existing modules were extended.

| Requirement | Current functionality | Missing for a real experiment |
|---|---|---|
| Solve 1–2 D3 tasks using public inputs only | Controlled export and a separate pinned solver-image plan | Audited gold-free image, fresh launcher, model transport outside the tool sandbox, model/budget approval |
| Execute and score independently | Frozen hashes, private eval process, logs, timeout and cleanup | Docker/local image, nonroot compatibility and reviewed verdict contract; real run_and_eval NOT_RUN |
| Reproduce task creation | Upstream audit and prepared command | Real matched_tasks, isolated environment and compatible engine; all four real stages NOT_RUN |
| Claude wrapper or Codex investigation | Mock respond contract and Codex command plan | No production CLI wrapper connected to the workflow; Claude absent, substitution needs agreement |
| Load db.sqlite and explain the funnel | Verified real DB, 24 tables, hash-bound SQL gives 27,271/1,203/879; timeout discrepancy quantified | Antonio's original SQL/timeout policy and license allowlist remain unresolved |
| Historical pinning and cell recovery | Static AST audit and numeric comparison | Environment reconstruction, isolated execution, real sample and human review not performed |
| Literature and communication | Targeted Kohler notes and updated slides | New execution/recovery measurements and real annotations absent; nothing sent/published |

## Available evaluation lifecycle

`scripts/d3_lifecycle_demo.py` runs the project's inspected authored solution.
Separate processes execute and evaluate; the evaluator receives the private
reference only after outputs are frozen. Docker is simulated. This demonstrates
neither an OS read boundary nor compatibility with a real image.

The production path in `d3/evaluator.py`:

- requires approval and a local digest; REAL also requires a matching task tag,
  public-input boundary and solver-termination attestation; simulated transports
  cannot produce REAL evidence;
- rejects private output paths under the solver inputs and mounts only frozen
  predictions read-only, without running solution code in the gold image;
- disables networking and uses nonroot/read-only execution, CPU/memory/PID/tmpfs/log
  limits, a bounded wait and ownership-labelled container removal after errors;
- preserves JSON/stdout/stderr and separates exit status from verdict. Without a
  reviewed contract, `evaluation_pass=null`,
  `verdict_status=BLOCKED_UNVERIFIED_FORMAT`, and CLI exit 2 prevent an implicit pass.

`json_v1` is our fixture contract, not an asserted D3 entrypoint contract. GitHub
search for run_and_eval found the README only. Real image permissions, dependencies,
task tag/digest and verdict format remain to be verified. `run_and_eval` executes
solution code in an image containing gold. The separate path instead uses the
README's `eval` mode for precomputed predictions. Disclose this difference to Antonio.

Syntax was checked against primary Docker documentation on 16 November 2026:
[create](https://docs.docker.com/reference/cli/docker/container/create/),
[start](https://docs.docker.com/reference/cli/docker/container/start/),
[wait](https://docs.docker.com/reference/cli/docker/container/wait/),
[rm --force](https://docs.docker.com/reference/cli/docker/container/rm/).
Forced removal also terminates a running container. Local Docker execution remains
NOT_RUN. The [cp documentation](https://docs.docker.com/reference/cli/docker/container/cp/)
describes tmpfs limitations; this path retains frozen host predictions and captures
logs before removal, without claiming to copy a stopped tmpfs.

## Corpus readiness without invented SQL

`python scripts/corpus_readiness.py --profile` now succeeds on the approved local
database and records integrity, schema and counts. A checkout without the ignored
database still returns exit 2 / `BLOCKED/MISSING_DATABASE` without downloading.
The three observed-schema definitions contain `definition_id`, `definition_version`, `schema_sha256`,
`database_sha256`, `database_provenance_url`, `evidence_type=REAL`, and documented
SQL stages returning `notebook_id`. Hashes are checked before analysis.

Use the verified extracted artifact's database hash. A stable export without
active WAL/journal files is required. Reads are transactional; changes are
rejected; duplicate rows and denominators remain explicit. Mixed ID types are
rejected. Version 1 of `miniature_funnel.json` remains strictly SYNTHETIC.

Proposed first scientific experiment after approval: one real task, an audited
solver image, one bounded fresh session, frozen outputs and independent evaluation.
In parallel, review the measured timeout discrepancy and license definitions with Antonio.
