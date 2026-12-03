# Friday update — Scientific Notebook Agents

20 November 2026 · Evidence measured 18 November · Draft, not sent

Mohamed Amine Hmidi / Mohamed Yebari / Omar Marouane Bensaid
Supervisor: Antonio Lopardo, University of Basel

## 1. Research question and evidence boundary

Can scientific coding tasks be made reproducible and scored by trustworthy
verifiers? We separate input provenance, trusted references, native evaluators,
agent performance and historical notebook metadata. Agents and notebook recovery
remain NOT_RUN; current new experiments are trusted real-input evaluator controls.

## 2. Track A: observed evaluator weaknesses

The task_95 image and source inputs match exactly. A 60-atom Decimal reference
has RMSD 0.00051026 Angstrom, below the 0.00086603-Angstrom quantization bound.
Native run_and_eval and sealed-output eval produce the same file hash/verdict.

Across 21 frozen controls, native scoring accepts both positive cases and rejects
14 negatives. It also accepts three contract violations: changed atom name,
invalid connectivity and malformed fixed PDB columns. Two accepted cases
(remark change and a 0.5-Angstrom local perturbation) need scientific review.
No population error rate or agent score is claimed. Tasks 88/290 now have pinned
local images and inspected inputs; their native controls remain NOT_RUN.

## 3. Track B: definitions and source-level recovery obstacles

Read-only reanalysis confirms 27,271 notebooks, 1,203 historical clean-finish flags
and 879 identical-output flags. The 1,287/947 alternative includes 84/68 timeout
records. The exploratory six-license 426 = 400 + 26 partition is not an approved
allowlist. Three notebooks were retrieved at archived commits and verified against
Git blobs. Findings: syntax/dependency errors (18), unavailable absolute data paths
and missing textual state (1727), compiled dependencies/expensive searches (242).
No notebook has been rerun or scientifically recovered.

## 4. Decisions and next experiment

Request independent review of the task_95 labels, tolerances and native defects;
confirm input rights and whether to use a separately versioned stricter verifier.
Confirm the Zenodo SQL/license/timeout interpretation and the first recoverable
notebook. Choose an approved model/harness and truly separate solver environment
before any agent attempt. Proposed teammate work split is in the handoff; no
ownership is assumed. The final report draft and measured figures are available.

[Real results](TASK95_REAL_RESULTS.md) · [Four slides](../slides/update.md) ·
[Handoff](SESSION_HANDOFF_20261118.md) · [Report draft](../reports/scientific_report.md)
