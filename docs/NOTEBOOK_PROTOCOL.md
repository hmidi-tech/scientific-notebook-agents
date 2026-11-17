# Notebook protocol — available tools and proposed real experiments

Current tools read JSON/AST only. Real samples, historical environments and
reruns are NOT_RUN. No unknown notebook executes in ml26. Missing-file reads
and intentional exceptions in the fixture are static observations, not failures
observed during a real notebook execution.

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
