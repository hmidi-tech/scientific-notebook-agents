---
inclusion: always
---

# Scientific Notebook Agents — project steering

CS-433 ML4Science Project 2 (EPFL, supervisor Antonio Lopardo). We turn
authentic scientific notebooks into executable, independently solvable,
objectively verifiable scientific agent tasks (AutoSDT / POSEIDON / D3-Gym
inspired). Quality, reproducibility and scientific grounding outrank raw task
counts. Targets 1,000 then ~10,000 accepted tasks are goals, not results.

Read first: `AGENTS.md`, `docs/STATUS.md`, `docs/HANDOVER_20261207.md`,
`docs/BLOCKERS.md`, `docs/SCITAS_PRODUCTION.md`.

## Identities (do not confuse)
- Local WSL user: `amine`. Env: conda `ml26`, Python 3.12. Repo:
  `~/Projects_WSL/project2ML_zenodo_batch`.
- EPFL GASPAR / SCITAS user: `hmidi`. Hosts `hmidi@jed.hpc.epfl.ch`,
  `hmidi@kuma.hpc.epfl.ch`. Account `cs-433` (Jed `academic`, Kuma `l40s`).
- Remote deploy root: `/home/hmidi/scientific-factory`. Release `intake-01`.

## Current verified checkpoint (recompute, do not trust from memory)
- Committed HEAD: **112 FINAL_ACCEPTED**. Working tree: **114** (+2
  source-grounded tasks: `task_zenodo_11264_v2_source_throughput_fold`,
  `task_zenodo_18923_v2_source_colony_gmean`).
- Ledger `reports/final-acceptance.json` regenerates byte-identically from
  package evidence via `scripts/zenodo_factory_final.py` — keep it that way.
- Suite: 537 passed, 59 skipped in `ml26`. Ruff: 177 legacy style issues in 3
  static scripts + 1 test file only; production/HPC scripts are clean.
- `scripts/hpc/`, `production.sh`, `scripts/operator/`, source-grounded route
  and the SCITAS docs are **uncommitted** — preserve them.

## Hard rules
- Never `git reset --hard`, `git clean`, destructive branch ops, force push.
- Never stage/commit/publish/push or invite collaborators without an explicit
  instruction. `docs/PUBLISHING_CHECKLIST.md` is a runbook, not authorization.
- Never overwrite historical scientific evidence; never fabricate gold outputs;
  never weaken an evaluator or edit expected results to pass.
- Missing experiments are `NOT_RUN`, never zero/PASS. Keep provenance, hashes,
  denominators and failure reasons. Use `SYNTHETIC` labels on fixtures.
- Repository artifacts in English; conversation may be French.
- Only verified independent Stage H solves count toward final acceptance.
  Local generated-code pilots are engineering evidence, not promotion.
- Ask before: new dependencies, >200 MB downloads, Docker pulls, >10 min
  commands, credential use, real agent/model experiments, paid services,
  remote job submission. Never print secrets.

## Commands
```bash
python scripts/preflight.py
python -m pytest -q
ruff check src tests scripts
./production.sh doctor
```
