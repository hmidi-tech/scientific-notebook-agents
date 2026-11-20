# Current execution update — 18 November 2026

Real task inputs/configuration are privately cached and hashed for all three images. See reports/task95-20261118/ and TASK95_REAL_RESULTS.md; no gold payload or raw data is in the public artifact set.

See [verified real results](TASK95_REAL_RESULTS.md) and [current status](STATUS.md).

---

## Historical observations and earlier protocol (retained)

The text below records the state before the current execution update. Statements
about missing Docker/images or unrun task_95 controls are historical. Current
authorization comes from the user, not this manual runbook.

# Pilot working-tree inventory — 18 November 2026

All paths are below the project root. No files were staged or committed.
Raw public metadata/source snapshots and third-party evaluator strings remain
ignored under data/raw/pilot-20261117/. Local execution logs are under .local/.
Those curator-only files are not part of this shareable inventory.

## New nonignored files

- `benchmarks/pilot/README.md`
- `benchmarks/pilot/SCHEMA.md`
- `benchmarks/pilot/THIRD_PARTY_NOTICES.md`
- `benchmarks/pilot/cards/task_290.md`
- `benchmarks/pilot/cards/task_88.md`
- `benchmarks/pilot/cards/task_95.md`
- `benchmarks/pilot/instructions/task_290.txt`
- `benchmarks/pilot/instructions/task_88.txt`
- `benchmarks/pilot/instructions/task_95.txt`
- `benchmarks/pilot/tasks.json`
- `docs/APERTUS_EVALUATION_PROTOCOL.md`
- `docs/BENCHMARK_METHODS.md`
- `docs/D3_IMAGE_CHECKLIST.md`
- `docs/PILOT_EVALUATOR_AUDIT.md`
- `docs/PILOT_FILE_INVENTORY.md`
- `docs/sources/pilot_20261117.json`
- `docs/sources/zenodo_20261117_refresh.json`
- `reports/local-runs/20261117T231736548429232Z/d3_lifecycle.synthetic.json`
- `reports/local-runs/20261117T231736548429232Z/reproducibility.json`
- `reports/local-runs/20261117T231736548429232Z/synthetic_demo.json`
- `reports/pilot_sources_20261118.json`
- `reports/pilot_validation_20261118.json`
- `reports/pilot-task95-static-audit-20261118-v1.json`
- `scripts/pilot_registry.py`
- `src/scientific_notebook_agents/d3/registry.py`
- `tests/test_evidence_snapshot.py`
- `tests/test_pilot_registry.py`

## Modified tracked files

- `.gitignore`
- `README.md`
- `docs/BLOCKERS.md`
- `docs/D3_WORKFLOW_AUDIT.md`
- `docs/DATA_PROVENANCE.md`
- `docs/DECISIONS.md`
- `docs/ENVIRONMENT.md`
- `docs/EXPERIMENT_LOG.md`
- `docs/FUNNEL_ANALYSIS.md`
- `docs/LITERATURE_NOTES.md`
- `docs/MEETING_UPDATE.md`
- `docs/PLAN.md`
- `docs/QUESTIONS_FOR_ANTONIO.md`
- `docs/RESEARCH_QUESTIONS.md`
- `docs/STATUS.md`
- `reports/report_outline.md`
- `scripts/reproduce_local.sh`
- `scripts/snapshot_evidence.py`
- `slides/update.md`

Existing runtime/evaluator modules and historical result receipts were preserved.
The source receipt hashes the current code, tests, configuration and documentation;
command outcomes are recorded separately in pilot_validation_20261118.json.
Publication, redistribution rights and reviewer approval remain separate decisions.

## Task 95 P1 static-audit addendum — 18 November 2026

This addendum does not promote source examples into the public task bundle.
The locally retained current-source examples are in ignored
`data/raw/pilot-20261117/` snapshots and match the hashes in
`docs/sources/pilot_20261117.json`:

| File in current SENSAAS source snapshot | Bytes | SHA-256 | Static observation |
|---|---:|---|---|
| `examples/VALSARTAN.pdb` | 5,125 | `71bb8b00b701448790539b6b66db6b02c980b9c70d5fd37ffa0dc29c59db4fb2` | 60 ATOM/HETATM records with finite fixed-column coordinates; 64 other lines |
| `examples/tran.txt` | 412 | `05417fac9ece6eeeabbfebf420355fe9c3c1d82d0f0f7251d9531b841bdf7d5a` | 4-by-4 matrix; bottom row `[0, 0, 0, 1]`; rotation orthogonality defect `1.33226763e-15`; determinant `1` |

These are source-snapshot observations, not verified D3 image inputs. The
expected image input paths
`benchmark/datasets/sensaas/examples/VALSARTAN.pdb` and
`benchmark/datasets/sensaas/examples/tran.txt` are not present as task files in
the workspace. Their image hashes, mapping to `/task/datasets/`, preview
filenames and data/redistribution rights remain UNKNOWN. The proposed export
paths under `datasets/` must not be populated from the source snapshots until
byte identity, rights and path mapping are confirmed.

The metadata evaluator hash is
`677f3ed1f0c58ac977da1142d9b6609e9bcb8d1f4d4ed53fd04ea3de4ac19acf`; only AST
parsing was performed. No evaluator, task image, notebook, reference, solver or
model was executed. See the non-overwriting
[task 95 static-audit receipt](../reports/pilot-task95-static-audit-20261118-v1.json)
and [task card](../benchmarks/pilot/cards/task_95.md) for status and limitations.
