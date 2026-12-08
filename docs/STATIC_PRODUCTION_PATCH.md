# Static source-grounded production patch (2026-12-07)

## Scope and evidence

This is an additive patch against the supplied `scientific_factory_code.tar.gz`
snapshot. It does not overwrite existing factory scripts, alter the historical
ledger, install dependencies, send model requests, or submit remote jobs.

The new route recognizes a restricted, explicit pandas AST subset: literal
`read_csv` paths with default options, numeric column assignments using
`+ - * /`, and scalar or joint-group reductions (`mean`, `sum`, `min`, `max`,
`median`, `std`, `count`). Bracket column access only. Unsupported code clears
static bindings. Missing/nonfinite dependencies, ambiguous input rights,
incorrect pinned hashes, unsupported grouping-key types and disagreement with
an independent pandas implementation are rejected. It is a conservative
subflow compiler, not a general Python notebook executor. No arbitrary
notebook code is executed. The original data are read locally; only required
columns are packaged using the existing projector.

The original source AST and checksum-pinned input define the computation.
The pandas and stdlib paths are independent numerical implementations of the
supported grammar, not a demonstration of arbitrary original-workflow fidelity.
Scientific approval of this restricted protocol remains required.

Tests in the supplied snapshot: 35 passed, 4 skipped, including 14 new
SYNTHETIC tests. The archive omitted experiments/, reports/, data/ and the
real Docker environment. Full factory integration, promotion against actual
receipts, remote execution, and throughput have not been tested in this
container. Ruff was not available. No claims of additional real tasks are made.

## Installation

Use `apply_patch.py` in the delivery ZIP with `--repo` set to the existing
worktree. It verifies the payload hashes, refuses to overwrite differing files,
and copies only the files listed in its manifest. Reapplying identical files
is harmless. It does not run any production command.

In ml26, from the worktree root:

```bash
python -m pytest -q tests/test_zenodo_static_patch.py
```

## A. Register the previously solved pilot (no external calls)

Stop any legacy controller before running these commands. The new operator
lock is shared by the two new launchers but not by pre-existing controllers.
Do not run other factory operators concurrently against this worktree.

```bash
python -m scripts.zenodo_promote_verified \
  --package experiments/runs/source_grounded_pilot_01/package \
  --solver experiments/runs/source_grounded_pilot_01/solver_stageH_20261207_060433
```

This is a preview. It discovers the matching Stage G summary and verifies the
actual package, reference reruns, control receipts, solver oracle checks and
candidate digests, then re-derives the global deduplication and acceptance
ledger in memory. It rejects any result that drops a historical accepted ID.
If more than one matching Stage G run is found, specify `--evaluator` with its
actual path. If the preview shows 112 -> 114 and the prior scientific/data
permissions are confirmed, repeat the command with `--apply --confirm`.
The operator saves a local ledger backup and registers evidence aliases using
existing directory naming conventions. The actual pilot evidence directories
must be retained. No additional Stage H call is needed. No Git operation is
performed. Training/publication rights are separate.

The historical `isolation_verified` flag checks the blinded directory contents,
not an independently proven OS read boundary. Do not interpret it as proof of
host-wide isolation. The existing Codex workspace-write sandbox requires a
separate isolation assessment before unattended external solving.

## B. One-command offline campaign

```bash
bash scripts/operator/run_static.sh --target 1000 --hours 12 --limit 1000
```

Defaults: the two existing reviewed rights files, all locally acquired source
records, at most 1000 compiled candidates, waves of 20, up to four reference
workers, no Swiss AI or Codex calls. The campaign creates a persistent recipe
queue and private per-wave state mirrors; it uses the existing batch, export,
evaluator and pre-solve dedup stages. It does not count a Stage G pass as final
acceptance. The command stops at the target, queue exhaustion, deadline or
infrastructure error. The `--hours` limit is per launch, not a lifetime quota.
`nohup` survives terminal closure but not shutdown/sleep of the WSL host.

```bash
bash scripts/operator/run_static.sh status
# Resume: repeat the identical run command (same CAMPAIGN and generation config).
```

`static-report.json` records supported, blocked and unsupported candidates;
`campaign-report.json` and `wave-*/latest.json` distinguish references,
evaluators, solves and promotions. New source/rights changes require a new
CAMPAIGN directory. The static queue is not a continuous acquisition daemon.
No supply or acceptance yield has been measured on the real corpus.

## C. Optional Stage H and acceptance (disabled by default)

A policy file must contain actual authorized notebook IDs and original input
SHA-256 values, a reference to the supervisor/institutional approval, approval
of the restricted static-source protocol, and a separate assessment of the
solver isolation boundary. Do not set these fields true merely to run a job.
A template with all approvals false is provided in the patch. Before enabling,
confirm the external processing permissions, quota, and isolation policy.

After these decisions, the SAME campaign can be resumed with
`--policy path/to/approved.json --solve-budget N --promote`. `N` is the total
new solver reservation ceiling for that campaign, including prior reservations,
not an additional budget on each resume. The pipeline reads the real solver
reservation files, limits attempts, never silently resets them, and promotes
only the solved authorized subset. The actual full Stage H/promotion path
requires testing on the worktree; it was not run here. If a provider is down,
failed attempts remain in the evidence; automatic re-spending is disabled.

## D. HPC and remaining blockers

The uploaded Jed and Kuma scripts remain unchanged. Their real remote
execution was not demonstrated. Jed must run on allocated compute nodes;
static extraction can be transferred once the code, rights and cache are
approved and deployed. The old Jed worker performs Docker validation and is
not automatically safe/available on SCITAS. Kuma's transformers worker is not
connected to the static campaign; it requires compatible locally pinned model
weights and a verified L40S allocation. Do not submit its existing GPU job
blindly (the supplied submit script uses partition `academic`, whereas the
operator's tested L40S allocation used `l40s`). No automatic SSH or GPU
submission is performed by this patch.

Unsupported source computations (XLSX, transpose, rolling windows, multiple
inputs, dynamic code, statistical tests, etc.) and new data acquisition are
future coverage extensions, not silently accepted. Existing two manually
reviewed source-grounded seeds are preserved. Completion and Correction are
not implemented here. Scale up only after measuring real new candidates and
validations on the supplied cache. A target of 1000 is a ceiling/goal, not a
promise of supply or throughput.
