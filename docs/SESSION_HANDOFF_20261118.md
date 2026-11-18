# Session handoff — 18 November 2026

The new scientific result is the [task 95 real evaluator study](TASK95_REAL_RESULTS.md).
It supports a verifier-reliability case study, not an agent-performance claim.
The independent reference and 21 controls are complete. Three contract-violating
outputs were accepted; two additional policy cases require review.

## Reproduce completed measurements

Use existing ml26 and the already installed task_95 digest. These commands do not
pull images, call a model or publish anything. Choose fresh output directories;
receipts refuse overwrite. In sessions without the active Docker group, an
operator can use `sg docker -c 'COMMAND'`; do not change socket permissions.

```bash
conda activate ml26
SNA_CHECK_DOCKER=1 SNA_CHECK_REAL_DB=1 python -m pytest -q
python scripts/task95_inspect.py --private .local/task95-repro/image --output reports/task95-repro-inspection.json
python scripts/task95_controls.py prepare --input reports/task95-repro-inspection.json --private .local/task95-repro/controls --output reports/task95-repro-prepared.json
python scripts/task95_controls.py evaluate --input reports/task95-repro-prepared.json --private .local/task95-repro/evaluations --output reports/task95-repro-native.json
python scripts/zenodo_audit.py --output reports/zenodo-repro-audit.json
```

The notebook audit requires the privately cached, pinned source/tree files; it
does not download or execute them. Its recorded Git-blob checks establish byte
identity with the retrieved historical trees. Reproduce its static measurements:

```bash
python scripts/notebook_recovery_audit.py --sample reports/zenodo-20261118/cohort-audit-v6.local.json --retrieved .local/task95-session/notebook-inputs-v1 --output reports/notebook-source-recheck.json
python scripts/pilot_figures.py --native reports/task95-20261118/native-controls-v3.json --corpus reports/zenodo-20261118/cohort-audit-v6.local.json --output reports/figures/pilot-recheck
```

Matplotlib is already installed in ml26 and is only an optional plotting tool.
Runtime package code remains standard-library-only. No dependency was installed.
Missing private data remains a blocker on a clean clone; use the offline
reproducer for credential-free engineering checks.

## Decisions and proposed division of work

No teammate assignments or contributions are inferred. Proposed review split:

| Workstream | Concrete next deliverable | Dependency |
|---|---|---|
| Scientific evaluator review | Review the 21 labels, identity/connectivity/format defects and tolerances; decide corrected-oracle scope | Independent chemistry assessor and supervisor agreement |
| Notebook recovery | Review pinned notebook 18's syntax/dependency problems, 1727's data/state problems and 242's runtime/dependency requirements | Source/data rights, isolated historical environment and approved dependencies |
| Benchmark integration and paper | Verify receipts, reproduce controls, review report/ethics/AI appendix, build a separate gold-free solver environment | Peer review; model, transport, spending and egress decisions |

Task 88 and 290 immutable registry digests/sizes were rechecked, then explicitly
approved and downloaded (163,479,662 and 249,079,288 compressed bytes). Stopped
inspection succeeded; see [additional-task results](ADDITIONAL_TASKS_INSPECTION.md).
Local image sizes are 641,180,818 and 1,019,849,243 bytes. Native execution is NOT_RUN;
review inputs, rights and controls before advancing those candidates.

The native trusted-reference comparison is complete after the user's explicit
clarification and a Python 3.9 compatibility fix. Both modes produce the same
output hash and verdict. Real solver attempts remain separately blocked.

## Course requirements verified

The [official 2026 description](https://github.com/epfml/ML_course/blob/main/projects/project2/project2_description.pdf)
was retrieved as 97,409 bytes (Git blob `07b6347adefd0924bb04387d7a0f55857113423e`;
transfer hash in [public-read receipt](../reports/task95-20261118/public-reads-v2.json)).
Its text states 17 December 2026 at 16:00, maximum four main report pages in
LaTeX, extra reference/acknowledgement/appendix pages, a 200–400-word ethical-risk
section outside the main page count, and disclosure of AI-tool use in the appendix.
The [current course page](https://www.epfl.ch/labs/mlo/machine-learning-cs-433/)
independently confirms the date. Friday 20 November remains a project-recorded
supervisor milestone, not a separately verified course deadline.

LaTeX compiler availability was checked: pdflatex, lualatex and tectonic were not
found. The report source is a draft; PDF compilation/page-limit verification is
NOT_RUN. No tool was installed to hide that limitation.

Before submission: obtain scientific and teammate review, compile/check the page
count, verify all citations and data rights, agree contributions and license, and
publish only with explicit authorization. Nothing has been staged, committed,
pushed, sent or published in this session.

## Final engineering checks and provenance limits

[Final validation](../reports/task95-20261118/final-validation-v1.json): offline
reproduction passed (206 tests, two opt-in skips); enabling Docker and the verified
SQLite database passed all 208 tests. Ruff lint and formatting passed (70 files).
No Docker containers remained and the Git index was empty.

All final successful scientific receipts have verifiable source/input hashes.
Earlier source revisions were retained or reconstructed only when their complete
SHA-256 matched the recorded digest. One exception remains: the exact source
bytes for the first failed image-inspection attempt (v1) were not retained. Its
original command, error and recorded source hash are preserved; source-byte
verification for that historical failure is UNVERIFIABLE. The successful v2/v3
inspections and final experiments are independently verifiable. This limitation
must not be presented as a fully verified historical source archive.

The [final artifact audit](../reports/task95-20261118/final-artifact-audit-v2.json)
records hash checks, local documentation links, frozen submissions, public-file
screening and the remaining provenance gap. It does not certify absence of every
possible secret or a malicious host-level adversary.
