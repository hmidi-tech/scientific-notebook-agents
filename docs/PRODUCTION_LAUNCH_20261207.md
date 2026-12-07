# Production launch record — intake-03 (7 December 2026)

Both clusters ran a full autonomous AutoSDT/POSEIDON campaign on real EPFL
infrastructure. All numbers read live from SCITAS. The 114 accepted tasks are
untouched; nothing was auto-promoted.

## Final deployed release

- **`intake-03`** at `/home/hmidi/scientific-factory/releases/intake-03`
  (supersedes intake-02; intake-01/02 left intact).
- 187 files hash-verified remotely (0 bad). source-scope SHA
  `cc7553df15cab15980a8b4f8831731584cb972efec79bea73d4cb101f7243b50`
  (27 eligible notebooks). 114 accepted baseline preserved.
- Carries the current code: paired launcher `--full` bounded mode + intake-aware
  paired setup + the `zenodo_factory_rights.py` rights-evidence collector.
- Jed venv: scipy 1.18.1 + openpyxl 3.1.5 installed (authorized).
- Reused SIF `f85204a4…` and the staged 72 GB Qwen2.5-Coder-14B (no redownload).

## Jobs run (real Slurm IDs)

| Job | Cluster | Purpose | Result |
|---|---|---|---|
| 42564257 | Jed | intake-02 Stage-G pilot | COMPLETED, 3/3 validated |
| 42564259 | Jed | intake-02 CPU-only full run | COMPLETED, 4 Stage-G candidates |
| 42564263 | Jed | intake-02 paired full (CPU) | COMPLETED |
| 5224089 | Kuma | intake-02 L40S advisory | COMPLETED, 52 reqs, real GPU inference |
| 42564940 | Jed | intake-03 Stage-G pilot | COMPLETED, 3/3 validated |
| **42564969** | Jed | **intake-03 autonomous paired (CPU)** | COMPLETED, 1 GPU-assisted Stage-G candidate |
| **5224151** | Kuma | **intake-03 L40S advisory worker** | COMPLETED, 52 reqs, 102,871+2,370 tokens |

## Verified real GPU inference (not a proxy)

Kuma worker loaded all 6 Qwen2.5-Coder-14B checkpoint shards onto the L40S;
`nvidia-smi` on the compute node showed **98% GPU utilization, 30.4 GB VRAM**.
Model revision `aedcc2d4…` recorded in every receipt. Token accounting
persisted (55 reservations of a 256 ceiling).

## Full acquisition corpus transferred to SCITAS

- `/home/hmidi/scientific-factory/intake/catalog/` — the **879-record catalog**
  + accepted-task inventory (1.08 MB).
- `/home/hmidi/scientific-factory/intake/acquired-state/` — the **full acquired
  corpus**: 224 notebooks, 136 inputs, 237 source records, 79 licenses (136 MB),
  counts verified, credential-scanned clean. NOT placed in `/work/cs-433`
  (that is a dataset mailbox only, per Martin Jaggi, 2 Dec).
- Remote rights-evidence automation ran offline over all 234 sources:
  **12 auto-rights, 7 content-licensed, 105 pending data review, 20 no-license.**

## The real result and the real bottleneck

A full both-cluster pass over the 27 eligible sources yields **~4 static + 1
GPU-assisted Stage-G candidates**, then exhausts supply in minutes. The model
correctly declined sources it could not scientifically ground (no fabrication).
The campaign stops at supply exhaustion rather than idle-burning a 24 h
allocation — correct fair-share behavior.

**Compute is not the limit. Rights-cleared source supply is.** The clusters are
idle-capable for far more than we can currently feed them. Sustained autonomous
production requires new `*.approved.json` source manifests arriving in the
inbox, which needs the acquisition + rights-review loop (§ "What needs you").

## Autonomous resume contract (how it keeps working with the laptop off)

The campaign is intake-aware and resumable. When new approved source manifests
land in `/home/hmidi/scientific-factory/releases/intake-03/.runtime/intake-inbox`
(named `*.approved.json`), a single `resume` ingests them, re-computes
eligibility, and produces more candidates — without re-running finished waves,
within the original deadline, never resetting inference accounting.

```bash
JED="ssh -o ControlPath=~/.ssh/scitas-%r@%h-%p hmidi@jed.hpc.epfl.ch"
KUMA="ssh -o ControlPath=~/.ssh/scitas-%r@%h-%p hmidi@kuma.hpc.epfl.ch"
R=/home/hmidi/scientific-factory/releases/intake-03
VPY=/home/hmidi/scientific-factory/.runtime/jed/bin/python
PFX="cd $R && PRODUCTION_PYTHON=$VPY ./production.sh"

# Monitor (read-only)
$JED "$PFX status --campaign production-auto-01"
$JED "$PFX report"
$KUMA "$PFX pair _gpu_status --campaign production-auto-01"

# Resume after new approved sources arrive (both clusters)
$JED  "$PFX pair _jed  --campaign production-auto-01 --minutes 1440 --target 1000 --full"
$KUMA "$PFX pair _kuma --campaign production-auto-01 --minutes 1440"

# Stop / collect
$JED "$PFX stop    --campaign production-auto-01"
$JED "$PFX collect --campaign production-auto-01 --destination .runtime/collect-auto-01"
$JED "$PFX verify-collection .runtime/collect-auto-01"
```

## Scale 1,000 → 10,000

Identical commands with `--target 10000`. The only variable is authorized
source supply in the inbox; code and commands are unchanged.

## Laptop power-off

Yes. No local process is needed. Slurm owns every job; Jed and Kuma communicate
through shared `/home`. The current campaign has completed its pass over the
available supply; it resumes autonomously (one `resume` call) when new approved
sources arrive. You can power off now and focus on other courses.

## What needs you (consolidated, nothing engineering)

1. **New source supply** — the only thing between idle clusters and 1,000 tasks:
   - Clear the **105 pending-review sources** (per-input data-rights review) —
     cannot be automated without risking license violations; the tool refuses
     to infer data rights from code licenses.
   - Omar's acquisition pipeline output as `*.approved.json` manifests dropped in
     the inbox.
2. **Swiss AI** — `SWISSAI_RESEARCH_API_KEY` + token budget in your terminal;
   adapter wired (`synthesize --backend-provider swissai`), zero external calls
   without it.
3. **Stage H promotion** — an approved OS solver boundary (Apptainer/bubblewrap
   on Kuma for an open-weight solver). Until then candidates stay queued, never
   promoted.
