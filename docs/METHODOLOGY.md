# Scientific methodology

| Evidence | What the record supports |
|---|---|
| `SYNTHETIC` | A known fixture or perturbation tests specified behavior. A synthetic control can use real input bytes and still measure only that control. |
| `STATIC_SOURCE_INSPECTION` / `STATIC_ARTIFACT_INSPECTION` | Reviewed source or artifact bytes, their structure and hashes, and comparisons warranted by those observations. |
| `REAL_METADATA_ANALYSIS` | Measured archived records under a versioned definition. |
| `TESTED_REAL` | An executable check with real inputs, bounded to the recorded method and environment. |
| `CONTRIBUTOR_REPORTED` | A historical run described by a contributor, with access to raw receipts recorded explicitly. |
| `NOT_RUN` | No run of the specified experiment is recorded. Unknown metrics are `null`. |

## D3-Gym tasks

Record generated code, produced files, execution receipts, native evaluator
verdicts and independent scientific checks separately. A solver execution
receipt links code, inputs, environment, outputs and status. A native verdict
describes the scoring image's decision. Report agent performance only from
predeclared blinded trials, with explicit attempted, executed and scored
denominators and frozen inputs, outputs and configuration. See the
[isolation protocol](ISOLATION_PROTOCOL.md).

For Task 95, compare PDB identity, fixed-width structure and connectivity as
well as coordinates and displacement. The native control matrix measures false
acceptances under the authored contract. For Task 290, keep the geostatistical
reference and held-out spatial validation independent of the solver output. Fit
all parameters within each training fold, preserve grid axes, and report errors
in stored input units. Compare field agreement and plot meaning separately.
Results and receipts are indexed in [status](STATUS.md).

For Task 389, report the Stage 1 and Stage 3 judgments as model decisions.
Stage 2 also independently checks the six descriptive statistics, including
sample variance and sample standard deviation, across all four columns.
Stage 4's two controls show how the generated evaluator treats the reference
and one altered statistic. Broader verifier coverage remains open.
[Task creation provenance](TRACK_A2_REAL_TASK_PLAN.md)

## Notebook corpus

Bind every count to versioned SQL, database and schema hashes, the distinct
notebook unit and its denominator. Report raw rows and duplicate joins
separately. Treat clean execution flags, identical archived outputs and
repository-license selections as separate predicates. Recovery experiments
must specify the notebook or code-cell unit, historical environment, input
rights and comparison policy. See the [funnel definitions](FUNNEL_ANALYSIS.md)
and [notebook protocol](NOTEBOOK_PROTOCOL.md).
