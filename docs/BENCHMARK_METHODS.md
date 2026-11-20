# Scientific benchmark methodology — pilot protocol 0.1

Decision date: 17 November 2026, before any local model scores. This is a versioned
local protocol proposal, not an externally registered study. Scientific validation
and supervisor acceptance remain outstanding.

Research question: can diverse real-world scientific coding tasks be packaged
into secure, reproducible, independently verifiable environments suitable for
evaluating open language models such as Apertus? A task repository, an accepted
benchmark and a model-evaluation study are three different deliverables.

## Primary evidence and implications (accessed 17 November 2026)

| Primary source / inspected scope | Implication for this pilot |
|---|---|
| [D3-Gym, arXiv v4 §2.3](https://arxiv.org/html/2604.27977v4), plus [ACL record](https://aclanthology.org/2026.emnlp-main.1501/) | Authors report 87.5% verdict agreement on a human-reviewed sample of 50 tasks. This is external evidence, not validation of our selected three. Review artifact coverage, metric and tolerance separately; retain both false passes and false failures. |
| [EvalPlus, Liu et al. 2023, abstract](https://arxiv.org/abs/2305.01210) | Expanded tests find errors missed by smaller suites and can change rankings. Use independently justified positive/negative controls; a passing reference alone is insufficient. |
| [SWE-agent, Yang et al. 2024, abstract](https://arxiv.org/abs/2405.15793) | Agent-computer interface design affects performance. Treat model, harness, tools and budget as separate experimental factors; do not attribute harness differences to model weights. |
| [Jiang et al. 2024, abstract](https://arxiv.org/abs/2401.06059) | Training contamination includes input and answer exposure; string-overlap methods have limits. Public benchmark availability prevents any blanket contamination-free claim. Runtime isolation addresses a different risk. |
| [Samuel–Mietchen 2024, Methods / Rerun](https://pmc.ncbi.nlm.nih.gov/articles/PMC10783158/) | The 2021 and 2023 cohorts/pipelines differ, with dependency and infrastructure interruptions. Freeze versions, retain excluded cases and separate notebook execution from output reproduction. |
| [Kohler et al.](https://aclanthology.org/2026.emnlp-main.433/) | Earlier inspected methods/data-only protocol informs blinding; see KOHLER_NOTES. Numeric table cells and Jupyter code cells remain distinct units. |

These implications are our design choices, not claims that the cited papers
validate this package. Sources and observed static defects are linked in the
[selection record](../benchmarks/pilot/README.md) and [curator audit](PILOT_EVALUATOR_AUDIT.md).

## Sampling, acceptance and endpoints

Freeze the three-candidate set {95, 88, 290} for this metadata pilot. Preserve
exclusion reasons for 96, 291 and the screened 212. This purposive sample spans
coordinate transformation, sequence selection and spatial estimation; it is not
a random cross-domain sample. Availability, license and resource filters cause
selection bias. Do not substitute after observing model performance without a new
package version and a reported selection flow.

Task acceptance requires audited public inputs/rights, pinned environment,
reference/control execution and independent evaluator validation. At least one
justified positive, one clearly wrong, one missing and one malformed artifact case
must be labelled independently before scoring. A second reviewer assesses
scientific meaning, units, output completeness, tolerances and plots. Reviewer
identity is unassigned until teammates agree. Code-generated or LLM-generated
labels alone are not human ground truth.

Record selected, metadata-inspected, public-audited and environment-available
counts against the candidate denominator. Record task-acceptance rate only after
evaluation controls are complete. Model attempted/executed/scored/success counts
belong to an independent run ledger, with task/model/harness IDs, not stage flags.
Blocked or NOT_RUN tasks are never failed predictions. A missing denominator is
null/N/A. The current model success rate is null, not 0%.

Primary endpoints: packaging validity among selected candidates; environment
reproduction among approved tasks; verifier agreement and false-pass/false-fail
rates among independently labelled controls; agent success among attempted real
runs, with executed/scored subsets; operational failure rates by category. Report
counts and denominators before percentages. Three tasks cannot support global
model rankings or general cross-domain claims.

## Fixed comparisons and repetitions

First validate one trusted task environment, then consider one authorized agent
attempt per accepted task, without score-driven retries. Stochastic repetitions
are a separate proposed phase: three attempts per task/model with fixed total
budgets and seed requests 0/1/2 where supported. Record unsupported seeds as null
and note that seeds do not guarantee deterministic inference. Supervisor/user
approval must freeze model ID, harness revision, temperature, context/tool/token/
wall-time/spending caps before any run; all remain unapproved here.

Store each failure, infrastructure retry reason and actual inference settings.
Do not treat repeated runs of one task as independent domain samples. If repeated
measurements become available, report per-task distributions first; any interval
must name its unit and model assumptions. No confidence interval or significance
claim is produced for unrun experiments.

For deterministic artifacts require stable shapes, units, IDs and ordering rules.
The existing numeric comparator uses |prediction-gold| <= atol + rtol*|gold|,
exact integers/categories, explicit keyed table alignment, and rejects NaN/Inf by
default. Its defaults are software defaults, not approved scientific tolerances.
Fix tolerances from measurement precision and domain consequences before scores,
and test scientifically wrong values near their boundaries. Stochastic outputs
need repeated-run distributions; decoded PNG files need human semantic review.

Planned ablations, NOT_RUN: native run_and_eval versus sealed-output eval on the
same trusted control; exact versus justified numeric policy; full notebook versus
reviewed independent-cell recovery. Do not change native evaluators silently.

## Threat model and failure ledger

Public instructions/data can carry prompt injection; review text and keep tool
code offline and bounded regardless of model instructions. Gold may leak through
image layers, logs, mount paths, error messages or curator hints; use separate
images/sessions and keep evaluator feedback private until solving ends. Symlink,
hardlink, traversal, archive expansion and corrupt-transfer controls are tested
locally; none proves an OS boundary. Source/hash pinning detects drift but does
not grant rights. Credentials belong only in an approved trusted control plane.

Report INPUT_MISSING, PROVENANCE_MISMATCH, LICENSE_UNKNOWN, ENVIRONMENT_MISMATCH,
DEPENDENCY_ERROR, TIMEOUT, CRASH, MISSING_OUTPUT, MALFORMED_OUTPUT,
SCIENTIFIC_MISMATCH, VERIFIER_ERROR, BLOCKED_UNVERIFIED_FORMAT and
SECURITY_BOUNDARY_FAILURE separately. Positive process exit, artifact validity,
scientific acceptance and model authorship are distinct facts. Keep original
errors and denominators; do not weaken thresholds to make an experiment pass.

## Task 95 P1B — synthetic oracle method and observation

On 18 November 2026, an independent standard-library oracle was tested on a
predeclared, deterministic SYNTHETIC PDB control set. Per-atom vector RMSD is
`sqrt(sum_i ||predicted_i - expected_i||^2 / N)`. The oracle separately measures
maximum per-atom error and maximum pairwise-distance change, validates the
homogeneous matrix and proper-rotation condition when required, and can require
atom identity/order and non-coordinate-record preservation.

The 16 controls produce 48 results across three named policies: coordinate-only
RMSD 0.1 Angstrom, geometry-aware RMSD/max-atom 0.001 Angstrom with pairwise
distance tolerance 0.002 Angstrom, and the same numerical policy with identity
and record preservation. All 48 outcomes matched authored expected labels.
These labels and tolerance choices are experiment design inputs; agreement is
not independent human ground truth or an observed native-evaluator error rate.

Three-decimal serialization of a synthetic nontrivial transform measured
0.0004337617 Angstrom RMSD and 0.0005328145 Angstrom maximum per-atom error,
within the coordinate-rounding upper bound of `sqrt(3) * 0.0005 =
0.0008660254 Angstrom`. Its tolerance sweep rejected at 0.0001 Angstrom and
accepted at 0.001, 0.01 and 0.1 Angstrom. A single atom shifted by nominally
0.12 Angstrom measured 0.05983223 Angstrom RMSD and 0.11966193 Angstrom maximum
error after PDB rounding; the coordinate-only policy accepted while the two
stricter policies rejected. This demonstrates how an RMSD aggregate can mask a
larger single-atom deviation on this four-atom fixture, not how the real task
should be scored.

The synthetic suite also confirms that distance invariance alone cannot verify
the prescribed transform: wrong rotation and translation controls preserved
pairwise distances to within the synthetic 0.002-Angstrom tolerance while
failing coordinate comparison. Reflection, scale and singular-matrix controls
separate coordinate matching from a proper rigid-transform requirement.
Identity and remark mutations are accepted by policies that omit record checks;
this is a static hypothesis about possible native false acceptance, not a
measured upstream evaluator result.

Receipt and full per-control metrics:
[pilot-task95-oracle-synthetic-20261118-v3.json](../reports/pilot-task95-oracle-synthetic-20261118-v3.json).
No D3 image inputs, data rights, upstream evaluator, reference run, agent run or
independent chemistry review were validated. Task 95 readiness remains G0 PASS,
G1/G2 BLOCKED, G3-G6 NOT_RUN. The proposed tolerances must not be used as
approved task settings without supervisor and domain review.

## 18 November execution update

The native/separated trusted-control comparison previously listed as NOT_RUN is
now completed for task 95 only, with identical reference bytes and positive
verdicts. Twenty-one prelabelled real-input controls yielded three observed
contract failures accepted by the native evaluator and two review-required
acceptances. See [measurements and preserved failure receipts](TASK95_REAL_RESULTS.md).
No human annotation set, agent runs, statistical population inference or approved
physical tolerance follows from these controls. The real public bundle and
scientific-acceptance gates remain blocked. The earlier synthetic study remains
a separate evidence stratum, with its original denominators unchanged.
