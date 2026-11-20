# Execution plan — initial research milestones

Initial plan dated 16 November 2026. The current checkout is the only writable
project root. Preserve existing work. Runtime uses the standard library;
pytest and Ruff were already available. Current evidence is in `STATUS.md`.

| Phase | Verifiable exit criterion | Dependencies / cost | Risks and limitations |
|---|---|---|---|
| 0 | Local Git, CLI, preflight, SYNTHETIC demo, tests and documentation | Python 3.12; no packages added | Protected .git required an authorized initialization |
| A1–A3 | Pinned upstream audit, validated manifest/public export, mock backend, tested parsers and dry-run commands | Small public source files; no LLM calls | Docker/Claude absent; real executions require approval |
| B1 | Approved retrieval, real integrity/schema inspection and versioned SQL completed on 18 November | Standard SQLite; verified 415.6 MB ZIP and 1.49 GB DB cached | Timeout semantics and license stage require supervisor confirmation |
| B2/C | Static cell audit, numeric comparator, constructed verifier examples and Kohler notes | Local fixtures; no unknown notebooks executed | AST is heuristic; code cells differ from table-result cells |
| D/E | Offline reproducer, complete tests/Ruff, evidence and four slides | Seconds/minutes of local work | No scientific result until actual inputs and access are available |

Real D3/notebook experiments remain NOT_RUN until Docker, approved data/licenses
and explicitly authorized agent execution are available. No remote, push,
publication, subscription, paid API or ml26 modification is authorized.

## Integration follow-up

1. Fix subprocess-test timing and revalidate existing functionality.
2. Implement a bounded container lifecycle with frozen submissions, separate
   public/private paths, persistent artifacts and cleanup on errors. Validate
   with a trusted local simulation; real Docker execution remains NOT_RUN.
3. Bind SQLite analyses to observed schema receipts, versioned definitions and
   input provenance. Refuse REAL execution with a mismatched schema/database.
4. Update evidence and the four-slide update. No dataset/model request; no
   external spending. Tests remain small and local.

Statuses: IMPLEMENTED, TESTED_SYNTHETIC, TESTED_REAL, BLOCKED and NOT_RUN.
A simulation establishes neither an OS security boundary nor image compatibility.

## English-language collaboration preparation — 17 November 2026

Translate owned project artifacts without changing interfaces or measurements;
clarify onboarding, collaboration and manual publication; audit an explicit
initial-commit list; rerun tests, Ruff, formatting and the offline reproducer.
No staging, commit, identity change, remote creation, push or invitation is part
of this preparation. See `CONTRIBUTING.md` and `PUBLISHING_CHECKLIST.md`.

## Current priority update — 17 November 2026

The initial repository/bootstrap steps above are historical. Entry checkout was
clean at 97ec586, with origin already configured. Work now uses
feature/scientific-task-benchmark-pilot; no commit/push is authorized.

P0 completed to metadata scope: three official candidate cards and versioned
registry, static evaluator review and documented substitutions, image metadata,
public/private export guards, refreshed Zenodo readiness, Apertus/method protocol,
and Friday update/slides. All real validation stages remain explicit.

Next: Track A supplies approved Docker/image inspection and peer review of input
rights/evaluators; Track B now confirms timeout/license definitions and reviews selected notebook inputs;
benchmark work establishes a separate solver image/control-plane transport and
approved model budgets. No unattended solver or third-party execution is planned.
See BLOCKERS for exact prerequisites and BENCHMARK_METHODS for acceptance gates.
