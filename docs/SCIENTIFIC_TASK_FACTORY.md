# Scientific task factory: the 1,064-task union

Evidence recorded on 10 December. University of Basel.

## What this adds

| Path | Role |
|---|---|
| `scripts/run_diversified_production.py` | Queue-driven, resumable producer with checkpoint verification |
| `scripts/audit_diversified_continuation.py` | Source, rights and Docker validation of candidates |
| `scripts/method_overlap.py` | Semantic overlap gate |
| `scripts/task_packs.py` | Packs: instruction and reference by one agent, oracle by another |
| `scripts/verify_union_caps.py` | Recounts the 10-per-notebook and 30-per-Zenodo-record caps |
| `scripts/reexecute_references.py`, `tolerant_evaluator.py` | Double re-execution and evaluator controls |
| `scripts/build_antonio_handoff.py`, `checkpoint_handoff.sh` | Supervisor handoff with separate solver and curator archives |
| `scripts/build_*_tasks.py`, `experiments/zenodo_task_handoff/` | Generators, recipes, continuation waves and task packs |
| `docs/handoff/` | Templates rendered into each handoff |
| `tests/test_diversified_production.py`, `test_zenodo_handoff_recipes.py` | SYNTHETIC offline tests |

**Solver isolation:** `packs/*/tasks.py`, `oracle.py` and the continuation modules
contain reference solutions. A solving process must never read this repository.

## Measured results (union archive, not in Git)

| Measure | Value |
|---|---|
| Tasks | 1,064 |
| Group-by aggregation family (potentially redundant) | 414 |
| Re-executed twice with identical output | 1,064 of 1,064 |
| Evaluator controls passed | 1,064 of 1,064 |
| Correctness evidence: separate-agent oracle / same-author oracle / archived receipt / UNVERIFIED | 281 / 90 / 26 / 667 |
| Input labels: REAL / SYNTHETIC / UNKNOWN | 822 / 162 / 80 |
| Maximum per notebook (by ID and by SHA-256) | 10 |
| Tasks with a recorded Zenodo record / without | 45 / 1,019 |
| D3-Gym creation workflow, independent solver | NOT_RUN |

Union SHA-256: `b9e3a284ecff43e29d855b69fc1577550316460b9685a53d23f49462072e0cf6`.

Re-execution shows determinism, not scientific correctness. Pack oracles were
written by language-model agents and no human has reviewed those tasks. The
30-per-record cap cannot be checked for tasks without a recorded record. A model
audit flagged 19 possible duplicates; the handoff lists them.

## Not validated

- `packs/a01_acquired`: see its `NOT_VALIDATED.md`. The queue command refuses it.
- Pack cases listed in a `rejected.json`, or without `OK` in `check.json`, are not
  in the union.

## What is not in Git, and what needs it

| Missing item | Needed by | How to obtain it |
|---|---|---|
| 35 private reference templates | `build_*_tasks.py` generators, 2 tests (skipped without them) | Curator bundle; verify with `experiments/zenodo_task_handoff/private-templates.sha256` |
| Templates of the NOAA and battery builders | those builders | `scripts/restore_handoff_reference_templates.py` |
| 737-task parent checkpoint, latest union, queue state | producer, `task_packs.py` | `production-kit-PRIVATE.zip` of the handoff |
| Bike and penguin inputs, acquired notebooks and licences | some waves and packs | same kit (`.local/`) |
| `deliverables/zenodo-notebooks-complete*.zip` and earlier handoff directories | several historical generators | Not recovered; those generators are **not reproducible from a clean clone** |
| Sibling curator checkout and team archive | two importer waves | set `SNA_SIBLING_CHECKOUT` and `SNA_TEAM_ARCHIVE` |

## Reproduce

Requirements: Linux, Python 3.12, Docker. Unzip the production kit's
`deliverables/` and `.local/` directories into the repository root (both are
ignored by Git), then:

```bash
export SNA_SCI_IMAGE=<local scientific image ID>   # optional override
export SNA_DOCKER="$(command -v docker)"
python scripts/run_diversified_production.py \
  --queue deliverables/diversified-production/queue.json
bash scripts/checkpoint_handoff.sh
```

The pinned image is not published; the kit contains a recipe whose build is
NOT_RUN. A replay on the producing machine from the 1,043-task kit gave 1,039
tasks: two come from the importer waves and two predate the overlap gate.

## Lint and format exceptions

Historical generators are listed in `pyproject.toml`. They are kept byte-identical
because their strings feed task fingerprints and recorded hashes.
`scripts/extend_handoff.py` differs from `extend_simo_handoff.py` only in output
names; merging them is left for a later change.
