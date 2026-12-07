---
name: scientific-validation
description: Verify numerical fidelity, input dependence, and independent evaluator controls.
---

Compare two reference executions against the independent scientific oracle.
Run the eight Stage G controls and perturb the numerical dependencies of each
asset. Preserve tolerances, failure receipts and the evaluator hash. For
acceptance, use the existing Stage H and promotion workflow after genuine
solver isolation is independently verified.
[Isolation protocol](../../docs/ISOLATION_PROTOCOL.md)
