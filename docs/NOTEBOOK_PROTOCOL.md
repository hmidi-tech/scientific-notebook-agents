# Notebook protocol — available tools and proposed real experiments

Current tools read JSON/AST and database metadata only. Three real metadata
candidates are selected below; original-file inspection, historical environments
and reruns remain NOT_RUN. No unknown notebook executes in ml26. Missing-file reads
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
