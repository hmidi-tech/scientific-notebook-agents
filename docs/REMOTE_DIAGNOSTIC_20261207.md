# Remote diagnostic + production feasibility (7 December 2026)

Read-only diagnostics over the operator-authorized SSH masters to
`hmidi@jed.hpc.epfl.ch` and `hmidi@kuma.hpc.epfl.ch`. No remote file was
modified, no job was submitted, no external model was contacted. Every number
below was read live from SCITAS this session.

## 1. Verified remote resource envelope

### Jed (CPU)
- Account `cs-433`, partition `academic`. Nodes: 72 CPU / 504 GB each.
- QoS `academic`: **7-day wall**, GrpTRES `cpu=1152`, MaxSubmit 1801,
  MaxTRESPU `cpu=6624` (CPU-minutes per user ceiling).
- QoS `cs-433`: 3-day wall, `cpu=1152`, MaxTRESPU `cpu=6624`.
- Apptainer `1.4.0-1.el9` at `/usr/bin/apptainer`. Python SIF staged at
  `.runtime/python.sif`.

### Kuma (GPU)
- Account `cs-433`, QoS `academic`: **3-day wall**, `cpu=3154`,
  **`gres/gpu=4` per user** (up to 4 L40S concurrently).
- L40S nodes carry 8 GPUs each; H100 partition also exists (`academic_h100`,
  2 GPU, 3-day).
- Staged model `Qwen/Qwen2.5-Coder-14B-Instruct` rev
  `aedcc2d42b622764e023cf882b6652e646b95671`, **72 GB** on disk (weights +
  venv + wheels) under `.runtime/kuma-pilot-aedcc2d`.

### Storage
- Shared `/home`: 801 T total, 514 T free, visible from both clusters (no
  per-user HOME quota was returned by the tool — treat as unmeasured).
- `/scratch`: 481 T total, 107 T free, cluster-specific.

### Current job state
- `squeue -u hmidi` empty on both clusters. No active campaign.
- History matches the record: Jed `42563373`(FAILED)/`74`/`76`, `42563432`;
  Kuma `5223624/46/88`. All COMPLETED, none to rerun.

### Deployment gap found (needs authorization to fix)
- The Jed runtime venv `.runtime/jed` has only **numpy + pandas**; **scipy and
  openpyxl are absent**. The Docker/Apptainer reference path is stdlib-only, so
  this does not block the current CSV/TSV/XLSX-via-zipfile recipes, but it caps
  the off-host independent oracle (scipy stats) and any scikit-learn/scipy
  workflow. Installing these needs the "new dependencies" authorization.

## 2. Real deployable source inventory (measured)

`zenodo_scitas.inventory()` over the phase-2 state with the two canonical
reviewed rights files (`mass_production_05/rights.json`,
`automated_mass_production_v2/rights_v2.json`):

| Funnel stage | Count |
|---|---|
| Catalog records (discovery only) | 879 |
| Source records | 237 |
| Acquired notebooks | 234 (224 unique hashes) |
| Code notice verified | 233 |
| Verified code + some reviewed data | 29 |
| Cached approved input blobs | 44 |
| **Eligible for extraction (excl. 2 promoted seeds)** | **27** |

Eligible notebook IDs: 21, 2826, 2827, 4253, 4256, 4678, 5859, 5861, 5862,
6270, 6990, 18910, 18912, 18913, 18914, 19416, 19515, 19519, 19661, 19673,
19676, 20779, 20784, 22604, 22624, 22642, 22662.

Rights funnel (from `production-rights.decisions.json`): 234 examined → 11
auto-rights (content-license-covers-data) + 6 content-licensed; **105 pending
per-input data review**; 20 no license. The pending-105 is the main latent
supply and is gated on human data-rights review, not engineering.

## 3. Feasibility: is 1,000 / 10,000 realistic?

Empirical multiplier from our own accepted corpus: **114 tasks from 36 distinct
notebooks = 3.17 tasks/notebook mean** (range 1–11). POSEIDON-style derivations
(reproduction + subflow, with completion/correction held experimental) support
pushing the mean toward ~5 on rich workflows.

| Supply scenario | Productive notebooks | Projected accepted tasks |
|---|---|---|
| Currently rights-cleared only | ~27–36 | ~85–140 (114 already realized) |
| + 50% of the 105 pending-review clear | ~88 | ~280–440 |
| + 70% of pending-review clear | ~110 | ~350–550 |
| **1,000 tasks** | **~200–315 needed** | requires broad acquisition + rights review |
| **10,000 tasks** | **~2,000–3,150 needed** | far beyond the 879-record catalog |

**Conclusion.**
- **Compute is not the bottleneck.** Jed `academic` (1152 CPU, 7-day) and Kuma
  (4 L40S, 3-day) are ample for the CPU-bound extraction/reference/evaluator
  work and for local GPU inference.
- **Rights-cleared, executable source supply is the bottleneck.** 1,000 tasks
  needs roughly 200–315 productive notebooks. We have 27 eligible now and 105
  more pending human data-rights review; the catalog tops out at 879 records.
- **1,000 is reachable** only by (a) clearing the 105 pending sources, (b)
  acquiring and reviewing well beyond the current 234 toward the full catalog,
  and (c) raising extraction coverage (scipy/sklearn/multi-file) so more
  notebooks become productive at a higher tasks/notebook ratio.
- **10,000 is not reachable from the current catalog.** It needs a materially
  larger authorized source pipeline (Omar's acquisition at scale, additional
  repositories/archives) — this is a data-acquisition and permissions problem,
  not a compute or code problem.

## 4. What to request from Antonio (exact asks)

1. **Data-rights review throughput.** Authorization + reviewer time to clear
   the 105 pending-review sources (per-input data rights). This is the
   single highest-leverage unblock: it roughly triples the productive supply.
2. **Broader authorized acquisition.** Approve Omar's pipeline to acquire and
   rights-review toward the full 879 catalog (and beyond, for 10k), with a
   per-repository license and data-rights sign-off.
3. **Stage H solver boundary decision.** Approve either (a) an institutionally
   assessed Apptainer/bubblewrap OS boundary for an open-weight solver on Kuma,
   or (b) a scoped Codex/Swiss AI solver protocol with blinded export. Without
   this, production stalls at Stage G (candidates, not accepted tasks).
4. **Swiss AI budget.** A token/request budget and the `SWISSAI_RESEARCH_API_KEY`
   for authorized extraction/repair/solving on the rights-cleared subset.
5. **Remote dependency install.** Permission to add scipy + openpyxl (and,
   if sklearn workflows are approved, scikit-learn) to the Jed venv to widen
   extraction coverage.
6. **Production policy sign-off** (the `.local/scitas-policy.json`): source
   scope, dataset checksums, providers, model config, CPU/GPU concurrency,
   wall-time, repair budget, token budget, solver permissions, protocol
   version, promotion permissions.
