# Task 95 bounded execution review — 18 November 2026

This curator review authorizes the specific local controls requested by the user.
It is not an independent chemistry assessment or an agent experiment.

The [stopped-container receipt](../reports/task95-20261118/image-inspection-v2.json)
establishes the local linux/amd64 digest
`5198bf29dc812e5cec1c45f5ad366e8ecbac573291b7af0f627de5714a527e9d`,
the six named files, and cleanup without starting the inspection container.
The copied files remain under ignored `.local/task95-session/`, with a mode-0700
parent and mode-0600 files. Gold outputs were not copied or read.

## Code paths reviewed

The entire 12,254-byte evaluator was read as source. Its SHA-256 is
`677f3ed1f0c58ac977da1142d9b6609e9bcb8d1f4d4ed53fd04ea3de4ac19acf`.
It imports NumPy and standard-library modules, reads the two specified public
inputs and prediction, performs bounded coordinate comparisons, and prints a
boolean and reason. No subprocess, network, installation, deletion, dynamic
evaluation or gold-file read appears on this path. Installed NumPy/Python and
the underlying image remain supply-chain assumptions; this is not an exhaustive
image security audit.

The entrypoint SHA-256 is
`3caff8c289501f04c1a6bf90216f2bf1ee114f4ab3d4ce9abfc85ed8642038c2`.
`eval` prints a header then invokes `python /task/eval_script.py`. It does not
invoke a solution. `inspect` reads the instruction and lists dataset/preview
paths. `run_and_eval` runs a mounted solution before the same evaluator; this
mode is prohibited for untrusted or agent-produced code in the gold-bearing image.
Its trusted-reference compatibility check, if performed, is reported separately.
Requirements contain only unpinned `numpy`; runtime versions must be measured.

The inspected evaluator and instruction match pinned Hugging Face metadata.
The image has no task tag; its immutable digest, exact input bytes, instruction,
and evaluator jointly establish the task identity. The runner accepts this
specific reviewed digest/contract combination without requiring a mutable tag.
The previous tag guard remains for all other real images. This is an explicit
identity attestation, not an unverified tag substitution.

## Controls and acceptance

[Frozen controls](../reports/task95-20261118/prepared-controls-v1.json) contain
21 curator-authored cases, their labels, source/output hashes and three separate
oracle policies. Labels were frozen before native evaluation. Decimal arithmetic
at 50-digit precision constructs the reference without importing the verifier;
a hand-calculated synthetic 90-degree rotation/translation tests that reference.
The floating-point oracle checks every real atom and record independently.
Three-decimal rounding has a vector error bound of sqrt(3)*0.0005 Angstrom.
This quantization argument is not approval of a biological error tolerance.

Atom-name mutation, dangling CONECT records and malformed fixed columns are
contract controls. Remark changes and the localized 0.5-Angstrom perturbation
are REVIEW_REQUIRED. A native acceptance of those two does not count as an
established scientific error. Human labels and population error rates remain
unavailable. Real inputs plus authored perturbations are not real agent outputs.

## Execution boundary and limits

Reuse the existing private evaluation lifecycle and frozen-submission checks.
Use nonroot UID/GID 65534, network none, read-only root, all capabilities dropped,
no-new-privileges, 1 CPU, 2 GiB RAM with no extra swap, 128 PIDs, 64 MiB noexec
temporary storage, bounded logs, 20-second evaluator wait, and ownership-labelled
cleanup. Only a single frozen prediction directory is mounted read-only.
Neither the repository nor host home nor Docker socket is mounted. Required-file
absence controls mount a directory containing only a harmless marker.

The original image contains private resources and is used only by trusted
evaluation. These flags do not establish a boundary for a solver with access to
the host daemon. No blinded solver is launched here. Native text parsing is bound
to this exact image/evaluator and rejects ambiguous or duplicate verdict lines;
exit zero alone remains unscored. Failures and cleanup are retained.

The user authorized local real-data controls and source inspection; redistribution
rights are still unresolved, so no real public solver bundle is released.

## Executed review addendum

The initial design above is retained. Final evidence is in
[prepared v3](../reports/task95-20261118/prepared-controls-v3.json) and
[native v3](../reports/task95-20261118/native-controls-v3.json). The only reference
compatibility change replaced zip(strict=True), unavailable in Python 3.9, with
an explicit four-element calculation. All prediction hashes stayed identical.
Docker logging now explicitly disables compression with the one-file cap.

After the user's explicit clarification, the trusted native run_and_eval
comparison was executed with two read-only authored-file mounts and a 1 MiB
prediction tmpfs. It matched the separate eval reference hash and verdict;
[receipt](../reports/task95-20261118/native-compatibility-v2.json). The original
image still contains gold and remains restricted to trusted evaluation.
