# Recovery of Python notebooks without archived executions

This experiment reviews the two Python cohorts identified from the Zenodo v2
archive. The [report](../../reports/track-b-python-recovery.md) gives the
measured results and the two tasks based on published city data.

- [Protocol](protocol.json) and [cohort](cohort.json) describe the target and
  the purposeful review batch.
- [Source acquisition](acquisition.json) and [visual examples](visual-acquisition.json)
  pin source files and license notices to their archived commits.
- [Groundwater inputs](input-receipt.json), [energy inputs](holoviews-input-receipt.json)
  and [CYCLANDS inputs](cyclands-inputs.json)
  pin the groundwater files and the checksummed publisher releases. The city
  archives have separate license notices.
- [Numerical checks](results.json), [whole-notebook runs](whole-results.json),
  and [summary](summary.json) record current execution results. Source archives
  and datasets stay in the ignored `data/raw` directory.

The base image is `sna-track-b-22652:repaired` from the existing kinematics
experiment, image ID
`sha256:76217e5960bbf4639be2bfebbce1d0ee82021f2fe8e700521fa650a2c354e00c`.
The wheel locks specify Python 3.12 ARM64 packages obtained from PyPI. The
whole-notebook runs use a second local image that pins Param to 2.2.1 for
compatibility with HoloViews. Build both images without networking from
local, checksum-verified wheels.

```bash
study=experiments/track_b_python_recovery
raw=data/raw/track-b-python-replay
scratch=.local/track-b-python-replay
mkdir -p "$scratch"

python "$study/cohort.py" data/raw/db.sqlite "$scratch/cohort.json"
cmp "$study/cohort.json" "$scratch/cohort.json"
python "$study/acquire.py" "$scratch/cohort.json" "$raw" "$scratch/acquisition.json"
python "$study/cyclands_inputs.py" "$raw" "$scratch/cyclands-inputs.json"

python "$study/run_checks.py" "$raw" "$scratch/numerical.json"
python "$study/replay_whole.py" "$raw" "$scratch/whole.json" \
  --image sna-track-b-python-recovery:compat-20261203
python "$study/summarize.py"
```

The replay programs verify the acquired files against the checked-in
receipts, then run the numerical source or notebook cells in fresh
containers with no network or host mounts. The receipts store output hashes
for the numerical slices. The duration and runtime image identifiers may
change when the images are rebuilt.

The numerical replays use the checked-in [original library pins](environment.in)
and [transitive wheel hashes](environment.lock). The compatible whole-notebook
replay uses the [Param wheel lock](environment-compat.lock). To build the
images, populate an ignored build directory with the appropriate wheels,
copy the matching Dockerfile and lock, then build with `--pull=false
--network=none --platform linux/arm64`. The base experiment uses the
`sna-track-b-python-recovery:20261203` tag and the Param variant uses
`sna-track-b-python-recovery:compat-20261203`.
