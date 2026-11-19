# Verified project status — 19 November 2026

**Latest full offline baseline (17 November): 145 tests passed, 2 optional
integrations skipped; Ruff passed. Task 389 completed the real D3-Gym
task-creation workflow on 19 November. No solver benchmark score has been
measured.**

| Milestone | Status | Evidence / next action |
|---|---|---|
| Local baseline and transport | IMPLEMENTED, TESTED_SYNTHETIC | Portable timeouts, bounded streamed capture and descendant cleanup; ml26 preserved |
| D3 manifest/public export | IMPLEMENTED, TESTED_SYNTHETIC | References excluded; separate solver-image plan; actual OS boundary NOT_RUN |
| Private D3 evaluation | IMPLEMENTED, TESTED_SYNTHETIC | Frozen hashes, separate process, logs, labelled cleanup on timeout; real Docker BLOCKED |
| Real agent launcher | BLOCKED, NOT_RUN | OCI/Codex plans only; isolated model transport/session not implemented |
| Real task-creation workflow | TESTED_REAL task_389; other candidates NOT_RUN | Stages 1–4 completed with Codex CLI; Stage 2 gold SHA-256 `60f8affa…69cc31ea`; generated evaluator accepted gold and rejected one SYNTHETIC wrong CSV in Docker. See TRACK_A2_REAL_TASK_PLAN.md; task_207/task_525 NOT_RUN |
| SQLite introspection/funnel engine | IMPLEMENTED, TESTED_SYNTHETIC | Observed schema fingerprint, versioned database/definitions, explicit duplicates/denominators |
| Real Zenodo schema and SQL | BLOCKED, NOT_RUN | Database absent; no actual schema/SQL invented; corpus_readiness.json records the blocker |
| Real notebook recovery | BLOCKED, NOT_RUN | Static/numeric tools tested; historical environments and human-reviewed sample missing |
| Reproducer and communication | IMPLEMENTED, TESTED_SYNTHETIC | Two demos, complete suite, hashes, integration audit and four slides |
| TESTED_REAL scientific result | NOT_RUN | No measured agent score, real corpus funnel or notebook recovery |

Observed environment: Python 3.12.14, Conda 26.9.4, unchanged ml26; see
`ENVIRONMENT.md`. The real Codex backend refuses to launch until read isolation
and experiment approval are established.

Git: the parent repository is on `main` at commit `97ec586` and has an `origin`
remote. The D3-Gym Codex changes are carried in
`patches/d3_gym/codex_cli_workflow.patch`; the external checkout is ignored.
No files were staged, committed or pushed in this patch-preparation turn.

Evidence: `reports/synthetic_demo.json`, `reports/d3_lifecycle.synthetic.json`,
`reports/reproducibility.json` and metadata receipts under `docs/sources/`.
Local preflight, command plans and corpus-readiness diagnostics are regenerable
host-specific reports excluded from the recommended initial commit.

The lifecycle receipt records two processes, no model and a simulated Docker
protocol. The corpus-readiness report records BLOCKED/MISSING_DATABASE. Neither
is a scientific benchmark result. TESTED_REAL applies only to the specific object
actually tested against a real resource, never a fixture or binary-presence check.

Collaboration preparation: owned documentation and slides use English; supervisor
affiliation is University of Basel pending hosting-lab confirmation. See
`CONTRIBUTING.md`, `INITIAL_COMMIT_FILES.txt` and `PUBLISHING_CHECKLIST.md`.
Server-side branch protection has not been configured; it requires an approved
remote and support from its hosting account. Review `INTEGRATION_AUDIT.md` and
`BLOCKERS.md` before selecting the next real experiment.
