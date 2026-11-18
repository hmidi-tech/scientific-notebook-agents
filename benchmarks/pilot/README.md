# D3 scientific task pilot — 0.1.0

**Friday milestone: 20 November 2026. Candidate package, not a validated benchmark.**
Three official task entries are inspected at Hugging Face revision
`8499689ac98882a7cac9b5ef9e93365cc37df57e`. Task_95 has real trusted reference/evaluator controls; no model was run.
The final course submission target, 17 December 2026, is a separate deliverable.

| Candidate | Scientific operation / outputs | Source repository | Registry image size | Validation / principal blocker |
|---|---|---|---:|---|
| [task_95](cards/task_95.md) · Chemistry | Molecular coordinate transform / PDB | [SENSAAS/sensaas](https://github.com/SENSAAS/sensaas) | 171,377,184 B | Real controls measured; native contract failures, rights/review block acceptance |
| [task_88](cards/task_88.md) · Bioinformatics | Longest protein isoforms / FASTA | [davidemms/OrthoFinder](https://github.com/davidemms/OrthoFinder) | 163,479,662 B | Metadata PASS; exact selection and complete input inventory unverified |
| [task_290](cards/task_290.md) · Geographic Information Science | Universal kriging / CSV, PNG, text | [GeoStat-Framework/GSTools](https://github.com/GeoStat-Framework/GSTools) | 249,079,288 B | Metadata PASS; data rights, grid convention and runtime unverified |

Sizes are registry-reported compressed metadata, not local disk/RAM measurements.
All tags advertise linux/amd64; immutable registry digests are in [tasks.json](tasks.json).
All three approved images are local; only task_95 was started for trusted controls. No candidate is accepted for model scoring yet.

| Stage | task_95 | task_88 | task_290 |
|---|---|---|---|
| METADATA_INSPECTED | PASS | PASS | PASS |
| PUBLIC_BUNDLE_AUDITED | BLOCKED | BLOCKED | BLOCKED |
| ENVIRONMENT_AVAILABLE | PASS | BLOCKED | BLOCKED |
| REFERENCE_CHECKED | BLOCKED (reference measured) | NOT_RUN | NOT_RUN |
| EVALUATOR_VALIDATED | BLOCKED (defects measured) | NOT_RUN | NOT_RUN |
| AGENT_RUN_VALIDATED | NOT_RUN | NOT_RUN | NOT_RUN |
| REPEATED_MEASUREMENT | NOT_RUN | NOT_RUN | NOT_RUN |
| Data redistribution rights | UNKNOWN | UNKNOWN | UNKNOWN |
| Human assessor review | NOT_RUN | NOT_RUN | NOT_RUN |

## Inspect locally

```bash
python scripts/pilot_registry.py
python -m pytest -q tests/test_pilot_registry.py
bash scripts/reproduce_local.sh
```

These commands are offline. A registry PASS means the metadata schema and stored
instruction hashes passed checks; it never means the scientific task passed.
`readiness()` provides separate stage denominators; agent success remains null.

## Selection decisions

- Retained `task_95`, with explicit parser/format limitations.
- Replaced provisional `task_96` with `task_88`: its preview uses TARA identifiers
  while the inspected sourmash files use GCF identifiers and different schemas.
  The instruction also omits a threshold fixed inside the evaluator. This does
  not prove which bytes are in the uninspected image; it prevents silently using
  current source files as equivalent inputs. `task_88` has a matching visible
  source excerpt and a sequence-comparison oracle, still requiring validation.
- Replaced `task_291` with `task_290`: the former does not check regression values
  or PNG decoding, and makes its gold row-count check optional. The latter
  requires private numeric fields, finite values and decoded images.
- Screened `task_212` as an alternative and rejected it: if gold is absent its
  script compares predictions to themselves. No exploit or upstream script ran.

These are purposive choices made before any model scores. They do not establish
representativeness or a ranking of models. See the [static evaluator audit](../../docs/PILOT_EVALUATOR_AUDIT.md).

## Package boundaries and distribution

This directory is **CURATOR_ONLY**. Cards, registry, source links and evaluation
metadata must never be mounted into a solver. Verbatim instructions are retained
for provenance, with [attribution](THIRD_PARTY_NOTICES.md); they are not a complete
public task bundle. No dataset, reference solution, gold or evaluator source is
redistributed here. The student package has no agreed redistribution license yet.

The public bundle consists only of the unchanged instruction, verified allowlisted
datasets and approved previews. The private bundle is fetched/hosted separately
by trusted evaluators under reviewed rights. The execution envelope requires both
a pinned evaluator image and a separately audited gold-free solver image. The
evidence bundle joins public hashes, private-side evaluator revision and sealed
submission hashes; none of these makes the curator workspace safe for a solver.

The [schema and adapter](SCHEMA.md) extend the existing manifest/exporter. They do
not replace it or claim to implement the native D3 format. Real export is blocked
until inputs, licenses, mapping and content review are complete. See the
[image checklist](../../docs/D3_IMAGE_CHECKLIST.md),
[Apertus protocol](../../docs/APERTUS_EVALUATION_PROTOCOL.md) and
[pilot methodology](../../docs/BENCHMARK_METHODS.md).
