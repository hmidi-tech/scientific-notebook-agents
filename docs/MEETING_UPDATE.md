# 1. Objective and local baseline

Scientific Notebook Agents, EPFL CS-433; Hmidi / Yebari / Bensaid.
Supervisor: Antonio Lopardo, University of Basel; hosting lab awaiting confirmation.
Python 3.12.14/ml26 unchanged. Local repository, no commit or remote.
145 tests passed, 2 optional integrations skipped; Ruff and offline reproducer passed.
Demonstrations are SYNTHETIC, not scientific performance measurements.

# 2. Track A — D3-Gym

Pinned upstream audit identifies prepared matched_tasks, four stages, respond
contracts and path conventions needing verification. Frozen predictions, separate
evaluation, bounded capture and cleanup are IMPLEMENTED/TESTED_SYNTHETIC.
Docker/Claude absent; real agent runner incomplete. Separate eval differs from
run_and_eval and requires agreement. Real D3 experiment NOT_RUN.

# 3. Track B — corpus and notebooks

Zenodo metadata/ZIP directory inspected without the full dataset: 415.65 MB ZIP,
1.49 GB database located. Record cc-zero and internal GPL v3 header distinguished.
Read-only schema inspection and versioned SQL/database hash binding tested on a
miniature; duplicates and mutation checks covered. No actual Zenodo SQL invented.
Real funnel/recovery NOT_RUN; Antonio/article count discrepancy retained.

# 4. Decisions and next actions

Obtain prepared tasks, model/substitution agreement and Antonio's SQL definitions.
Supply/approve the database, make Docker available and verify read isolation.
Then run one bounded real task with frozen outputs and an audited verdict contract;
inspect the actual corpus before writing real SQL. English collaboration standards,
explicit initial-commit list and manual publishing instructions are prepared.
No publication or invitation performed; see QUESTIONS_FOR_ANTONIO.md.
