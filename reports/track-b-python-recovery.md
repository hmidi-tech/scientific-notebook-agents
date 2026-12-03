# Recovering Python notebooks without archived executions

**3 December 2026 · Scientific Notebook Agents · University of Basel**

We reviewed 40 notebooks from the two Python groups identified after the
Zenodo audit. **23 notebooks ran from top to bottom in two fresh offline
containers.** We also recovered and independently validated calculations
from **23 notebooks**, covering **21 distinct calculations** after grouping
three versions of the same scattering calculation. Twelve notebooks passed
both checks. In total, **34 distinct notebook IDs** have new execution
evidence. Two recovered calculations use real data with reviewed reuse terms
and have task specifications below.

## Cohort and scope

| Reason for missing an execution entry | Archive notebooks | Have code | Have saved outputs | Reviewed here |
|---|---:|---:|---:|---:|
| Python version missing or outside the archived version filter | 1,008 | 996 | 218 | 20 |
| Python version passed the filter, but no saved cell number | 3,516 | 3,364 | 92 | 20 |
| **Total** | **4,524** | **4,360** | **310** | **40** |

118 notebooks in the version group have both saved outputs and a positive
maximum execution count. The 40 cases were chosen for practical recovery,
favoring self-contained mathematics and available public data. Many are
scientific software examples and tutorials. The result describes the
selected batch and does not estimate a rate for all 4,524. The separate
sample of 20 recorded failures and its weighted projection use a different
population. [Zenodo corpus](https://zenodo.org/records/8226725) ·
[Cohort receipt](../experiments/track_b_python_recovery/cohort.json) ·
[Earlier failure study](track-b-recovery-estimate.md)

## What worked

| Evidence | Notebooks | Scope |
|---|---:|---|
| Completed two headless runs | 23 of 23 attempted | Nonempty code cells in notebook order, after environment or input fixes |
| Passed two numerical checks | 23 | Five notebooks with real inputs and 18 with generated inputs |
| Passed both checks | 12 | Successful headless replay and independent numerical validation |
| At least one measured result | **34 of 40 reviewed** | 18 from the version group and 16 from the unnumbered group |

We matched notebook and license file bytes to the archived commits. The
approved wheel downloads totaled about 138 MB, including the compatibility
wheel. The image build used the existing ARM64 Jupyter image and locked
wheels. Each replay used a fresh container without network or host mounts.
The whole-notebook runs retained local widget state, omitted four notebook
package-install cells and used Param 2.2.1 to resolve three HoloViews
compatibility errors. One energy example used its pinned CSV at a corrected
path. Headless completion certifies code execution. Browser interaction and
identical historical displays were outside this check.

The numerical checks compare fresh output with a published value or a
separate implementation and reject a deliberately changed result. They
include repairs to an array shape in a regression example and a slope update
in a tutorial gradient calculation. These results cover the selected
calculations. Six of the 40 notebook IDs fall outside the recovered union:
three pinned symbolic links to already reviewed notebooks, an exercise that
requires additional packages, a geometry example that requires a local
package and interactive library, and a visualization that requires a
separate plotting package and sample dataset.
[Numerical receipts](../experiments/track_b_python_recovery/results.json) ·
[Whole-notebook receipts](../experiments/track_b_python_recovery/whole-results.json) ·
[Reproduction instructions](../experiments/track_b_python_recovery/README.md)

## Validated calculations with real inputs

| Notebook | Recovered calculation | Independent check | Data reuse |
|---|---|---|---|
| 6154 | Convert longitude and latitude to GeoJSON points | 19,972 coordinates match the publisher's GeoJSON within tolerance | Reviewed, per-city terms |
| 6163 | Summarize longitude and latitude for each city | 48 summary values agree with Python's standard library | Reviewed, per-city terms |
| 20440 | Recover historical U.S. letter and postcard rate series | All 34 values match independently published annual rates | Published USPS figures |
| 20462 | Recover the number, total and maximum of the energy-flow weights | All 3 values agree with a separate CSV calculation | Unverified for the archived example |
| 22842 | Compute mean annual maximum groundwater level | Both values agree with a separate date-binned calculation | Wagna redistribution requires provider permission |

The city datasets cover **5,133 Barcelona**, **3,078 Helsinki** and **1,775
Nantes** records. The city data carry **CC BY 4.0** for Barcelona and Helsinki
and **Open Licence 2.0** for Nantes. The notebook code is MIT. The data record
includes the publisher's notices and the source attribution for each city.
[CYCLANDS data and licenses](https://zenodo.org/records/5603036) ·
[CYCLANDS article](https://pmc.ncbi.nlm.nih.gov/articles/PMC9135750/) ·
[USPS letter rates](https://about.usps.com/who/profile/history/domestic-letter-rates-since-1863.htm) ·
[USPS postcard rates](https://about.usps.com/who/profile/history/postcard-rates-since-1873.htm) ·
[Pastas data notes](https://pastas.readthedocs.io/v0.21.0/examples/015_recharge_estimation.ipynb.html)

### Task specifications

1. Given the three published city CSV files, convert their coordinate pairs
   to GeoJSON Point geometries. Preserve the order of the records and write
   longitude first. Compare coordinates to the companion published GeoJSON
   under the tolerances in the numerical receipt.
2. Given the same CSV files, compute count, mean, sample standard deviation,
   minimum, 25th percentile, median, 75th percentile and maximum for each
   city's longitude and latitude. Use linear interpolation for quartiles.
   Return eight numeric values for each combination of city and coordinate.

Both specifications have checked references and a rejected negative control.
The experiment does not include a D3-Gym import, training run or solver
score.
