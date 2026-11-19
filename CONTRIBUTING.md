# Contributing

Write project artifacts, commits and pull requests in professional English.
Preserve measurements, provenance, evidence labels and original citations.
Use University of Basel as the supervisor's affiliation.

## First contribution

1. Read [AGENTS.md](AGENTS.md), [status](docs/STATUS.md) and
   [architecture](docs/ARCHITECTURE.md). Follow the [README](README.md) to set up
   tools. The offline checks work without the D3-Gym checkout or private data.
2. Start from the reviewed `main`. While the team integration is in review, use
   its branch for verification and keep independent changes reviewable on a
   focused `feature/<topic>` branch.
3. Run the same checks as CI from the repository root.

   ```bash
   python scripts/preflight.py
   python -m pytest -q
   ruff check src tests scripts experiments/synthetic_solution
   ruff format --check src tests scripts experiments/synthetic_solution
   git diff --check
   ```

4. Inspect Git status and the staged diff, including data and credential
   exposure. Keep commits small and descriptive. Open a pull request to
   `main` and request teammate review in line with the project's sharing
   authorization.
5. Review scientific definitions and provenance, isolation, failure reporting,
   tests and data rights. Resolve comments before merging. Keep published
   history intact.

The [Git review guide](docs/GIT_PREPARATION.md) describes the integration branch
and [publishing checklist](docs/PUBLISHING_CHECKLIST.md). Check GitHub for
current branch protections and CI runs.

## Experiments and evidence

Use a fresh immutable run directory and record the task, source commit,
configuration, image digest, model/version, approvals and budgets, hashes,
commands, denominators, elapsed time and failure reasons. Retain earlier run
IDs and failed attempts. Mark fixtures `SYNTHETIC` and absent runs `NOT_RUN`.
Use `null` for unknown metrics. An execution receipt, an evaluator verdict
and scientific validation describe different observations.

Keep raw data, credentials, upstream clones, private model logs and generated
environments outside Git. Keep historic solver code and receipts within the
curator checkout. Obtain separate approval for real agents, credentials,
billed services, image pulls, large downloads and redistribution. Run reviewed
experiments in their designated isolated environments. See
[methodology](docs/METHODOLOGY.md), [isolation](docs/ISOLATION_PROTOCOL.md),
[data provenance](docs/DATA_PROVENANCE.md) and the
[notebook protocol](docs/NOTEBOOK_PROTOCOL.md).
