# Track B notebook recovery pilot

This case study uses notebook 22652 from the Samuel–Mietchen reproducibility
corpus. The notebook computes rigid-body positions and velocities and uses them
to build two interactive animations.

| Condition | Observed result |
|---|---|
| Original notebook in the baseline image | Jupyter reproduced the archived missing-`ipympl` exception. |
| Numeric slice with the same baseline image | 15 values agreed with an independent analytical reference on each of two independent runs. Maximum absolute error was `2.22e-16`. |
| Deliberately incorrect numerical control | Rejected. |
| Original notebook with `ipympl` available | All three code cells executed. An animation probe detected 50 requested frames for a 40-sample time grid. |
| Repaired notebook with `ipympl` available | All three code cells executed. Both animations declared 40 frames, and the first and last callbacks ran successfully. |

The initial environment deliberately omits `ipympl` to recreate the archived
failure. Python 3.12.16 was used in this pilot, while the archive records
Python 3.9.13. The numerical comparison covers three instants of the first
motion example. Browser playback is `NOT_RUN`. This purposively selected case
does not estimate a corpus-wide recovery rate.

See [protocol.json](protocol.json) for the selected output, query, hashes, and
tolerances, and [observations.json](observations.json) for original run
identifiers, measurements and limitations.

## Reproduce on Linux ARM64 Docker

From the repository root, with Docker and Python available, fetch the pinned
notebook to the ignored local data directory. The verifier checks its SHA-256
before passing any content to a container.

```bash
mkdir -p data/raw
curl --fail --location --output data/raw/KinematicsOfRigidBody.original.ipynb \
  'https://raw.githubusercontent.com/demotu/BMC/dfe65e2652874c735cd917144cfb3f20f1bdb70a/notebooks/KinematicsOfRigidBody.ipynb'

pilot=experiments/track_b_notebook_22652
docker build --platform linux/arm64 --target baseline -t sna-track-b-22652:baseline "$pilot"
docker build --platform linux/arm64 --target repaired -t sna-track-b-22652:repaired "$pilot"
python3 "$pilot/verify.py" data/raw/KinematicsOfRigidBody.original.ipynb
```

The lock files pin the wheels used to build the two images. Each verification
case runs in a fresh non-root container with no network and a read-only root
filesystem. The corpus database is required for candidate selection and is not
needed to replay this selected case.

## Attribution

The source notebook is from the
[demotu/BMC scientific computing notes](https://github.com/demotu/BMC/tree/dfe65e2652874c735cd917144cfb3f20f1bdb70a)
and is licensed under [CC BY 4.0](LICENSE-BMC.txt). The repaired copy retains its
source text, binds both frame counts to the length of their time grids, and
clears saved outputs. Its numerical inputs are values defined in the notebook.
Case-selection metadata comes from [Zenodo record 8226725](https://doi.org/10.5281/zenodo.8226725).
