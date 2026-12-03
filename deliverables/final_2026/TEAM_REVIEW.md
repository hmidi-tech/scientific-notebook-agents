# Student workstreams and review handoff

Owners and completed individual contributions are pending agreement by the
three student authors. Assign a second student to review every proposed change.
Use a feature branch and small commits when separately authorized.

| Area and objective | State | Dependency | Files and deliverable | Acceptance check | Owner and reviewer |
|---|---|---|---|---|---|
| A · Validate molecular artifact fidelity and geostatistics | Measured · domain review pending | Task 95 sealed inputs; Task 290 observations | `scripts/task95_review.py`, `scripts/task290_kriging_audit.py`, review matrix | Check 21 native-to-frozen hashes, field semantics, thresholds and four geographic folds | Unassigned · another student and an independent domain reviewer |
| B · Confirm historical cohorts and select a recovery pilot | Cohorts measured · recovery NOT_RUN | Verified SQLite; one complete rights-cleared notebook environment | `scripts/zenodo_audit.py`, `docs/FUNNEL_ANALYSIS.md`, source audit | Confirm SQL and units, document executable baseline and smallest justified intervention | Unassigned · another student and supervisor |
| C · Validate export, isolation and submission | Engineering verified · real agent NOT_RUN | Offline fixtures now; independent solver and approved budget for future work | `d3/isolation.py`, `d3/registry.py`, manuscript and evidence manifest | Reproduce offline, inspect compiled PDF, remove rights-blocked files, audit external submission link | Unassigned · another student |

Area A can use Task 95/290 inputs without a notebook database. Area B can run
the SQLite commands without Docker or any D3 artifacts. Area C can run
the offline reproducer and build LaTeX from the checked-in figure PDFs.
The [reproduction guide](REPRODUCE.md) lists prerequisites for each path.

For the review meeting, record actual contributions, the project code license
decision, acceptable third-party materials, who can review the domain labels
and who is authorized to publish the final revision. The student responsible
for submission should verify access for the graders and the final commit URL.
