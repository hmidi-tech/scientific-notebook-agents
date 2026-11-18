# Software architecture

The package is offline-first and separates scientific algorithms, experiment
orchestration, provenance and filesystem safety.

## Package boundaries

- `core/experiment.py`: explicit experiment lifecycle statuses, configuration
  hashes and serialized receipt validation.
- `d3/`: task registry and manifest parsing, public-input export, submission
  freezing, Docker planning/evaluation and gold-separated lifecycle guards.
- `evaluation/`: numerical/table comparison, PDB rigid-transform verification,
  spatial kriging primitives and verifier metrics.
- `agents/`: mock and real-CLI backend boundaries, bounded process transport and
  model-adapter contracts. Real agent generation remains blocked.
- `corpus/`: read-only SQLite access, pinned SQL fixtures and cohort/download
  procedures.
- `notebooks/`: static notebook JSON/AST audit and source provenance checks.
- `safety.py`: project-root confinement and symlink/traversal rejection.

## CLI and script boundary

`scripts/` parse arguments, validate pinned source/configuration, call package
APIs and write versioned receipts. Scientific algorithms should remain in
`src/scientific_notebook_agents/` and be independently testable. Scripts must
refuse overwrite of existing scientific receipts.

## Evidence boundaries

SYNTHETIC fixtures, real static metadata, tested real inputs and native
executions are separate evidence types. A receipt must not promote a lower
evidence type to a higher one. Scientific acceptance is independent of
engineering status and remains explicit.
