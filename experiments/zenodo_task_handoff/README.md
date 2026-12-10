# Zenodo task handoff

The factory compiles reviewed computations from the consolidated Zenodo
notebook archive. Each recipe identifies the source notebook and cells and
uses a pinned dataset that has separate redistribution terms. The input CSV
is a projection of the columns needed for the computation. The report
records excluded malformed source rows and the projected input hash.

The Docker check runs a standard-library reference twice and compares it
with a separately calculated Decimal oracle. The evaluator must accept
both legitimate results and reject wrong values, missing or additional
rows, invalid JSON, duplicate keys, and nonfinite numbers. These are
reference and evaluator checks. The upstream four-stage workflow and an
independent model solve are recorded as `NOT_RUN`.

Run from the repository root with Python 3.12 and the existing
`sna-track-b-python-recovery:scientific-20261203` Docker image:

```sh
PYTHONPATH=src:. python -m scripts.build_zenodo_task_handoff \
  --minimum 1000 --output deliverables/sio-zenodo-task-handoff
```

The build publishes a fresh local directory with three files:

- `sio-solver-inputs.zip` holds instructions, input tables, previews, and
  dataset attribution. The attribution and archive-level README stay
  outside individual solver workspaces.
- `curator-tasks.zip` holds the D3-Gym-style package directories, reference
  code and output, evaluation scripts, source attribution, and receipts.
  Keep this archive in the trusted evaluator workspace.
- `verification-report.json` records the verified count, remaining gap,
  task identities, and failures. Exit code 2 means the verified count is
  below the requested minimum. Passing tasks remain available.

Each counted task must have its input files and execution evidence.
A task whose dataset, package, or verification is missing has a recorded
status and is excluded from the final count. The locally packaged tasks are
independently authored derivatives of the reviewed sources. This tool does
not import Amine's SCITAS ledger or contact a model endpoint.
