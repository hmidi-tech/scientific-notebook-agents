# Scientific Notebook Agents

Read `CODEX_MASTER_PROMPT.md` and `docs/STATUS.md` before changing this project.
Write only below the resolved project root. Preserve user and teammate files.
User-facing conversation may be in French; all repository artifacts must be in English.

Commands (no install needed in ml26):

```bash
python scripts/preflight.py
bash scripts/reproduce_local.sh
python -m pytest -q
ruff check src tests scripts
```

Runtime dependencies: Python standard library. Do not change ml26/base or the
official EPFL clone. No sudo, destructive Git, remotes, pushes or publication.
Inspect Git status and the staged diff before any local commit; check identity.
Ask before new dependencies, >200 MB downloads, Docker pulls, >10 minute commands,
credential use, real agent experiments or paid services. Never print secrets.

Use SYNTHETIC labels on fixtures/results. Missing experiments are NOT_RUN, never
zero/PASS. Keep provenance, configuration, hashes, denominators and failure reasons.
Do not invent production SQLite schemas or force counts to match published targets.
Source code and dataset licenses must be checked separately.

Solvers receive only instruction/datasets/previews in a fresh isolated session.
Do not launch a solver from this repository: this research session has seen gold
metadata. Workspace copying is not an OS security boundary. Never expose gold,
reference code, evaluator, host home/secrets or network to a solving process.
No untrusted notebook execution on the host. Mock all LLM calls in offline tests.

Protocols and limits: `docs/D3_WORKFLOW_AUDIT.md`, `docs/ISOLATION_PROTOCOL.md`,
`docs/DATA_PROVENANCE.md`, `docs/DECISIONS.md`, `docs/BLOCKERS.md`.

## Project language and collaboration

Write documentation, comments, docstrings, CLI messages, reports, slides, commits,
issues and pull requests in clear professional English. Preserve identifiers,
interfaces, schemas, measurements, evidence labels and original citations. Keep
third-party source and verbatim quotations intact. Use the neutral affiliation
"University of Basel" until the supervisor confirms the hosting lab.

Follow `CONTRIBUTING.md`: feature branches, small commits and peer review before
merging into main. Do not stage, commit, publish or invite collaborators without
an explicit instruction. `docs/PUBLISHING_CHECKLIST.md` is a manual runbook, not
authorization to execute its commands.

## Production campaigns

Use `production.sh` for SCITAS campaign state. Workers own per-attempt
directories and the coordinator imports results by checksum. Use approved
personal storage, pinned runtime artifacts and Slurm compute allocations.
Reconcile Slurm ownership before resubmitting. Keep budgets across restarts.

Maintain separate code and data rights receipts. Preserve original scientific
operations, the reference oracle and evaluator tolerances through every repair.
Record numerical and data-dependency controls and keep Stage H isolated and
independent. Preserve all historical accepted IDs. Count only verified
promotions toward the final corpus. The local generated-code pilot provides
engineering evidence and cannot support promotion.

Repository playbooks live in [skills/](skills/) and the
[SCITAS runbook](docs/SCITAS_PRODUCTION.md).
