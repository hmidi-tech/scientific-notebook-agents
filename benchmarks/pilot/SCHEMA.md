# Pilot registry v1 and existing manifest adapter

`tasks.json` is versioned curator metadata, loaded by
`scientific_notebook_agents.d3.registry.load_registry`. Schema version 1 is separate
from the package release version (0.1.0). Unknown values are JSON null, unavailable
experiments are NOT_RUN, and source metadata are REAL_METADATA, not TESTED_REAL
scientific execution. Fixtures use SYNTHETIC.

| Object | Contract |
|---|---|
| Registry | Exact keys: schema_version, benchmark_id, package_version, evidence_type, scope, tasks. Unique task IDs. CURATOR_ONLY. |
| Task | Source, upstream receipt, public_bundle, outputs, environment, evaluation, validation, licenses, limitations, next_action, card_path, discipline and purpose. Unknown top-level fields rejected. |
| Source | Original repository URL; D3-packaged commit null unless evidenced; separately inspected current commit and license URL. These revisions must not be conflated. |
| Public bundle | Byte-preserved instruction and SHA-256; metadata preview hash; explicit data paths with sizes/hashes or null; preview file list; inventory completeness, path mapping and content-review receipt. An empty preview list means unknown image filenames, not an exhaustive absence. |
| Output contract | Relative pred_results/ paths, formats, shape/units/precision with unknowns explicit, and the public basis of the contract. |
| Environment | Tag, remote digest/size/platform separate from local digest; solver image separate; runtime versions/resource measurements null; proposed caps explicitly not approved. |
| Evaluation | Hash, abstract oracle, static script text format, actual image contract/parser independently null, reviewer and review status. No script or reference payload. |
| Stage | Exactly status (PASS/FAIL/BLOCKED/NOT_RUN), timezone-aware timestamp, evidence references and reason. Seven independent stages; PASS needs evidence and prerequisite PASS. |
| Rights | Metadata declaration, repository code license, dataset rights and redistribution status independently recorded. |

The validator checks instruction bytes, canonical paths, disjoint export types,
image/task agreement, digest syntax, evidence and stage consistency. A public-audit
PASS additionally needs full hashes, rights, verified mapping and a review hash.
An environment PASS needs a local digest. Evaluator PASS needs a reviewed image
verdict contract. Review references are attestations: the validator cannot prove
that a human reviewed data contents, or that a submitted review hash is honest.

## Explicit upstream mapping

| Native Hugging Face field | Pilot mapping | Unsupported/unknown |
|---|---|---|
| task_id | task_id | No implicit ID substitution |
| original_repo | source.repo_url | Packaged commit absent |
| discipline | discipline | No inferred domain relabeling |
| task_instruction | instructions/task_ID.txt, exact UTF-8 hash | Paths retained; image path alias unknown |
| dataset_previews | preview metadata hash, candidate data filenames | Truncated previews are not full datasets; actual preview filenames unknown |
| eval_script | private-side hash/static curator review | Never copied into solver inputs; image version equivalence unknown |

`export_registered_inputs(registry_path, task_id, manifest_path, destination)`
checks PUBLIC_BUNDLE_AUDITED, task/source/evidence identity, exact public inventory
and hashes, then calls the existing `export_solver_inputs`. The existing
`TaskManifest` still requires actual local files, license states, restricted
inventories and the 10 MB reviewed export cap. There is no speculative production
manifest filled with nonexistent files. The registry never supplies private paths
to the public exporter. Additional review is needed if real inputs exceed its cap.

Original instructions commonly say benchmark/datasets/; the existing exporter
allows datasets/. Record a verified image/workspace alias before adaptation, or
keep the task BLOCKED. Never silently rewrite the instruction to hide the mismatch.

The three packaging tests use authored PDB-like, FASTA and CSV bytes labelled
SYNTHETIC. They test hashes and boundaries, not chemical/biological/geospatial
correctness. An agent-independent runner can consume `load_registry`, `readiness`
and the guarded exporter; actual provisioning/agent launch remains disabled.
