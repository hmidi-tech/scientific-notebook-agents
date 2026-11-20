# Task 95: real-input and native-evaluator results

18 November 2026. **TESTED_REAL trusted controls; agent/model execution NOT_RUN.**
The benchmark remains unsuitable for agent scoring until the observed verifier
defects, data rights and independent scientific review are resolved.

## Verified environment and inputs

Docker Desktop 4.99.0 / Engine 29.9.3 runs the existing linux/amd64 image
`hananemoussa/d3-gym@sha256:5198bf29dc812e5cec1c45f5ad366e8ecbac573291b7af0f627de5714a527e9d`.
Local size: 689,251,899 bytes. Workdir `/task`; entrypoint `/task/entrypoint.sh`;
no default CMD or explicit user. Runtime inspection measured Python 3.9.25 andw
NumPy 2.0.2. The host tests use the existing ml26/Python 3.12.14.

| File | Bytes | SHA-256 |
|---|---:|---|
| VALSARTAN.pdb | 5,125 | `71bb8b00b701448790539b6b66db6b02c980b9c70d5fd37ffa0dc29c59db4fb2` |
| tran.txt | 412 | `05417fac9ece6eeeabbfebf420355fe9c3c1d82d0f0f7251d9531b841bdf7d5a` |
| eval_script.py | 12,254 | `677f3ed1f0c58ac977da1142d9b6609e9bcb8d1f4d4ed53fd04ea3de4ac19acf` |
| entrypoint.sh | 2,283 | `3caff8c289501f04c1a6bf90216f2bf1ee114f4ab3d4ce9abfc85ed8642038c2` |

Both image inputs exactly match the previously hashed SENSAAS source snapshots.
Image evaluator and public instruction match pinned Hugging Face metadata; the
evaluator AST matches too. Hash identity does not establish redistribution rights.
Inputs are under `/task/benchmark/datasets/sensaas/examples/`; the required output
is `/task/pred_results/SavePDBtran_pred.pdb`. No `/task/datasets` alias was assumed.

## Independent reference and numerical checks

The real input has 60 HETATM records, 62 CONECT records, one REMARK and one TER.
Coordinates are finite and atom serials unique. The 4-by-4 matrix has last row
[0,0,0,1], determinant 1.0000000000000016, maximum orthogonality error
1.3322676295501878e-15 and translation norm 11.47069522861394 Angstrom.

An authored 50-digit Decimal reference computes q = Rp + t, preserving every
non-coordinate field. It never reads a gold output or imports the independent
floating-point oracle. A hand-calculated synthetic rotation/translation checks
its convention. All real atoms are compared against the separate float oracle.
The output hash is `caa4a992b46aaee0257c3e025719e7210b76d6bccf140666e572c3e9872bddd6`.

| Measurement | Observed value (Angstrom) |
|---|---:|
| Per-atom vector RMSD | 0.000510255765555916 |
| Maximum atom error | 0.0006884040468270572 |
| Maximum pairwise-distance change | 0.0012291788409055648 |
| Three-decimal coordinate quantization bound | 0.0008660254037844386 |

The maximum coordinate error is below the quantization bound. Atom identities
and all other records are preserved. The pairwise scan now uses constant
auxiliary memory, retaining its quadratic running time. This is a small-molecule
oracle, not an unbounded macromolecular geometry engine. Experimental policies
remain separate from native D3 semantics and human-approved physical tolerances.

## Native measurements

Labels and hashes for 21 controls were frozen before native evaluation: two
positives, 17 authored contract negatives, and two REVIEW_REQUIRED cases.
All 21 ran in separate bounded containers; all exited zero and were removed.
Scientific verdicts were parsed independently of process exit: seven accepted,
14 rejected. Total lifecycle wall time was 13.5412 seconds; peak RSS was not
measured. CPU/RAM caps are limits, not measured consumption.

| Control group | Native result | Interpretation |
|---|---|---|
| Correct three-decimal output, CRLF variant | 2/2 accepted | Positive compatibility established |
| Wrong transforms, missing/wrong filename, atom count, NaN/Inf, reordered atoms, reflection, scale | 14/14 rejected | These particular wrong outputs are detected |
| Changed atom name | Accepted | Coordinate agreement does not preserve original atom identity |
| Dangling CONECT record | Accepted | Invalid connectivity goes unchecked |
| Malformed fixed coordinate columns, correct numbers appended elsewhere | Accepted | Flexible parser admits a nonconforming PDB representation |
| Changed REMARK | Accepted | REVIEW_REQUIRED: metadata preservation scope is ambiguous |
| Single-atom displacement of nominal 0.5 Angstrom | Accepted | REVIEW_REQUIRED: RMSD 0.06461143, maximum error 0.50046283; tolerance not approved |

The three contract failures are observed native acceptances of independently
constructed invalid artifacts. They are not inferred from the coordinate-only
oracle. No human annotation set or population false-positive rate is claimed.
The stricter record policy rejects all three, but its own numerical tolerances
still need domain review. No new scientific tolerance was fitted to agent scores.

![Measured decisions](../reports/figures/pilot-20261118-v2/task95-decisions.png)

Full per-control native, coordinate, geometry and record verdicts, reasons and
hashes: [native receipt](../reports/task95-20261118/native-controls-v3.json),
[CSV](../reports/figures/pilot-20261118-v2/native-controls.csv),
[frozen design](../reports/task95-20261118/prepared-controls-v3.json).

## Boundary, failures and remaining gates

Only frozen predictions were mounted read-only. Containers ran as UID/GID 65534,
network none, read-only root, dropped capabilities, no-new-privileges, 1 CPU,
2 GiB RAM/no extra swap, 128 PIDs, 64 MiB temporary space, bounded logs and a
20-second evaluation wait. No repository, home or Docker socket was mounted.
The [runtime probe](../reports/task95-20261118/runtime-v1.json) observed no host
home or Docker socket at ordinary paths; it also confirmed the original image
contains gold. This checks the evaluator mount boundary, not a gold-free solver
boundary or resistance to container escape. No gold file was read or copied.

The first static inspection failed on Docker's absent CMD field; the corrected
inspection used map lookup. The first evaluator attempt failed before starting
because Docker's local log driver disallowed compression with max-file=1.
Explicit `compress=false` fixed that incompatibility while preserving the 1 MB
log limit. Both failure receipts remain unchanged. See the
[execution review](TASK95_EXECUTION_REVIEW.md).

Native `run_and_eval` compatibility is now TESTED_REAL. After automatic review
initially rejected the mounted-reference command, the user explicitly clarified
approval. The first actual attempt failed because the image's Python 3.9 lacks
`zip(strict=True)`. An explicit four-element calculation fixed compatibility;
all 21 controls were frozen and rerun, with every prediction hash unchanged.
The native reference produced the identical SHA-256 and positive verdict as
sealed-output eval. The [compatibility receipt](../reports/task95-20261118/native-compatibility-v2.json)
preserves commands, runtime versions, output hash and owned cleanup. The failed
attempt remains in native-compatibility-v1.json. This single trusted control does
not establish equivalence for untrusted solutions or every task. No solver or
model call was involved.

G0 metadata and G2 environment pass. G1 rights/public-package gate is blocked.
G3's trusted reference has measured evidence, but formal acceptance is blocked
by G1 and human review. G4 scientific evaluator acceptance is blocked by the
observed defects and review. G5/G6 agent runs/repetitions are NOT_RUN. The
registry deliberately keeps these acceptance gates distinct from execution.
