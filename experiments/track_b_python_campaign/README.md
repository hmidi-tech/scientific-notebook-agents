# Zenodo Python notebook recovery campaign

The registry covers the 4,524 Python notebooks with no recorded execution in the
two project cohorts. Each row carries its archive ID, cohort, source revision,
code-cell count and screening result. Previous pilot evidence is linked by
archive ID.

- [Campaign report](../../reports/track-b-python-campaign.md)
- [Population registry](registry.json)
- [Per-notebook execution receipts](results.json)
- [Notebook IDs with complete runs](recoveries.json)
- [Reviewed source licenses](source-licenses.json)
- [Separately reviewed example datasets](local-inputs.json)

## Local replay

Place the checksum-verified Zenodo export at `data/raw/db.sqlite`, the pilot
license files at `data/raw/track-b-python-20261203` and campaign license files at
`data/raw/track-b-python-campaign/sources`. Cache the example CSV files named by
their verified receipts under `data/raw/track-b-python-campaign/inputs/seaborn`.
The container image IDs and allowed options are pinned in
[campaign.py](campaign.py) and the shared
[isolation harness](../track_b_recovery_estimate/replay.py).

The campaign images extend the pilot's local Linux ARM64 image. For each build,
the context contains the corresponding `environment.lock` and a `wheels/`
directory with the wheel files matching the hashes in that lock. Build the
extended image before the scientific image. Both Dockerfiles use the cached
base and can build with `--network=none --pull=false`. The corpus build uses
Python 3.12 on the host for static screening and result export.

From the project root, with the local Docker images available:

```bash
python experiments/track_b_python_campaign/campaign.py screen
python experiments/track_b_python_campaign/campaign.py run --variant scientific --pending-only
python experiments/track_b_python_campaign/campaign.py run --variant compatibility
python experiments/track_b_python_campaign/campaign.py run --variant repaired-inputs
python experiments/track_b_python_campaign/campaign.py run --variant timeout-retry
python experiments/track_b_python_campaign/campaign.py run --variant partial
python experiments/track_b_python_campaign/summarize.py
```

Repeat a bounded run command until its eligible cases have receipts. The
`--limit` option caps the number of notebooks per command. Each attempt
checkpoints before the next batch. The two initial images remain selectable
with `--variant base`, `--variant extended` or `--variant offline-inputs`
for replay of the corresponding receipts.

`summarize.py` writes code-only notebook reconstructions and a manifest to
`data/raw/track-b-python-campaign/recovered-notebooks/`. For input-dependent
cases, the receipt records hashes of the cached files. The runner prepares
those inputs before opening the kernel. Original prose, front-end widget
interactions and comparison with historical outputs are outside this
execution count. The pilot report describes the independently checked
calculations and the two local task specifications.
