# Recovered Zenodo notebooks

The [notebook ZIP](recovered-notebooks.zip) contains the 434 notebooks
recovered in the campaign. The [catalog](../../reports/recovered-notebooks.json)
lists 457 notebook IDs, including the 23 full recoveries from the earlier
pilot. Campaign receipts and instructions describe the exact code cells,
inputs, and runtime used. [Campaign report](../../reports/track-b-python-campaign.md)
· [Replay instructions](../../experiments/track_b_python_campaign/README.md)

Unzip the notebook package and use the files under `notebooks/`.
`manifest.json` maps the filenames to Zenodo IDs. The embedded
`execution-receipts.json` records the runtime image and successful cell
indices. `dataset-provenance.json` provides source URLs and SHA-256 checksums
for separately acquired CSV files. Review the indicated data terms for the
intended use.

## Docker environments

The [archive manifest](docker-images.json) records the three Linux ARM64
images and the checksum of the exported archive. The archive is stored
locally under `data/raw/track-b-python-campaign/` for separate transfer.

After receiving `recovery-images.tar.gz`, verify its checksum against the
manifest and load the images:

```sh
shasum -a 256 recovery-images.tar.gz
docker image load -i recovery-images.tar.gz
```

Each execution receipt identifies the image used. An x86-64 host needs
ARM64 emulation to run these image builds. The campaign and pilot directories
contain the Dockerfiles and package locks.
