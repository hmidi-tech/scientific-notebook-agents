# a01_acquired: NOT_VALIDATED

13 candidate tasks. None is part of the 1,064-task union.

- Docker validation: NOT_RUN (no `check.json`).
- Independent oracle: `oracle.py` was written by an agent whose run ended on a
  usage limit; it was never compared with the references.
- Review: `rejected.json` rejects 4 cases; that agent's run also ended early, so
  the review is unconfirmed.

Remove this file only after the oracle is completed, `task_packs.py check` has
run and the review is confirmed. `task_packs.py queue` refuses the pack until then.
