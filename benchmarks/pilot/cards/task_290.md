# Current image inspection — task_290, 18 November 2026

The user-approved digest-pinned image is now local and inspected without starting.
Identified inputs, instruction and evaluator have verified hashes; instruction and
evaluator match pinned metadata. Native controls, independent reference, scientific
review and agent attempts remain NOT_RUN. Data rights and complete public packaging
remain unresolved. See [measured input inventory](../../../docs/ADDITIONAL_TASKS_INSPECTION.md).

The following card retains the earlier metadata-stage assessment. Statements about
Docker absence or unknown image bytes below are historical, superseded above.

---

# task_290 — Geographic Information Science

**Candidate only: METADATA_INSPECTED PASS. Real execution and evaluator validation NOT_RUN.**

Interpolate German temperature observations using universal kriging with a latitude drift and a fitted spherical variogram. The task combines spatial statistics, numeric raster fields and plots, enabling checks beyond artifact existence.

[Original public instruction](../instructions/task_290.txt) is preserved byte for byte.
[Official dataset revision](https://huggingface.co/datasets/osunlp/D3-Gym/tree/8499689ac98882a7cac9b5ef9e93365cc37df57e), row 289;
[source repository](https://github.com/GeoStat-Framework/GSTools). D3 source commit: UNKNOWN.
The separately inspected current source commit is `a31e5fc514126fc82abcfc52b67c3d2b62a348dc`.
Accessed 17 November 2026. Hashes: [source receipt](../../../docs/sources/pilot_20261117.json).

| Dimension | Observation |
|---|---|
| Operation | Variogram fitting and spatial interpolation |
| Data modality | Station table, border coordinates, raster CSV and PNG |
| Determinism | Numerical fit may depend on library versions, grid conventions and platform; not measured |
| Image | `hananemoussa/d3-gym:task_290`; registry 249,079,288 bytes, linux/amd64 |
| Immutable registry digest | `sha256:dcf820f89c0b7418ca062855df51acd3ed499d0d92e9b11a7c7a7527897914b2`; local digest UNKNOWN |
| Runtime / peak RAM | UNKNOWN; proposed 1 CPU / 2 GB / 300 s is a review budget, not evidence of adequacy |
| Code license | [LGPL-3.0 (version text inspected; or-later grant not established)](https://github.com/GeoStat-Framework/GSTools/blob/a31e5fc514126fc82abcfc52b67c3d2b62a348dc/LICENSE) |
| Dataset / redistribution rights | UNKNOWN / BLOCKED; code license is insufficient |
| Evaluator | Mandatory gold field comparison, shape and finite-value checks, model parameter checks and PNG decoding. Plot scientific meaning is not independently assessed. |
| Parser | Static text contract observed; real image contract UNKNOWN, production parser disabled |
| Assessor | Static curator review; independent human review NOT_RUN |

## Public input inventory (incomplete until image inspection)

- `benchmark/datasets/GSTools/examples/08_geo_coordinates/de_borders.txt` → proposed export `datasets/GSTools/examples/08_geo_coordinates/de_borders.txt`; image bytes/hash/rights UNKNOWN.
- `benchmark/datasets/GSTools/examples/08_geo_coordinates/temp_obs.txt` → proposed export `datasets/GSTools/examples/08_geo_coordinates/temp_obs.txt`; image bytes/hash/rights UNKNOWN.

Preview field hash: `be613285b7f0bd51d08b3c0bf8620507ae9b432cca5a7de291123d9c72ac284d`. Actual `*_preview.txt` names are UNKNOWN.
No complete data file is reconstructed from an excerpt. No private path is part of an export.

## Output contract

- `pred_results/pred_01_dwd_krige_variogram.png` — PNG; shape: UNKNOWN; units: UNKNOWN; precision: UNKNOWN.
- `pred_results/pred_01_dwd_krige_temp_field.csv` — CSV; shape: Latitude by longitude; endpoint convention unresolved; units: Latitude/longitude degrees; temperature unit requires source review; precision: UNKNOWN.
- `pred_results/pred_01_dwd_krige_mean_field.csv` — CSV; shape: Same grid as temperature field; units: Same temperature unit; precision: UNKNOWN.
- `pred_results/pred_01_dwd_krige_temperature_maps.png` — PNG; shape: UNKNOWN; units: UNKNOWN; precision: UNKNOWN.
- `pred_results/pred_01_dwd_krige_cross_section.png` — PNG; shape: UNKNOWN; units: UNKNOWN; precision: UNKNOWN.
- `pred_results/pred_01_dwd_krige_model_info.txt` — text; shape: UNKNOWN; units: Range unit in evaluator: km; confirm fitted model scale; precision: UNKNOWN.

## Validation and limitations

- METADATA_INSPECTED: **PASS** — Pinned official row, instruction, preview, evaluator text and registry metadata inspected; no task execution.
- PUBLIC_BUNDLE_AUDITED: **BLOCKED** — Image inputs, full preview filenames, hashes, rights and path mapping unverified.
- ENVIRONMENT_AVAILABLE: **BLOCKED** — docker version/info exit 127; registry digest is not a locally inspected image.
- REFERENCE_CHECKED: **NOT_RUN** — No approved reference/control execution.
- EVALUATOR_VALIDATED: **NOT_RUN** — Static source review only; no positive/negative real evaluator execution.
- AGENT_RUN_VALIDATED: **NOT_RUN** — Fresh isolated solver, model transport and experiment authorization absent.
- REPEATED_MEASUREMENT: **NOT_RUN** — No real agent attempt or repetition protocol execution.

- Instruction specifies 47–56.1 degrees N and 5–16.1 degrees E at 0.1-degree resolution but not endpoint inclusion. Exact dimensions remain unverified.
- Public endpoints and evaluator arange conventions need reconciliation; do not convert evaluator comments into a verified shape.
- Image compressed size exceeds 200 MB; no pull approved. Runtime and peak RAM are unmeasured.
- Gold numeric tolerances and directional-gradient check need domain review; valid PNG encoding is not scientific plot validation.
- Source code license does not settle rights of DWD observations or border coordinates.

Next unblock action: Review DWD/border data rights, approve image inspection and determine pinned GSTools/runtime versions; compare justified numeric controls and plot review.

This card and registry are curator materials, never solver mounts. The solver receives
only reviewed instruction/data/previews in a fresh isolated environment. Private gold,
reference code and evaluator inventories are described in the
[curator audit](../../../docs/PILOT_EVALUATOR_AUDIT.md), never supplied as solver hints.
