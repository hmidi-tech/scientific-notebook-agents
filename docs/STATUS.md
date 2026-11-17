# Verified project status — 17 November 2026

**Latest validated baseline: 145 tests passed, 2 optional integrations skipped;
Ruff passed. The frozen-submission / independent-evaluation lifecycle is
TESTED_SYNTHETIC. No real scientific experiment has been completed.**

| Milestone | Status | Evidence / next action |
|---|---|---|
| Local baseline and transport | IMPLEMENTED, TESTED_SYNTHETIC | Portable timeouts, bounded streamed capture and descendant cleanup; ml26 preserved |
| D3 manifest/public export | IMPLEMENTED, TESTED_SYNTHETIC | References excluded; separate solver-image plan; actual OS boundary NOT_RUN |
| Private D3 evaluation | IMPLEMENTED, TESTED_SYNTHETIC | Frozen hashes, separate process, logs, labelled cleanup on timeout; real Docker BLOCKED |
| Real agent launcher | BLOCKED, NOT_RUN | OCI/Codex plans only; isolated model transport/session not implemented |
| Real task-creation workflow | BLOCKED, NOT_RUN | matched_tasks, engine and environment absent; no production engine substitution |
| SQLite introspection/funnel engine | IMPLEMENTED, TESTED_SYNTHETIC | Observed schema fingerprint, versioned database/definitions, explicit duplicates/denominators |
| Real Zenodo schema and SQL | BLOCKED, NOT_RUN | Database absent; no actual schema/SQL invented; corpus_readiness.json records the blocker |
| Real notebook recovery | BLOCKED, NOT_RUN | Static/numeric tools tested; historical environments and human-reviewed sample missing |
| Reproducer and communication | IMPLEMENTED, TESTED_SYNTHETIC | Two demos, complete suite, hashes, integration audit and four slides |
| TESTED_REAL scientific result | NOT_RUN | No measured agent score, real corpus funnel or notebook recovery |

Observed environment: Python 3.12.14, Conda 26.9.4, unchanged ml26; see
`ENVIRONMENT.md`. The real Codex backend refuses to launch until read isolation
and experiment approval are established.

Git: initialized on main, no commit or remote. Author identity is now detected
by preflight; it was absent at the initial diagnostic and was not changed by
the coding agent during this preparation. Files remain untracked/uncommitted. An empty git diff
reflects the absence of tracked files, not a clean worktree. Nothing has been
staged, synchronized to GitHub or shared by invitation.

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
