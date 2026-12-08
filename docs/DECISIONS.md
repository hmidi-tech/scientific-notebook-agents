# Technical decisions — 16–17 November 2026

1. Standard-library runtime, Python >=3.12. Preserve ml26 without installations;
   use existing pytest/Ruff and add no unnecessary dependencies.
2. src/ layout, argparse CLI and JSON configuration. Checkout commands work without
   installing the package into the environment.
3. Ignore real data, raw logs/outputs, environments, host settings and upstream
   snapshots. Share only reviewed small metadata and clearly synthetic evidence.
4. Missing experiments are NOT_RUN, unknown values null. Mock tokens/cost remain
   unknown; the demo makes zero external model requests.
5. The protected non-repository .git directory was initialized through authorized
   execution. No commit: user.name/user.email were absent. No global Git change.
6. Codex planning uses flags observed in codex exec --help. Real generate remains
   disabled pending isolation and approval. Claude is absent; do not execute
   guessed CLI flags.
7. respond compatibility is tested with a mock only; preserve its four-item tuple
   and reject images. No transparent Bedrock/CLI/cost-tracking substitution claimed.
8. SQLite uses mode=ro, query_only=ON, trusted_schema=OFF and bounded queries.
   Funnel counts distinguish notebook IDs from duplicate rows; fixture tables
   are not the Zenodo schema.
9. Numeric comparison is asymmetric with respect to gold; check types/shapes,
   exact integers and categorical fields. Reject NaN/Inf by default and align
   tables only on explicit unique keys. No image evaluator or scientific
   equivalence claim follows from a tolerance check.
10. AST inspection is an imperfect static heuristic. Independence remains
    UNPROVEN; stored outputs are not observed reruns.
11. No scientific funnel plot without real measurements. RL/fine-tuning are
    outside the immediate scope.
12. Allow 10 seconds for terminating transport-test cases; test timeout separately
    with a 60-second sleeper. Preserve exact error-category assertions.
13. Evaluate frozen predictions with eval; do not execute solution code in the
    gold image. Disclose the difference from run_and_eval. Docker cleanup is
    separate from client process-group cleanup.
14. Distinguish IMPLEMENTED, TESTED_SYNTHETIC, TESTED_REAL, BLOCKED and NOT_RUN.
    A passing synthetic check is not a scientific benchmark result.
15. Bind REAL SQL to database/schema hashes, a versioned definition and provenance.
    Never invent production tables or criteria without the actual database.
16. All owned project artifacts use professional English. Conversation with the
    user may remain French. Use University of Basel pending lab confirmation.
17. Prepare an explicit initial-commit list and a manual publication checklist.
    No staging, author-identity configuration, commit or remote operation is
    authorized by preparation alone. Branch-protection policy and actual server
    enforcement must be distinguished.

## Pilot decisions — 17 November 2026

20. Preserve the existing architecture; add a curator registry and guarded adapter
    to TaskManifest/export_solver_inputs, not a parallel runner. Real image path
    mapping and data rights stay unresolved rather than weakening export guards.
21. Pin HF revision 8499689ac98882a7cac9b5ef9e93365cc37df57e; verify X-Revision
    on retrieved rows. Keep complete rows/evaluator strings ignored and preserve
    original instructions separately. Registry files never become solver mounts.
22. Select 95/88/290 provisionally; retain the rejection evidence for 96/291 and
    screened 212. Do not infer evaluator validity from static analysis or metadata.
23. Separate current source inspection commits from unknown D3-packaged commits;
    separate remote tag digests from local availability and proposed from measured
    resources. All dataset rights need separate review.
24. A static script stdout contract is not an image entrypoint contract. Keep the
    production parser disabled; do not implement guessed formats or silently patch
    upstream scoring. Human positive/negative control review precedes acceptance.
25. Preserve historical receipts. Reproducer outputs use new timestamp directories;
    source snapshots record the base commit plus uncommitted state and refuse
    overwrite. No prior run is relabelled as a new scientific experiment.
26. Existing origin/initial commit were observed, correcting earlier current-state
    descriptions. Create only the explicitly requested local feature branch;
    do not stage, commit, push, inspect credentials or change remote access.

## Approved corpus analysis — 18 November 2026

27. Use the existing guarded downloader after explicit user consent. Verify the
    publisher checksum, extract only the selected database, and retain acquisition
    receipts. Static source text needed for semantics stays in ignored raw storage.
28. Extend the existing SQLite/readiness tools for bounded integrity/table counts.
    Bind production SQL to the observed DB/schema hashes; never execute archived
    Python or notebooks. A failed inspection leaves counts unmeasured.
29. Use the archived clean-finish predicate as the primary interpretation. Record
    NULL-reason/zero-difference counts as an exploratory discrepancy diagnostic;
    timeout-marked records are not silently promoted to successful runs.
30. Do not select a license allowlist to match 426. Repository metadata is not a
    determination of notebook/data redistribution rights. Confirm policy with Antonio.
31. Select the lowest notebook ID per three historical failure classes for an
    initial metadata inspection sample. No representative sampling or measured
    recovery claim; original notebook hashes, inputs, rights and isolation are pending.


## Real execution decisions — 18 November 2026

- Reuse approved immutable images; do not reinstall Docker or alter shared Conda.
- Bind task_95 parsing to its reviewed image/evaluator digest. Digest/input/instruction
  evidence replaces the previously required mutable task tag for this exact image only.
- Add an explicit TRUSTED_CONTROL role; never fabricate a terminated solver session.
- Preserve the native evaluator unchanged and report its three observed contract
  acceptances separately from experimental policy disagreements and human labels.
- Disable Docker local-log compression with max-file=1, preserving bounded logs.
- Make the standalone trusted reference compatible with image Python 3.9; record
  the original failed run and verify unchanged prediction hashes after the fix.
- Keep approved task_88/290 work inspection-only; do not infer scientific validity
  from their source/evaluator matches. No raw public package or model attempt yet.
- Retain source-level notebook repair findings as STATIC_SOURCE_INSPECTION, not
  executed recovery. Add ethical risks and AI-use disclosure to the report draft.


## Swiss AI backend and describe repair — 6 December 2026

- Add the Swiss AI research-platform transport as a pluggable `ModelBackend`
  transport rather than a parallel backend, so caching, the single-call budget
  ledger, structured-proposal validation and resume are reused unchanged. A CLI
  command and an HTTP transport are mutually exclusive on one backend instance.
- Read `SWISSAI_RESEARCH_API_KEY` from the environment at call time only. Never
  place the key on a command line, in the response cache, in the prompt payload,
  in logs, or in Git. Implement and test the adapter offline with a mocked
  `requests.post`; the key is intentionally unavailable in the Kiro session.
- Treat Swiss AI as an experimental backend. Codex remains the official
  independent solver until Antonio approves an alternative; Swiss AI candidates
  are labelled `UNATTENDED_MODEL` (genuine) and recorded as experimental.
- Default thinking off (`chat_template_kwargs={"enable_thinking": false}`) for
  structured extraction, because thinking returns null final content. Keep a
  reference set of selectable models; never auto-call every model.
- Fix the batch-05 describe ambiguity structurally: enforce template column
  arity (describe/summary = 1 column; relational templates = 2) in the shared
  oracle path, and make the describe instruction state the single measured
  column and the five-value output width. Invalidate the affected evidence and
  prepare a fresh one-column candidate validated by two isolated Docker runs.
  Do not change the FINAL_ACCEPTED count: the ambiguous task was never accepted
  and the corrected candidate is reference-only until Stage G/H run.


## Swiss AI tranche acceptance and stale-export repair — 6 December 2026

- Accept only candidates that pass every gate with real evidence. For the
  Swiss AI tranche this means per-candidate review of model provenance, data
  rights, scientific relevance and distinctness before Stage G/H, not batch
  acceptance by reference-validation alone.
- Data rights are decided from source evidence, not the recipe's self-reported
  license. The 22606 `Mass` describe tasks use the published Dempster/Winter
  and de Leva body-segment tables (third-party textbook data redistributed in a
  CC BY repo); block them, consistent with the batch-03
  `22606_bsp_mass_fractions` precedent. The 22642 `.mot` tables are author-
  exported OpenSim arm26 model parameters (CC BY), confirmed from the notebook
  source; accept them. Record that the model manifests mislabeled the license
  and `article_doi`; do not propagate those errors.
- Do not inflate counts. The six multi-column `summary`/`describe` proposals are
  ambiguous (one scalar metric over many columns) and are rejected by the
  column-arity rule; they are not split into N single-column tasks. The
  headerless `all.frc` matrix has no establishable schema and stays BLOCKED.
- Spend bounded Codex quota only on eligible, nonduplicate candidates. Here
  that is exactly the two 22642 correlations, solved once each in fresh blinded
  sessions with verified isolation.
- Fix the stale export at its source. The export step must re-validate a stored
  manifest against current recipe rules rather than trust a stale
  REFERENCE_VALIDATED flag, and must honor an explicit invalidation record.
  Added `export_consistency` (export-time arity re-check + `INVALIDATED.json`
  skip) and a ledger-time invalidation skip. Preserve invalidated evidence as
  an audit trail; never reuse an invalidated receipt. Remove the invalidated
  two-column 22604 describe from the committed batch-05 package.


## Source-grounded extraction route (POSEIDON-inspired) — 7 December 2026

- Diagnose the rich-v2 production failure
  (`experiments/runs/rich_production_20261207_050408`: 6 Swiss AI requests, 2
  invalid plans, 0 compiled) as a **scientific dependency-coverage** problem,
  not API or orchestration. The rich-plan context builder fed the model old
  task-specific column *projections*; the model correctly refused notebooks
  whose original computation needs columns those projections dropped (11264:
  `n` and the replicate/context columns; 18923: `cond` and `short_name` split
  across two projections). Fix the input resolution, not the model.
- Add a productive source-grounded route *inside* the existing factory rather
  than a new orchestrator. Reuse the `reviewed_program` template, the factory
  Docker reference, the Stage G evaluator, dedup and the blinded solver
  unchanged. The route resolves the **full original dataset** (every column,
  `projection` omitted) from the checksum-pinned cache and ships
  curator-reviewed, source-derived reference programs extracted from the
  original notebook cells, preserving the source formula, filtering, grouping,
  missing-value policy, units and ordering.
- Re-express each reference in the **standard library only** (even parsing the
  `.xlsx` with `zipfile`+`xml.etree`) because the pinned Docker reference image
  carries no third-party packages. Compute the oracle with an **independent**
  implementation (pandas/scipy, off-host) and cross-check it byte-for-byte
  against the reference before emitting any task, so acceptance never rests on
  oracle sensitivity alone. Reference-program helper constants are inlined into
  their functions so the factory's `selected_program` function-extraction path
  yields a self-contained gold program.
- Keep models to *describe or adapt* a seed; never require them to reconstruct
  the mathematics. Keep ambiguous candidates in the non-blocking review queue;
  the rich-v2 auto-verifier cannot mechanically reconstruct a source-derived
  reference, so source-grounded candidates stay PENDING_REVIEW until explicit
  human scientific sign-off (`--rich-reviewed-id`). Do not change the
  FINAL_ACCEPTED count: the two new tasks are reference+evaluator-validated and
  await operator-gated Stage H blinded solving.
- Wire a `source-grounded` route into the `zenodo_autoproduction` controller
  as a fully offline route (no external call, no remote submission), exempt
  from the external-inference gates. Harden the offline launcher so it cannot
  accidentally reach an external model or Codex: scrub Swiss AI / OpenAI / Codex
  credentials from the child environment, force `--provider cli --no-codex-probe`,
  pin the offline route, and never pass `--confirm-external`.
- HPC backends distribute the offline work (Jed Slurm array, static disjoint
  shards, isolated per-shard manifests) and provide genuine local inference
  (Kuma L40S loading an open-weight model on the GPU, not a Swiss AI proxy),
  both parameterized by model/provider, both refusing to start with external
  credentials visible, both bounded by explicit resource limits. Only the
  central aggregator reads manifests together, and it never mutates the
  committed ledger. Account `cs-433`, partition `academic`, env
  `$HOME/venvs/ml26-hpc`. No remote job submitted and no external model
  contacted in the engineering session; keep Docker validation and independent
  solving local until remote isolation and permissions are confirmed; RCP
  optional.
