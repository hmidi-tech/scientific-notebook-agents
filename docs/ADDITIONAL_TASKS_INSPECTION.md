# Tasks 88 and 290 — approved image inspection, 18 November 2026

The user explicitly approved both immutable pulls after review of compressed
sizes and separate code/data licenses. Each image was inspected with a stopped,
ownership-labelled container. Only identified input files and instruction,
entrypoint, evaluator and requirements text were copied privately. Containers
were removed without starting. No gold files were copied.

| Candidate | Compressed bytes | Local image bytes | Immutable digest |
|---|---:|---:|---|
| task_88 | 163,479,662 | 641,180,818 | `sha256:704abce16f89f4113831a64176a63fb33f27473f07850bc8c93593dac77b60f9` |
| task_290 | 249,079,288 | 1,019,849,243 | `sha256:dcf820f89c0b7418ca062855df51acd3ed499d0d92e9b11a7c7a7527897914b2` |

Both are linux/amd64, workdir `/task`, the same reviewed entrypoint hash as task_95,
and no explicit user/CMD. Each evaluator and instruction is byte-identical to its
pinned Hugging Face metadata; evaluator AST identity also matches. Runtime
versions, native compatibility and scientific controls remain NOT_RUN.

## Task 88

The identified `Mycoplasma_hyopneumoniae_small.faa` contains 204 unique full headers,
204 nonempty sequences of length 37–1,566, no explicit isoform markers and no
Ensembl gene tags. No invalid amino-acid characters were found under the audited
alphabet. SHA-256: `9c423fd5c065dc5b70f1e272642ab1e891e1ecfb106894943c711f401a72b578`.

The scientific limitation is now concrete: this identified input does not
explicitly encode alternative isoforms. Gene grouping, complete task input scope
and whether it tests longest-isoform selection need biological review. The native
evaluator's overlap/count heuristics and required gold FASTA remain static findings;
no false acceptance was measured for this task. The requirements file is blank.
Repository code license is GPLv3; data rights remain unverified.

## Task 290

The temperature file contains 493 rows and four columns, labelled id/lat/lon/temp;
all values are finite. Temperature values span 2.8–22.5 in unspecified source
units. The border file has 492 finite coordinate pairs. Its order is inferred
longitude/latitude from the numeric ranges; coordinate datum and source date are
unverified. SHA-256 values:

- temp_obs.txt: `7f5d21e4b9cd1dd192f9d44119a10dafdd52e7a11c1f6fa7c521ecb76746c179`
- de_borders.txt: `c18b24a165bfcfebf5104f0bbf593714950acfcbf5a0f8370d28fd9b500f17ed`

Requirements name Pillow, GSTools, matplotlib and NumPy without versions. The
native grid uses NumPy arange; its comments are not evidence for endpoint counts.
Units, drift/axis convention, fitting settings and visual scientific meaning need
a reviewed reference before execution. PNG decoding alone cannot establish plot
meaning. Code is LGPLv3; meteorological/border data rights remain distinct.

[Aggregate input audit](../reports/task95-20261118/additional-tasks-v1.json),
[task 88 inspection](../reports/task95-20261118/image88-inspection-v1.json),
[task 290 inspection](../reports/task95-20261118/image290-inspection-v1.json).
No additional image pull is needed for this next review stage.

## Follow-up scientific validation

### Task 88 selection decision

A new [hash-bound input audit](../reports/task95-20261118/task88-input-review-v1.json)
found 204 unique NCBI GI-style header tokens. There are no explicit transcript
variant or isoform markers or Ensembl gene tags. Stripping the accession leaves
173 full descriptions, with five repeated-description groups. The largest has
27 distinct sequences. These groups express description collisions and cannot
establish transcript-to-gene relationships. Ties would require a deterministic
rule only after trusted gene mappings are available. One identified FASTA also
does not establish that the complete original input inventory was recovered.

Static native code checks sequence-count ratio in [0.8, 1.2] and directional
overlap of unique protein strings at a minimum of 0.8. Those checks permit a
partial set in principle, subject to the other native checks. Protein-string
overlap cannot certify per-gene identifiers or longest-isoform selection.
Recommend excluding this candidate from scientific scoring until the inputs,
gene map, output identity and tie rules receive domain review. Native execution
and real isoform reference construction are **NOT_RUN**.

### Task 290 independent real-input experiment

A [versioned receipt](../reports/task95-20261118/task290-kriging-audit-v1.json)
ties both hash-verified inputs to a project-owned NumPy/SciPy reference. The
code fits Spherical semivariance to latitude-detrended observations and uses
great-circle lag bins and chordal covariance on a 6,371 km sphere. The full-data
fit estimates partial sill 6.630, nugget 1.584 (squared input units) and a
532.19 km chord range. The 92 × 112 output grid includes both stated endpoints.
Rows are latitudes 47.0–56.1° N and columns are longitudes 5.0–16.1° E. The
project-owned implementation constructs the axes with integer tenths. Local
NumPy's native grid expressions gave the same shape but floating endpoints.
The image-specific NumPy and GSTools runtime remains **NOT_RUN**.

| Held-out quadrant | Stations | Mean RMSE | Latitude OLS RMSE | Kriging RMSE |
|---|---:|---:|---:|---:|
| Southwest | 170 | 2.990 | 2.217 | 2.064 |
| Southeast | 137 | 3.375 | 2.406 | 2.510 |
| Northwest | 86 | 1.975 | 4.331 | 2.119 |
| Northeast | 100 | 4.508 | 3.324 | 1.615 |
| Pooled | 493 | 3.324 | 2.969 | 2.129 |

All model fitting is training-only within each geographic fold. Pooled kriging
RMSE is 28.3% lower than latitude OLS. Southeast and northwest comparisons
show that the ranking varies by fold and baseline. The full field is finite;
its two algebraic formulations agree at five grid points within 2.2 × 10⁻¹⁴
input units. The private grids and exact axes are hashed. Field agreement with
D3 gold, native controls and plot semantic validation are **NOT_RUN**. The
native static checks inspect image decodability and compare numerical fields.
Decodability does not verify a units legend, spatial orientation or a meaningful
plot. Image execution was outside the earlier stopped-inspection approval.

The upstream GSTools example describes DWD observations at 2 m and labels the
temperature plot in degrees Celsius. Matching the exact files to a dated,
rights-cleared primary data source, including border datum, remains incomplete.
Report prediction errors in the stored units. Include this as a separate
real-input scientific result. Retain the native-scoring gate.
[GSTools experiment](https://geostat-framework.readthedocs.io/projects/gstools/en/stable/examples/08_geo_coordinates/01_dwd_krige.html)
