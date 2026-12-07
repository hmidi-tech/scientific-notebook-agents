# HPC resource integration — Jed extraction + Kuma inference

This document covers the Slurm backends for the source-grounded route. They
distribute the **offline** extraction/preparation work (Jed) and provide a
**genuine local open-weight inference** worker (Kuma). None were submitted
during the engineering session: no remote job was launched and no external
model was contacted, per the session constraints. The scripts are runnable
and were validated locally (one shard end-to-end, dry-run submission previews).

## Fixed constraints

| Setting | Value |
|---|---|
| Slurm account | `cs-433` |
| Partition | `academic` |
| Python env | `$HOME/venvs/ml26-hpc` (existing Python 3.12) |
| Kuma GPU | one L40S (`--gres=gpu:l40s:1`) |

## Isolation contract

* **Static sharding.** `submit_jed.sh` launches a Slurm array; each array task
  takes a distinct static shard of the authorized id list
  (`id % shard_count == shard_index`), so two workers never share a notebook id.
* **Isolated manifests.** Each worker writes
  `<run>/manifests/shard_<i>_of_<n>.json` (Jed) or `<run>/manifests/kuma_<i>.json`
  (Kuma) and its own per-shard factory-state mirror (symlinked caches, fresh
  `tasks/`). A worker never writes shared acceptance state.
* **Central aggregator only.** `aggregate_manifests.py` is the only component
  that reads the manifests together. It is read-only over them, flags any
  shard id overlap (a sharding bug), and proposes acceptance without mutating
  the committed ledger. A task is accepted only after operator-gated Stage G/H
  evidence; the committed 112-task ledger is never changed by a worker or the
  aggregator.
* **No accidental external inference.** Both workers refuse to start if a
  Swiss AI / OpenAI / Codex / Anthropic credential is visible, and both submit
  scripts `unset` those variables in the batch environment. The Jed worker is
  offline-only. The Kuma worker loads an **open-weight model on the allocated
  GPU** via transformers; it is not a proxy that reserves a GPU to call Swiss AI.
* **Parameterized identity.** Model and provider are parameters
  (`--provider local_transformers --model <id-or-path>`), never hardcoded to
  Swiss AI. Inference accounting (requests, prompt/completion tokens, model id)
  is recorded in the Kuma manifest and surfaced by the aggregator so historical
  inference accounting is preserved.
* **Explicit resource limits.** Submit scripts set `--time`, `--mem`,
  `--cpus-per-task` (and `--gres` for Kuma); the Kuma worker additionally bounds
  `--max-new-tokens`, `--max-requests` and `--request-timeout`; the Jed worker
  caps its Docker execution seconds.

## Exact commands (operator terminal, after authorization)

Preview the Jed submission (submits nothing):

```bash
RUN=experiments/runs/jed_campaign IDS="11264 18923" SHARDS=2 DRY_RUN=1 \
  bash scripts/hpc/submit_jed.sh
```

Submit the Jed extraction array (on Jed):

```bash
RUN=experiments/runs/jed_campaign IDS="11264 18923" SHARDS=2 \
  bash scripts/hpc/submit_jed.sh
```

Run one Jed shard locally exactly as a worker would (useful for testing; scrub
credentials first so the offline guard is satisfied):

```bash
env -u SWISSAI_RESEARCH_API_KEY -u SWISSAI_BASE_URL -u OPENAI_API_KEY \
    -u CODEX_API_KEY -u ANTHROPIC_API_KEY \
  python -m scripts.hpc.jed_extraction_worker \
    --run experiments/runs/jed_pilot --ids 11264 18923 \
    --shard-index 0 --shard-count 1
```

Aggregate the shard manifests (read-only; proposes acceptance):

```bash
python -m scripts.hpc.aggregate_manifests --run experiments/runs/jed_campaign
```

Preview and submit the Kuma genuine inference worker (on Kuma):

```bash
RUN=experiments/runs/kuma_campaign MODEL=<open-weight-id-or-path> DRY_RUN=1 \
  bash scripts/hpc/submit_kuma.sh          # preview, submits nothing

RUN=experiments/runs/kuma_campaign MODEL=<open-weight-id-or-path> \
  PROMPTS=experiments/runs/kuma_campaign/prompts.json \
  bash scripts/hpc/submit_kuma.sh          # submit the L40S job
```

Validate the Kuma worker arguments and environment without a GPU or model load:

```bash
python -m scripts.hpc.kuma_inference_worker \
  --run experiments/runs/kuma_pilot --model <open-weight-id-or-path> --dry-run
```

## Local validation performed in the engineering session

* Jed worker, one shard (`--shard-count 1`): both pilot notebooks → 2
  REFERENCE_VALIDATED, one isolated manifest.
* Jed worker, two shards (`--shard-count 2`): shard 0 → 11264, shard 1 → 18923,
  no id overlap, two isolated manifests.
* Aggregator: reconciled both shards to 2 REFERENCE_VALIDATED, 0 overlaps,
  `committed_ledger_modified: false`.
* Kuma dry-run: no GPU, no model load, manifest status `DRY_RUN_NO_MODEL_LOADED`.
* Both submit scripts dry-run: correct `cs-433` / `academic` / `ml26-hpc`
  sbatch commands with credential scrubbing.

## Keep local until remote isolation is confirmed

Docker validation (factory reference + Stage G evaluator) and independent
blinded solving stay **local** until remote isolation and permissions are
confirmed. RCP is optional and not wired here. Do not transfer secrets,
restricted scientific data or unauthorized artifacts to any compute node.
