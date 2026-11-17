# Contributing

Use professional English for all project artifacts, commits, issues and pull
requests. Preserve scientific meaning, citations, identifiers, interfaces,
measurements and evidence labels. Use University of Basel until the supervisor
confirms the hosting lab. The conversational language of the owner may be French.

## Lightweight workflow

1. Treat `main` as the protected integration branch. Work on `feature/<topic>`;
   keep one reviewable purpose per branch and small, descriptive commits.
2. Read `AGENTS.md` and current status; inspect existing changes before editing.
   Preserve teammate work. Do not reinitialize Git or change the shared environment.
3. Run tests, lint, formatting and the offline reproducer from the repository root:

   ```bash
   python -m pytest -q
   ruff check src tests scripts experiments/synthetic_solution
   ruff format --check src tests scripts experiments/synthetic_solution
   bash scripts/reproduce_local.sh
   ```

4. Review the exact staged diff and use clear English commit messages. After
   remote sharing is separately authorized, submit a pull request and request
   review from another student before merging. Do not approve your own change.
5. A reviewer checks scientific definitions/provenance, leakage boundaries,
   failure reporting, test evidence and data rights as well as code. Resolve
   review comments before merging. No force pushes to main or direct shared
   changes bypassing review; the first repository bootstrap is a manual exception.

Server-side branch protection is **not configured** in the local repository.
After the initial approved push, an administrator must configure it where the
hosting account supports private-repository protection. Until verified, describe
this as a team policy, not an enforced GitHub rule. Do not change visibility or
buy a plan automatically. See the [manual checklist](docs/PUBLISHING_CHECKLIST.md).
No cloud CI workflow or required check name is claimed to exist.

## Experiments and evidence

Use an immutable run identifier such as `20261117T143000Z_track-a_task-151_<suffix>`;
the example is a naming convention, not an executed experiment. Existing UUID
run IDs remain valid. Never change old IDs or reuse a directory for another run.
Record source URL/commit, task ID, image/digest, model/version when applicable,
configuration and hashes, prompt context, approved budgets, commands, date,
runtime, errors and artifact locations. Retain failed attempts and denominators.

Separate implementation status from evidence: IMPLEMENTED, TESTED_SYNTHETIC,
TESTED_REAL, BLOCKED and NOT_RUN. Mark synthetic configurations and results
explicitly; never pool them with real scientific measurements. Unknown is null,
not zero or PASS. A process exit code is not an evaluator verdict.

Keep raw data, credentials, generated environments, model checkpoints, upstream
snapshots and private execution logs outside the commit set. Share only reviewed
small receipts with suitable rights. Obtain separate approval for real agents,
credentials, billed services, image pulls, large downloads and publication.
Never run unknown notebooks on the host or expose gold/evaluators to a solver.

Detailed rules remain in the [isolation protocol](docs/ISOLATION_PROTOCOL.md),
[data provenance](docs/DATA_PROVENANCE.md), [notebook protocol](docs/NOTEBOOK_PROTOCOL.md)
and [integration audit](docs/INTEGRATION_AUDIT.md). Update those sources rather
than duplicating protocols in each pull request. No redistribution license is
selected automatically; agree it with the three contributors before release.
