# Extension of the Zenodo notebook recovery campaign

This campaign selects candidates from the 14,614 previously failed Python
notebooks, 2,147 historical skips and the two previously studied cohorts
without execution records. The prior count is 879 historical matches and
457 local full recoveries. Historical clean runs with differing outputs are
excluded. The results index lists distinct notebook IDs by evidence type.

The scope contains selected public examples and scientific analyses. The
runner checks pinned code licenses and available imports, and records
screening outcomes before execution. It passes each selected notebook to
a fresh offline nonroot Docker container via standard input. A success
requires every selected executable code cell to pass in two separate
containers. Empty cells and standalone environment installation commands
are omitted and recorded. These runs measure execution of the code and
use separate evidence from the published output comparisons.

The [environment receipt](environment-receipt.json) records the additional
image and verified package download budget. The local image extends the
scientific recovery environment from 3 December. Its build context includes
the wheel files for the [hashed lock](environment.lock). The approved GUDHI
candidate had no compatible wheel for the target environment.

The [geospatial receipt](geospatial-receipt.json) pins a second local image
with geospatial and photovoltaic dependencies. Its
[hashed lock](geospatial.lock) supplies the offline build. The separate
curriculum retry uses Iris and Tips inputs that match the source repository
at the archived commit byte for byte.

The [statistics receipt](statistics-receipt.json) pins an additional image for
UMAP and regression examples. Its offline build uses the
[statistics lock](statistics.lock). Where recorded in the execution receipt,
the compatibility pass normalizes supported Jupyter setup commands or runs a
timed Python statement directly.

The [polynomial image receipt](polynomial-receipt.json) links to the archived
source files used for the ARM64 pygpc build. Its
[compatibility receipt](polynomial-compat-receipt.json) records the LassoLars
API update. The [data image receipt](polynomial-data-receipt.json) records the
restored Sobol input and the source revision. The photovoltaic and weather
retries refer to the original inputs in their execution receipts.
The [clustering image receipt](clustering-receipt.json) pins the HDBSCAN source
used for the local ARM64 build. The clustering and sentiment retries retain the
downloaded input hashes alongside the successful execution receipts.
The [spreadsheet image receipt](spreadsheet-receipt.json) and its
[wheel lock](spreadsheet.lock) pin the Excel reader for the PV-ICE notebooks.
The [morphometry receipt](morphometry-receipt.json) records separate original and
revised input tables from the archived grapevine study. The compatibility
retry retains the archived figure resolution and gives the TIFF files a
larger temporary filesystem.
The [climate image receipt](climate-receipt.json) pins the NetCDF readers and
Lcapy. The wheel lock records the metadata-only Lcapy repair for the standard
library `importlib` dependency. The Lcapy replay verifies that each schematic
export writes Circuitikz source.

The [spatial analysis receipt](spatial-analysis-receipt.json) pins the
geospatial and project-layout dependencies in the [wheel lock](spatial-analysis.lock).
The Folium and visual-search replays restore the archived input files and
record their source URLs and hashes in the execution receipts. The
[SHAP input receipt](shap-inputs-receipt.json) pins the Adult dataset and
its local image. The compatibility replays record each changed call.

Run from the project root with the existing Docker environments and the
immutable corpus available:

```bash
python experiments/track_b_failure_campaign/recover.py screen --acquire-licenses
python experiments/track_b_failure_campaign/recover.py run
python experiments/track_b_failure_campaign/recover.py screen --extended
python experiments/track_b_failure_campaign/recover.py run --extended
python experiments/track_b_failure_campaign/recover.py screen --geospatial --acquire-licenses
python experiments/track_b_failure_campaign/recover.py run --extended
python experiments/track_b_failure_campaign/recover.py run --geospatial
python experiments/track_b_failure_campaign/curriculum_retry.py
python experiments/track_b_failure_campaign/recover.py screen --statistics
python experiments/track_b_failure_campaign/recover.py run --statistics
python experiments/track_b_failure_campaign/weather_retry.py
python experiments/track_b_failure_campaign/recover.py screen --polynomial
python experiments/track_b_failure_campaign/recover.py run --polynomial
python experiments/track_b_failure_campaign/polynomial_retry.py
python experiments/track_b_failure_campaign/polynomial_retry.py --with-directions
python experiments/track_b_failure_campaign/polynomial_retry.py --headless
python experiments/track_b_failure_campaign/solar_retry.py
python experiments/track_b_failure_campaign/solar_retry.py --spreadsheets
python experiments/track_b_failure_campaign/solar_retry.py --supporting-tables
python experiments/track_b_failure_campaign/solar_retry.py --finish-workbooks
python experiments/track_b_failure_campaign/recover.py screen --clustering
python experiments/track_b_failure_campaign/recover.py run --clustering
python experiments/track_b_failure_campaign/clustering_retry.py
python experiments/track_b_failure_campaign/clustering_retry.py --compatibility
python experiments/track_b_failure_campaign/sentiment_retry.py
python experiments/track_b_failure_campaign/morphometry_retry.py
python experiments/track_b_failure_campaign/morphometry_retry.py --compatibility
python experiments/track_b_failure_campaign/scipy_retry.py
python experiments/track_b_failure_campaign/recover.py screen --climate
python experiments/track_b_failure_campaign/recover.py run --climate
python experiments/track_b_failure_campaign/weather_retry.py --rasm
python experiments/track_b_failure_campaign/lcapy_retry.py
python experiments/track_b_failure_campaign/recover.py screen --spatial-analysis
python experiments/track_b_failure_campaign/recover.py run --spatial-analysis
python experiments/track_b_failure_campaign/folium_retry.py
python experiments/track_b_failure_campaign/folium_retry.py --tile-provider
python experiments/track_b_failure_campaign/folium_retry.py --jenks
python experiments/track_b_failure_campaign/shap_retry.py
python experiments/track_b_failure_campaign/shap_retry.py --compatibility
python experiments/track_b_failure_campaign/shap_retry.py --plot-compatibility
python experiments/track_b_failure_campaign/shap_retry.py --bar-compatibility
python experiments/track_b_failure_campaign/visual_search_retry.py
python experiments/track_b_failure_campaign/visual_search_retry.py --figure-path-retry
python experiments/track_b_failure_campaign/recover.py run --spatial-analysis --new-only --limit 100
python experiments/track_b_failure_campaign/expansion_retry.py
python experiments/track_b_failure_campaign/expansion_retry.py --followup
python experiments/track_b_failure_campaign/expansion_retry.py --response-cutoff
python experiments/track_b_failure_campaign/export.py
```

For the expansion retries, cache the files listed in the
[input manifest](expansion-inputs.json) under
`data/raw/track-b-failure-campaign/expansion-inputs`, preserving the paths
used as manifest keys. Each replay checks the original bytes. The rainfall
input is the De Bilt series published with the
[Pastas benchmark](https://pastas.readthedocs.io/v1.4.0/benchmarks/pastas_synthetic.html).

Use the same run command for further bounded batches. The runner checkpoints
by notebook ID. The [results](../../reports/track-b-failure-recoveries.json)
list full recovery receipts. The associated ZIP is a local export under
`data/raw/track-b-failure-campaign`. Verify dataset terms for the intended
use. Dataverse retry inputs are licensed CC0 in the replication study.
[Data publication](https://www.nature.com/articles/s41597-022-01143-6) ·
[Dataverse record](https://doi.org/10.7910/DVN/UZLXSZ)
