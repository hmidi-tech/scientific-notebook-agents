# Zenodo notebook recovery estimate

See the [study report](../../reports/track-b-recovery-estimate.md) for the
estimate, the per-category results, and the task specification.

- [Protocol](protocol.json) and [draw](sample.json) record the unit of analysis,
  seed, population and original execution metadata.
- [Source receipt](source-receipt.json) records the pinned acquisition results.
  [Asset manifest](assets.json) gives checksums and rights for the two repairs.
- [Baselines](baselines.json) and [repair checks](repairs.json) capture the
  observed outcomes. Error cell indices are zero-based among code cells.
- [Case classifications](observations.json) and [estimate](results.json) give
  the decisions and weighted totals. Unresolved cases stay in the denominator.

Use Python 3.12 or later from the project root. A source acquisition uses
unauthenticated GitHub endpoints. Raw artifacts stay under the ignored
`data/raw` directory. The two large CSVs are downloaded individually, verified
against pinned Git LFS pointers and checked against the Zenodo-linked release.
Docker replay uses the existing Linux ARM64 image from the
[notebook 22652 pilot](../track_b_notebook_22652/), pinned by image ID. The
replay commands do not fetch images or install packages.

```bash
study=experiments/track_b_recovery_estimate
scratch=.local/track-b-estimate-replay
raw=data/raw/track-b-estimate-replay
mkdir -p "$scratch"
python "$study/estimate.py" --database data/raw/db.sqlite --output "$scratch/sample.json"
cmp "$study/sample.json" "$scratch/sample.json"
python "$study/retrieve.py" "$scratch/sample.json" "$raw"
python "$study/acquire_inputs.py" "$raw"
python "$study/replay.py" "$raw" "$scratch/baselines.json"
python "$study/repair_checks.py" "$raw" "$scratch/repairs.json"
python "$study/estimate.py" --sample "$scratch/sample.json" \
  --observations "$study/observations.json" --output "$scratch/results.json"
cmp "$study/results.json" "$scratch/results.json"
```

Choose a fresh raw acquisition directory and new output files for each replay.
If Docker is outside `PATH`, set `SNA_DOCKER` to its executable. Replay
requires the pinned notebook and license bytes for the nine reviewed
baselines. Module errors, numerical checks and output hashes are comparable
between runs. Elapsed times vary. The reflectometry input is used for local
verification and its separate data license is still unresolved.
