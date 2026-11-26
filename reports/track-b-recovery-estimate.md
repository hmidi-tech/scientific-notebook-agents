# How many failed Zenodo notebooks can become tasks?

**26 November 2026 · Scientific Notebook Agents · University of Basel**

One of 20 sampled notebooks yielded a verified, reusable numerical task. A
second numerical recovery passed the same execution checks, but the license of
its input measurements remains unverified. The archive contains **14,614**
notebooks with a recorded execution failure under the study's definition. The
confirmed outcomes project to **316 of 14,614 (2.16%)** using the sampling
weights. This is the lower scenario in the sample-based estimate, assuming
every unresolved case is unusable. The upper scenario is **14,614**. With four
draws per category and 19 unresolved cases, the experiment does not identify
a reliable corpus-wide number.

## Sample and procedure

The population is the distinct notebook IDs with an unskipped archived
execution carrying the exception or timeout flag, or the explicit dependency
installation error. The unit is a notebook. The protocol assigns a single
category in this order: explicit dependency installation failure, timeout
flag, import error, file I/O error, or another exception. This is a subset of
the 27,271 notebooks in the database. The archived clean-finish group has not
been assessed for task suitability in this experiment. The earlier hand-picked
kinematics notebook 22652 is excluded from the estimate.
[Zenodo database](https://doi.org/10.5281/zenodo.8226725) ·
[Archive definitions](../docs/FUNNEL_ANALYSIS.md)

Four IDs per category were selected by ranking seeded SHA-256 hashes. All 20
were retained. Sixteen notebook files were retrieved and verified against their
archived Git blobs. Nine also had pinned code license evidence and entered
baseline execution. The eleven others were held for unverified code terms
(seven), a source file outside the retrieval budget (one), or subject scope
review (three). All nine baselines stopped on a missing Python module in the
available environment. Notebook 12469 had two shell cells suppressed. These
were present-day runs with an existing offline image. Archived environments
and external dependencies were outside the replay scope.

Each baseline ran in a fresh container with networking disabled, a read-only
root, no host mounts and a non-root user. The limits were 45 seconds per case,
12 seconds per code cell, and at most 30 code cells per baseline. The repair
procedure allowed a bounded numerical extraction. A task qualified after
reviewing code and data rights separately, checking two fresh runs against an
independent reference, and rejecting a deliberately wrong answer.
[Protocol and replay commands](../experiments/track_b_recovery_estimate/README.md)

## Results

| Archived failure category | Population | Drawn | Baselines run | Repairs validated | Task ready | Unresolved |
|---|---:|---:|---:|---:|---:|---:|
| Dependency installation | 5,429 | 4 | 3 | 0 | 0 | 4 |
| File I/O | 1,249 | 4 | 1 | 0 | 0 | 4 |
| Import error | 6,588 | 4 | 1 | 0 | 0 | 4 |
| Other exception | 1,264 | 4 | 1 | 1 | 1 | 3 |
| Timeout | 84 | 4 | 3 | 1 | 0 | 4 |
| **Total** | **14,614** | **20** | **9** | **2** | **1** | **19** |

The confirmed case belongs to the category with 1,264 archive failures. Its
weight is 1,264 ÷ 4 = 316. The two scenarios assign all unresolved cases to
failure or success, respectively, within each category before summing weights.
The descriptive sample fraction is 1/20. It would give the wrong weights to
small categories such as timeout if applied directly to the archive. The
conservative simultaneous 95% interval, obtained by inverting
finite-population hypergeometric tails for the two assignments, is **2 to
14,614**. Both the small sample and the unresolved cases limit inference.
[All 20 case decisions](../experiments/track_b_recovery_estimate/observations.json) ·
[Machine-readable estimate](../experiments/track_b_recovery_estimate/results.json)

## Verified task and second recovery

| Notebook | Recovered calculation | Validation | Decision |
|---|---|---|---|
| 18879, building meter normalization | Compute daily solar production per square meter, then min-max scale each building over the chosen week | 42 values across 21 building-days. Maximum absolute difference from exact rational arithmetic was 3.33 × 10⁻¹⁶ in each run. | **Task ready.** Pinned notebook code is MIT. Both data files match the Git LFS objects of the independently licensed CC BY 4.0 data release. |
| 6959, X-ray reflectometry | Recover scan 1046, drop the first three points, and calculate momentum transfer alongside the two original detector columns | 282 values over 94 points. Maximum absolute difference from a separate parser and Taylor-series calculation was 4.17 × 10⁻¹⁷ in each run. | **Unresolved for reuse.** Local numerical recovery passed. No reuse terms were established for the exact example SPEC file. |

Both repairs gave identical output hashes across their two fresh runs. Each
checker rejected a synthetic control with one numerical result perturbed by
0.01. The analyses validate only the stated calculations. The multi-meter
figure and the reflectivity fit were outside the repair scope.
[Validation receipts](../experiments/track_b_recovery_estimate/repairs.json) ·
[Building Data Genome Project 2 v1.0](https://zenodo.org/records/3887306) ·
[Miller et al., Scientific Data](https://doi.org/10.1038/s41597-020-00712-x) ·
[mlreflect example](https://mlreflect.readthedocs.io/en/latest/spec_fitter_example.html)

### Task specification for notebook 18879

Given the Building Data Genome Project 2 `solar.csv` and `metadata.csv`,
select the first three solar-meter building IDs in lexicographic order. For
each building and each local date from 1 to 7 January 2016, sum the 24 hourly
solar readings in kWh and divide by the building floor area in m². Scale the
seven daily values to the interval [0, 1] separately for each building. Map a
constant series to zero. Return the building ID, date, daily production in
kWh/m², and scaled value, ordered by building and date. A missing or duplicate
hour makes the selected input invalid. The exercise uses measured solar data
from Clayton Miller et al., Building Data Genome Project 2 v1.0, under
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
