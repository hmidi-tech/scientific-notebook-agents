# Current execution update — 18 November 2026

Task_95 now has 21 real native controls and observed identity/connectivity/format acceptances. Image evaluator identity is verified for all three tasks. Tasks 88/290 remain source-inspected only.

See [verified real results](TASK95_REAL_RESULTS.md) and [current status](STATUS.md).

---

## Historical observations and earlier protocol (retained)

The text below records the state before the current execution update. Statements
about missing Docker/images or unrun task_95 controls are historical. Current
authorization comes from the user, not this manual runbook.

# Pilot evaluator audit — curator only, 17 November 2026

**STATIC_SOURCE_INSPECTION. No third-party evaluator was imported or executed.**
Source: official [D3 metadata](https://huggingface.co/datasets/osunlp/D3-Gym/tree/8499689ac98882a7cac9b5ef9e93365cc37df57e),
revision `8499689ac98882a7cac9b5ef9e93365cc37df57e`; canonical row and script hashes
are in [the receipt](sources/pilot_20261117.json). Raw rows remain ignored under
`data/raw/pilot-20261117/`. This audit must not enter a solver prompt or filesystem.
No reference values or private code are reproduced here.

| Task | Static observation | Required positive/negative controls before acceptance |
|---|---|---|
| 95, retained | Recomputes transform; atom count and RMSD <=0.1 Angstrom; searches alternate coordinate columns. Format/identity preservation is not fully checked. Script prints Success: boolean and Reason. | Independently justified transformed structure; unchanged coordinates; wrong atom identities with matching coordinates; malformed columns; missing atoms; nonfinite coordinates. Review tolerance against public rounding requirements. |
| 88, replacement for 96 | Requires gold FASTA; count ratio 0.8–1.2, sequence overlap at least 80% both ways, mean length at least 70% of gold, amino acid/duplicate-header checks. Ensembl uniqueness is conditional. Script prints Result: PASS/FAIL. | Exact longest isoforms, ties, shorter isoforms, omissions, renamed/duplicated genes and altered sequence content. Assess whether partial overlap can be accepted for this scientific contract; otherwise reject the candidate or version a separately reported stricter evaluator. |
| 290, replacement for 291 | Requires gold fields; computes field RMSE/R-squared, finite checks, model constraints and PNG decode. RMSE limits 2.5 (temperature) and 2.0 (mean); R-squared floor 0.60. Script prints Result: boolean. | Justified reference; wrong grid, transposed lat/lon, constant/NaN fields, wrong units, degenerate gold variance, malformed PNG, valid but scientifically irrelevant PNG. Human review of plot meaning and tolerance justification remains necessary. |
| 96, excluded | Preview and currently inspected sourmash data disagree. Instruction leaves the classification threshold unspecified; evaluator fixes it at 0.1, allows fraction error 0.05 and substring lineage checks. Nonfinite-fraction checks appear incomplete. | Obtain exact image data/version and upstream explanation before reconsidering. The source discrepancy is observed; synthetic provenance of image inputs is NOT established. |
| 291, excluded | Checks file existence, minimal CSV width, text keywords, PNG byte size; optional gold row count with swallowed read errors. It never verifies fitted regression values or image decoding. | A correct reference and equal-shape incorrect science would be necessary controls. No runtime false-pass rate is claimed from this static defect. |
| 212, screened out | Missing gold directory falls back to predictions as reference. | Require gold presence before any reconsideration; do not silently patch and call it native reproduction. |

These findings are curator assessments, not independent human annotations. All
real EVALUATOR_VALIDATED stages are NOT_RUN. Standard-library packaging tests do
not execute these scripts or demonstrate an observed upstream false positive.

## Private inventory (metadata only)

The pinned D3 README documents `/task/eval_script.py`, `/task/gold_results/` and
`/task/entrypoint.sh` in each original image. Exact contents/hashes of those image
paths are UNKNOWN. A reference-program path is not documented in its image tree;
`gold_program.py` is observed in workflow inputs, not proven present in every image.
The source metadata's evaluator string is hashed but not guaranteed identical to
the image evaluator. Fetch private resources in an approved trusted environment,
verify identities and keep their inventories outside the public solver bundle.

## Native versus separated evaluation

The [pinned public repository tree](https://github.com/OSU-NLP-Group/D3-Gym/tree/5c981359b0e1cde597e7f1142bb8ddc7ea0c3cdb)
was freshly inspected: it contains workflow and training sources but no image
entrypoint/Dockerfile. The README documents `inspect`, `run_and_eval` with mounted
solution.py, and `eval` with precomputed predictions. Their internal command
routing, data aliases, exit conventions and task-specific wrapping cannot be
certified from that README or the metadata's __main__ text.

Our existing private lifecycle invokes `eval` on sealed predictions and never runs
solution code in the gold-bearing image. A static print format is insufficient to
enable a production parser. `json_v1` remains the authored fixture contract;
real image verdicts stay BLOCKED_UNVERIFIED_FORMAT until inspected and tested.
Equivalence of native run_and_eval and separate eval is UNVERIFIED. Future trusted
controls must compare the same artifacts, environment and evaluator revision,
recording output mutations, working directory, status and logs. No solver may be
launched in the original image or from this gold-exposed research session.

## Task 95 P1 follow-up — 18 November 2026

The task 95 evaluator string was parsed as AST only; it was not imported or
executed. The source hash matches the hash recorded for the pinned metadata
evaluator. Static predicates show a 4-by-4 transformation applied to column
homogeneous coordinates, an acceptance threshold of RMSD `<= 0.1` Angstrom in
both coordinate-comparison paths, and an unchanged-coordinate rejection when
unchanged RMSD is `< 0.1` Angstrom. The threshold is implemented behavior, not a
scientifically approved tolerance. The metadata script also rejects a singular
matrix when `abs(det) < 1e-10`, checks that atom records exist and that atom
counts match, and searches alternate coordinate columns.

The metadata evaluator does not establish atom-name/serial/residue identity or
preservation of non-coordinate records. Its flexible coordinate parsing can
accept nonstandard representations. Static review did not establish a finite
coordinate guard. These are control requirements and risks, not observed
runtime false-positive/negative rates. The task image evaluator, stdout contract
and evaluator identity remain UNKNOWN; the metadata string cannot certify them.

| Control family | Expected scientific verdict | Status |
|---|---|---|
| Independently computed correct transform and standard coordinate rounding | Accept only under an independently approved numerical tolerance and after record-preservation review | NOT_RUN |
| No-op, wrong rotation, transpose or omitted translation | Reject for a verified nontrivial input transform | NOT_RUN |
| Missing/extra atom records, malformed coordinates or non-finite values | Reject | NOT_RUN |
| Swapped atom identity or altered non-coordinate record with unchanged coordinates | Reject under the task's preservation goal | NOT_RUN; metadata evaluator may accept |
| Output written to the wrong path or not produced | Reject | NOT_RUN |

The actual task input bytes are not available at the instruction paths, and the
current-source examples have not been proven identical to image inputs. No
positive or negative upstream-evaluator control has been executed. The complete
bounded static observations and evidence limits are in the
[task 95 receipt](../reports/pilot-task95-static-audit-20261118-v1.json).

## Task 95 P1B — synthetic oracle follow-up, 18 November 2026

An independent local oracle was tested on 16 deterministic SYNTHETIC controls
under three experimental policies; all 48 policy/control verdicts matched
predeclared labels. The control matrix includes proper and identity transforms,
wrong transforms, reflection, non-rigid matrices, atom/record mutations,
malformed and non-finite coordinates, missing/extra atoms and missing output.
Three-decimal serialization measured 0.0004337617 Angstrom RMSD and
0.0005328145 Angstrom maximum per-atom error on the synthetic fixture.

This adds synthetic oracle evidence only. It does not execute or validate the
metadata evaluator or image evaluator, provide an independent chemistry review,
approve a tolerance, or change any gate. The single-atom control shows that the
coordinate-only 0.1-Angstrom RMSD policy can accept an authored four-atom
fixture with 0.11966193 Angstrom maximum per-atom error; this is not an observed
native-evaluator false positive. Identity and non-coordinate-record acceptance
by less strict oracle policies remains a static hypothesis about possible
native false acceptance. See the
[synthetic receipt](../reports/pilot-task95-oracle-synthetic-20261118-v3.json)
and [methods](BENCHMARK_METHODS.md).
