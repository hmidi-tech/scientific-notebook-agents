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
