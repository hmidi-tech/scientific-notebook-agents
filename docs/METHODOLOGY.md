# Scientific methodology

## Evidence classes

- `SYNTHETIC`: authored offline fixture or deterministic control.
- `STATIC_SOURCE_INSPECTION`: source text, metadata or archive inspection.
- `REAL_METADATA_ANALYSIS`: measured metadata or read-only database records.
- `TESTED_REAL`: executable real-input analysis without a model or solver.
- `NOT_RUN`: no experiment was attempted.

These classes must not be promoted by implication.

## Notebook funnel

Notebook counts are reported only for explicit versions of SQL and database/schema
hashes. Distinct notebooks, raw rows and duplicate joins are separate measures.
Archived output identity does not establish that a notebook executed successfully.

## Task construction

A notebook-derived task requires a public instruction/data package, an independent
reference or reproduced artifact, a private evaluator and positive/negative
controls. A trusted reference is not a model pass. Rights and scientific review
are prerequisites for benchmark acceptance.

## Agent trials

A real agent run requires one predeclared task/model/harness, a gold-free solver
environment, bounded calls/time/spend and frozen solutions/predictions. Per-attempt,
per-task and pass-all-runs rates are reported separately.
