---
name: production-operations
description: Operate the factory, reconcile Slurm jobs, and preserve acceptance evidence.
---

Use [production.sh](../../production.sh) and retain the campaign configuration,
worker manifests and reservation state. Resume by the existing campaign name.
Distinguish source supply, generated candidates, references, evaluator passes,
independent solves and final acceptance. Verify the historical ID set before
any promotion. Keep experimentally missing stages labelled `NOT_RUN`.
[Production runbook](../../docs/SCITAS_PRODUCTION.md)
