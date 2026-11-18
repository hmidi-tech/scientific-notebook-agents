# Team guide

## First safe commands

```bash
conda activate ml26
python scripts/preflight.py
python -m pytest -q
ruff check src tests scripts
```

## Repository map

- `src/scientific_notebook_agents/`: importable implementation.
- `scripts/`: thin CLI entrypoints and versioned receipt generators.
- `tests/`: offline fixtures and integration gates.
- `docs/`: protocols, provenance and scientific definitions.
- `reports/`: receipts, measurements and publication summaries.
- `deliverables/final_2026/`: canonical review package.

## Working rules

Preserve existing uncommitted work and historical receipts. Use focused feature
branches for independently reviewable changes. Do not stage or commit until the
authors separately approve. Do not execute unknown notebooks in `ml26`. Do not
mount the host Docker socket or hidden task resources into a solver.

## Adding evidence

1. Define the exact experiment and denominators before execution.
2. Freeze source, configuration and inputs.
3. Hash outputs and environment.
4. Use a fresh output path; scientific scripts must refuse overwrite.
5. Separate engineering status from scientific acceptance.
6. Add focused tests for implementation changes.
