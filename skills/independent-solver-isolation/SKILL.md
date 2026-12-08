---
name: independent-solver-isolation
description: Run and validate the blinded Stage H solver boundary before any promotion.
---

Stage H is the major scientific blocker. A task reaches FINAL_ACCEPTED only
after an independent solver, seeing only the public instruction and authorized
inputs, produces the prediction artifact and the trusted evaluator accepts it.

Rules:
- Export only `task_instruction.txt` and `benchmark/datasets/` to the solver
  workspace. Never the gold program, expected outputs, curator traces or
  evaluator internals.
- Prefer independent generator and solver configurations.
- The current Codex adapter checks its exported file inventory but does NOT
  prove an OS read boundary and still receives `CODEX_HOME`. Treat the inventory
  check as insufficient; a separately approved solver, blinded export,
  credential boundary and prediction verifier are required before promotion.
- Validate the solver sandbox independently from the curator reference sandbox,
  with safe synthetic canary probes (read-only input, host sentinel, credential
  env, private PID and network namespaces).
- Inference credentials must be inaccessible to solver-generated code.
- If the boundary is unavailable, keep candidates in the pending-solving queue
  and continue Stage G production. Do not weaken, bypass or silently extend it.

See `docs/ISOLATION_PROTOCOL.md`, `scripts/zenodo_factory_solver.py`,
`scripts/zenodo_promote_verified.py`, and `docs/SCITAS_PRODUCTION.md`.
