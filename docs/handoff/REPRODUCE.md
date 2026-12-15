# Reproduce and extend

Requirements: Linux, Python 3.12 or later, Docker. The producer itself uses the
standard library.

## Verify the transfer

```bash
sha256sum -c SHA256SUMS
```

## Set up the kit

```bash
unzip production-kit-PRIVATE.zip -d kit && cd kit
docker build -t sna-sci:handoff docker/
export SNA_SCI_IMAGE="$(docker image inspect --format '{{.Id}}' sna-sci:handoff)"
export SNA_DOCKER="$(command -v docker)"
```

A rebuilt image has a different ID from the one in our receipts, and its build
from this recipe is NOT_RUN. Package versions are pinned; transitive ones are not.

## Replay from the 737-task checkpoint

```bash
python scripts/run_diversified_production.py \
  --queue replay-queue.json --output deliverables/replay --workers 8
```

The replay ends **four tasks below the union**. Two were imported from archived
receipts held in another checkout. Two others
(`..._first_order_temperature_accumulated_local_effect`,
`..._matched_day_conditional_poisson_changepoint`) were integrated before the
family overlap gate existed, and the gate now holds them for semantic review.

Tested on the producing machine with the pinned image, from the kit of the
1,043-task checkpoint: 1,039 tasks replayed, no unexpected task and the four
differences above. A replay of later waves, and on another machine, is NOT_RUN.

## Continue from the latest checkpoint, or resume

```bash
python scripts/run_diversified_production.py \
  --queue deliverables/diversified-production/queue.json
```

Completed waves are skipped, an existing checkpoint directory is verified instead
of rebuilt, and a failure is recorded in `state.json` as `FAILED`.

## Add tasks

The producer does not invent tasks. Write a module
`experiments/zenodo_task_handoff/continuation_<name>.py` with `CASES`
(method to anchor task, dataset member, instruction, oracle description),
`DIVERSITY`, `reference(method, rows)` and then `oracle(method, rows)`.
Review data rights, record the semantic relation in `scripts/method_overlap.py`
if needed, then append a wave to `queue.json`.

## Re-execute the references of any union

```bash
python scripts/reexecute_references.py --union <union.zip> --output <dir> --workers 8
```

Scaling to many thousands of tasks needs method-level review at the same pace.
Combining columns and statistics would raise the count without adding methods.
