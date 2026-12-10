# NOAA and battery task generation

These scripts reconstruct the numerical tasks used in the 8 December handoff.
Each task has a deterministic data projection, a reference implementation and
an evaluator checked against an independently computed oracle. The evidence
covers 1,917 locally verified tasks, including 1,512 NOAA tasks, 381 battery
tasks and 24 earlier notebook-derived tasks. The creation intake also contains
108 references from the team ledger with training eligibility pending review.

[Data citations and checksums](../../reports/d3-generation-data-sources-20261208.json)
· [Per-task validation receipts](../../reports/d3-generation-validation-20261208.json)
· [Creation handoff summary](../../reports/d3-creation-handoff-20261208.json)

## Data and task design

| Source | Projection and analyses |
| --- | --- |
| [NCEP/NCAR Reanalysis 1](https://psl.noaa.gov/data/gridded/data.ncep.reanalysis.html) | Four six-hourly samples per day, 2013–2014. The North American subset provides 312 disjoint 2 × 2 tiles. Analyses cover sampled diurnal range, horizontal contrasts, cool spells and persistence forecasts. |
| [NOAA ERSSTv5](https://doi.org/10.7289/V5T72FNM) | Monthly data, 1970–2021. Stratified sampling provides 700 disjoint, complete marine tiles across two batches. Analyses cover climatological seasons, annual trends and monthly anomalies. |
| [NOAA GPCP Monthly v2.3](https://doi.org/10.7289/V56971M6) | Monthly daily rates, 1981–2024. Stratified sampling provides 500 disjoint tiles. Analyses cover seasonal concentration, dry spells, Theil–Sen trends and forecast comparisons. |
| [Cicvarić et al., battery formation](https://doi.org/10.5281/zenodo.8276087) | Notebook-linked instrument logs, checked against the published file inventory. Tasks cover signed capacities, charge and discharge pulse voltage drops, energy flow, voltage exposure, capacity by voltage and clock consistency. |

A tile or instrument log can support one or more task instances. A higher task
count does not imply the same increase in distinct notebook sources. When
splitting the corpus, preserve source and spatial grouping.

## Reproduce in the curator checkout

Use Python 3.12 from the repository root with `PYTHONPATH=src:.`. Use the
existing ARM64 local images pinned in the scripts. The reference and evaluator
checks use the scientific image
`sha256:9963420192d9ff219290bfeacb6176df2b28138990b2dcbe4d9a63361b4a4d7f`
(`sna-track-b-python-recovery:scientific-20261203`). NOAA NetCDF reading uses
the climate image `sha256:7d956f310d2e0fa23682cb62c48e7fee09ceec555bec773c1f2e6fd0043c0d41`.
Image availability is a prerequisite. The scripts use local images without
pulling replacements.

Restore the private reference templates from the creation archive with
`python -m scripts.restore_handoff_reference_templates PATH_TO_CREATION_ZIP`.
The restore command checks each template's SHA-256 and puts it in this
directory as an ignored local file. Keep the archive, templates and curator
outputs outside solver workspaces.

### NOAA

Use the download URLs and hashes in the data receipt. Place the air source in
`data/raw/track-b-failure-campaign/weather/air_temperature.nc`, and the ERSST
and GPCP sources in `data/raw/track-b-noaa/ersstv5.nc` and
`data/raw/track-b-noaa/gpcp-precip.mon.mean.nc`. Create
`data/raw/track-b-noaa/` first. GPCP comes from a live NOAA URL. Reuse the
pinned snapshot if the provider has updated the file. The following commands
show one batch. Use the same kind for extraction and generation.

```sh
export PYTHONPATH=src:.
python -m scripts.extract_noaa_handoff_inputs air
python -m scripts.build_noaa_handoff --kind air --offset 0 --limit 104 \
  --output deliverables/noaa-air-000
```

Run air at offsets 0, 104 and 208 with limits of 104. For `ocean`, run offsets
0 and 100 with limits of 100. For `ocean-extension` and `precipitation`, run
offsets 0, 100, 200, 300 and 400 with limits of 100. The builder verifies the
contents of each generated tile archive independently of ZIP timestamps.

### Batteries

Save the Zenodo API record as
`data/raw/track-b-battery-8276087/record-metadata.json`. Use the original
private team package as `TEAM_ARCHIVE`. Acquisition checks the published
MD5 and records the SHA-256 of each downloaded input. It can be resumed with
the same command.

```sh
export PYTHONPATH=src:.
python -m scripts.acquire_zenodo_battery_inputs --team "$TEAM_ARCHIVE" \
  --byte-limit 2400000000
python -m scripts.build_battery_task_handoff --team "$TEAM_ARCHIVE" \
  --family capacity --output deliverables/battery-capacity
python -m scripts.build_battery_log_handoff --team "$TEAM_ARCHIVE" \
  --offset 0 --limit 15 --output deliverables/battery-log-000
```

Run `build_battery_task_handoff` once each for `capacity`, `charge` and
`discharge`. Run log offsets 0, 15, 30 and 45 with limits 15, 15, 15 and 13.
The archived campaign retried a single voltage-exposure task from cell 125
after a container timeout. The per-task receipt records its final verification.

## Verification and handoff

The reference runs in two separate bounded Docker containers with networking
disabled. The evaluator must accept the independently calculated oracle and
reject invalid or numerically incorrect submissions. The receipts record
which controls ran for each task, the image digest, run outcomes and available
timings. These checks establish local reference and evaluator behavior. The
full D3-Gym creation workflow and independent model solves are `NOT_RUN` for
this campaign.

Use `scripts.extend_simo_handoff` to consolidate validated batches. Use
`scripts.package_d3_creation_handoff` with the consolidated solver and curator
archives to rebuild the matched task tree.

## Zenodo notebook recipe factory

The factory compiles reviewed computations from the consolidated Zenodo
notebook archive. Each recipe identifies the source notebook and cells and
uses a pinned dataset that has separate redistribution terms. The input CSV
is a projection of the columns needed for the computation. The report
records excluded malformed source rows and the projected input hash.

The Docker check runs a standard-library reference twice and compares it
with a separately calculated Decimal oracle. The evaluator must accept
both legitimate results and reject wrong values, missing or additional
rows, invalid JSON, duplicate keys, and nonfinite numbers. These are
reference and evaluator checks. The upstream four-stage workflow and an
independent model solve are recorded as `NOT_RUN`.

Run from the repository root with Python 3.12 and the existing
`sna-track-b-python-recovery:scientific-20261203` Docker image:

```sh
PYTHONPATH=src:. python -m scripts.build_zenodo_task_handoff \
  --minimum 1000 --output deliverables/sio-zenodo-task-handoff
```

The build publishes a fresh local directory with three files:

- `sio-solver-inputs.zip` holds instructions, input tables, previews, and
  dataset attribution. The attribution and archive-level README stay
  outside individual solver workspaces.
- `curator-tasks.zip` holds the D3-Gym-style package directories, reference
  code and output, evaluation scripts, source attribution, and receipts.
  Keep this archive in the trusted evaluator workspace.
- `verification-report.json` records the verified count, remaining gap,
  task identities, and failures. Exit code 2 means the verified count is
  below the requested minimum. Passing tasks remain available.

Each counted task must have its input files and execution evidence.
A task whose dataset, package, or verification is missing has a recorded
status and is excluded from the final count. The locally packaged tasks are
independently authored derivatives of the reviewed sources. This tool does
not import Amine's SCITAS ledger or contact a model endpoint.
