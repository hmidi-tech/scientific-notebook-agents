# task_95 — Chemistry

**Real trusted reference and native controls measured; scientific benchmark acceptance BLOCKED.**

Apply the prescribed rigid transformation to the PDB coordinates while preserving
atom identity and PDB format. The [original instruction](../instructions/task_95.txt)
is unchanged. This card is curator-only and never solver-visible.

| Dimension | Verified state |
|---|---|
| Source | SENSAAS/sensaas; packaged commit unknown; separately inspected source f78fafda4407c9da63c06e9f536d31931c39425e |
| Image | Local linux/amd64, sha256:5198bf29dc812e5cec1c45f5ad366e8ecbac573291b7af0f627de5714a527e9d |
| Runtime | Python 3.9.25, NumPy 2.0.2; nonroot read-only evaluation works |
| Inputs | Exact image/source byte matches: VALSARTAN.pdb (5,125 bytes), tran.txt (412 bytes) |
| Paths | /task/benchmark/datasets/sensaas/examples/; public exporter alias remains unverified |
| Output | pred_results/SavePDBtran_pred.pdb; 60 HETATM records |
| Native contract | Reviewed task95_text_v1, bound to exact image/evaluator digest |
| Trusted reference | Decimal calculation plus separate float oracle; RMSD 0.0005102558 Angstrom |
| Native controls | 21 executed: 3 authored contract negatives accepted; 2 other acceptances need review |
| Native compatibility | Trusted run_and_eval and sealed eval agree on output hash and verdict |
| Rights/review | Code BSD-3-Clause; per-input rights UNKNOWN; independent human review NOT_RUN |
| Agent/model | NOT_RUN; original image must never host an untrusted solver |

G0/G2 PASS; G1 BLOCKED; G3 BLOCKED as an acceptance gate despite measured
reference evidence; G4 BLOCKED by observed defects/review; G5/G6 NOT_RUN.
The original native evaluator is unchanged. The three independent policies remain
experimental, not supervisor-approved scientific tolerances.

See [full real measurements and hashes](../../../docs/TASK95_REAL_RESULTS.md),
[controls](../../../reports/task95-20261118/native-controls-v3.json),
[static inspection](../../../reports/task95-20261118/image-inspection-v3.json),
[compatibility](../../../reports/task95-20261118/native-compatibility-v2.json).
Earlier synthetic receipts remain separate and unchanged; 48/48 synthetic
policy/control agreement was not a real-evaluator result.
