# Resume state

Latest union at build time: `{{UNION}}` ({{TASKS}} tasks), SHA-256 `{{SHA}}`.

In the repository:

1. `deliverables/diversified-production/state.json` names the latest checkpoint,
   `queue.json` the waves. Never edit a completed checkpoint directory.
2. Task packs live in `experiments/zenodo_task_handoff/packs/<name>/`
   (`tasks.py`, `spec.json`, `oracle.py`, `check.json`, `rejected.json`).
3. For a pack: `python scripts/task_packs.py selftest|spec|check|queue <name>`,
   then `python scripts/run_diversified_production.py --queue
   deliverables/diversified-production/queue.json`.
4. `bash scripts/checkpoint_handoff.sh` re-executes new waves, checks the caps and
   builds a new handoff; `deliverables/HANDOFF_LATEST.txt` names the last one.
