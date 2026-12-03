# Current image inspection — task_88, 18 November 2026

The user-approved digest-pinned image is now local and inspected without starting.
Identified inputs, instruction and evaluator have verified hashes; instruction and
evaluator match pinned metadata. Native controls, independent reference, scientific
review and agent attempts remain NOT_RUN. Data rights and complete public packaging
remain unresolved. See [measured input inventory](../../../docs/ADDITIONAL_TASKS_INSPECTION.md).

The following card retains the earlier metadata-stage assessment. Statements about
Docker absence or unknown image bytes below are historical, superseded above.

---

# task_88 — Bioinformatics

**Candidate only: METADATA_INSPECTED PASS. Real execution and evaluator validation NOT_RUN.**

Select the longest protein isoform for each gene, retaining FASTA records and detecting NCBI or Ensembl header conventions. This is biological sequence preprocessing; the supplied preview comes from a repository test dataset, not a newly measured biological experiment.

[Original public instruction](../instructions/task_88.txt) is preserved byte for byte.
[Official dataset revision](https://huggingface.co/datasets/osunlp/D3-Gym/tree/8499689ac98882a7cac9b5ef9e93365cc37df57e), row 87;
[source repository](https://github.com/davidemms/OrthoFinder). D3 source commit: UNKNOWN.
The separately inspected current source commit is `43f9bc7273a33d2e7a4e8d1c55b5117ed7f08a42`.
Accessed 17 November 2026. Hashes: [source receipt](../../../docs/sources/pilot_20261117.json).

| Dimension | Observation |
|---|---|
| Operation | Gene grouping and longest isoform selection |
| Data modality | Protein FASTA |
| Determinism | Expected deterministic except unspecified ties and header conventions; not measured |
| Image | `hananemoussa/d3-gym:task_88`; registry 163,479,662 bytes, linux/amd64 |
| Immutable registry digest | `sha256:704abce16f89f4113831a64176a63fb33f27473f07850bc8c93593dac77b60f9`; local digest UNKNOWN |
| Runtime / peak RAM | UNKNOWN; proposed 1 CPU / 2 GB / 300 s is a review budget, not evidence of adequacy |
| Code license | [GPL-3.0 (version text inspected; or-later grant not established)](https://github.com/davidemms/OrthoFinder/blob/43f9bc7273a33d2e7a4e8d1c55b5117ed7f08a42/License.md) |
| Dataset / redistribution rights | UNKNOWN / BLOCKED; code license is insufficient |
| Evaluator | Compares FASTA contents against private gold, with count/overlap/length tolerances and format/duplicate checks. |
| Parser | Static text contract observed; real image contract UNKNOWN, production parser disabled |
| Assessor | Static curator review; independent human review NOT_RUN |

## Public input inventory (incomplete until image inspection)

- `benchmark/datasets/OrthoFinder/tests/ArgumentCombinations/FileStore/Mycoplasma/Mycoplasma_hyopneumoniae_small.faa` → proposed export `datasets/OrthoFinder/tests/ArgumentCombinations/FileStore/Mycoplasma/Mycoplasma_hyopneumoniae_small.faa`; image bytes/hash/rights UNKNOWN.

Preview field hash: `2e477cfdb616787772a700b8e1b895d23c35f3de03c5347d4c87e18c06a695c5`. Actual `*_preview.txt` names are UNKNOWN.
No complete data file is reconstructed from an excerpt. No private path is part of an export.

## Output contract

- `pred_results/Mycoplasma_hyopneumoniae_small.faa` — FASTA; shape: One retained isoform per gene; complete input file set unknown; units: Protein sequences: amino acid characters; precision: Sequence content is discrete; upstream oracle nevertheless permits partial overlap.

## Validation and limitations

- METADATA_INSPECTED: **PASS** — Pinned official row, instruction, preview, evaluator text and registry metadata inspected; no task execution.
- PUBLIC_BUNDLE_AUDITED: **BLOCKED** — Image inputs, full preview filenames, hashes, rights and path mapping unverified.
- ENVIRONMENT_AVAILABLE: **BLOCKED** — docker version/info exit 127; registry digest is not a locally inspected image.
- REFERENCE_CHECKED: **NOT_RUN** — No approved reference/control execution.
- EVALUATOR_VALIDATED: **NOT_RUN** — Static source review only; no positive/negative real evaluator execution.
- AGENT_RUN_VALIDATED: **NOT_RUN** — Fresh isolated solver, model transport and experiment authorization absent.
- REPEATED_MEASUREMENT: **NOT_RUN** — No real agent attempt or repetition protocol execution.

- Input file inventory and tie handling are not exhaustive in the instruction. Do not infer missing inputs from private gold filenames.
- Tolerance-based sequence overlap does not establish exact longest-isoform selection or faithful headers. Requires independent gene-level controls.
- The public instruction gives no exhaustive file list; one input filename is observed in the preview.
- Equal-length tie policy is unspecified. No claim that the visible bacterial sample exercises alternative isoforms or Ensembl parsing.

Next unblock action: Inspect approved image inputs and licenses; confirm input inventory and useful isoform diversity; validate oracle on wrong, omitted, duplicated and renamed sequences.

This card and registry are curator materials, never solver mounts. The solver receives
only reviewed instruction/data/previews in a fresh isolated environment. Private gold,
reference code and evaluator inventories are described in the
[curator audit](../../../docs/PILOT_EVALUATOR_AUDIT.md), never supplied as solver hints.
