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
