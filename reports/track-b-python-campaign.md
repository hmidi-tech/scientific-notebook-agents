# Zenodo Python notebook recovery campaign · 3 December 2026

**434 additional notebooks completed all executable code cells twice
in fresh offline kernels.** The earlier pilot brings the complete-run total
to **457**. A further **45** ran the same majority of their code
cells twice and still have errors elsewhere. The campaign attempted
**572** unique notebook IDs. The registry records all **4,524**
notebooks in the two target cohorts.
[Population and screening](../experiments/track_b_python_campaign/registry.json) ·
[Per-notebook outcomes](../experiments/track_b_python_campaign/results.json) ·
[Recovered IDs](../experiments/track_b_python_campaign/recoveries.json)

## Outcomes across the two cohorts

| Cohort | Population | All code cells passed twice | Majority passed twice | Prior checked calculation only | Attempted, still unresolved | No execution |
|---|---:|---:|---:|---:|---:|---:|
| Known Python version, no cell execution numbers | 3,516 | 90 | 16 | 10 | 42 | 3,358 |
| Unknown or truncated Python version | 1,008 | 367 | 29 | 0 | 49 | 563 |
| **Total** | **4,524** | **457** | **45** | **10** | **91** | **3,921** |

## Recovery method

The runner reassembled code cells from the archive in the order recorded in
the notebook and verified the source repository's pinned license. Each run
used a fresh kernel in a read-only, unprivileged Docker container with the
network disabled and no host mounts. The local images added compatible
Python dependencies. The campaign used cached example data with recorded
hashes and provenance, recorded the renderer and API adjustments, and
retried bounded timeouts. Complete runs required every selected cell to
execute with no error in both attempts. Partial runs required the same
strict majority of selected cells to execute in both attempts, with at
least two successful cells. The denominator excludes blank cells and the
documented environment setup omissions.
[Reproduction instructions](../experiments/track_b_python_campaign/README.md) ·
[Environment details](../experiments/track_b_python_campaign/ENVIRONMENT_NOTES.md) ·
[Example input provenance](../experiments/track_b_python_campaign/local-inputs.json)

## Remaining cases

Of the 3,921 IDs without a campaign or prior recovery result, 3,587 still require source or license review, 164 have zero archived code cells, 102 require unavailable dependencies, and 68 require additional review of code, notebook commands or execution requirements.

Missing data, unavailable imports and incompatible APIs explain many of the
attempted cases that remain unresolved. Archives with no code cells have
their own outcome in the registry. The recovery count measures notebook
execution. Scientific-output equivalence and suitability for benchmark tasks
require separate checks. The earlier pilot contains two independently
validated, real-input task specifications with reviewed dataset terms.
[Prior pilot report](track-b-python-recovery.md)
