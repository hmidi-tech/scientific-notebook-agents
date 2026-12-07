# Consolidated production authorization request (7 December 2026)

One request covering deployment manifest, compute, inference budget and data
permissions, so a long remote campaign can run with the laptop powered off.
Grounded in the live remote diagnostic (`docs/REMOTE_DIAGNOSTIC_20261207.md`).
Nothing here has been executed; this is the single approval gate.

## A. Deployment manifest (full inventory, not a pilot)

- New release **`intake-02`** staged from the complete eligible scope:
  **27 notebooks, 99 files, 30.44 MB**, zero missing artifacts.
- Deterministic scope SHA (built locally this session):
  `f8e64f9643ad4d1627d3d36b680b2ad494da40b6bf5e3c043dd301e97363df42`
  (`.runtime/full-release/full-source-manifest.json`).
- Staged **alongside** the existing `intake-01` (never modify `intake-01` in
  place). The transfer re-verifies every file by SHA-256 after copy.
- Eligible IDs: 21, 2826, 2827, 4253, 4256, 4678, 5859, 5861, 5862, 6270,
  6990, 18910, 18912, 18913, 18914, 19416, 19515, 19519, 19661, 19673, 19676,
  20779, 20784, 22604, 22624, 22642, 22662.
- Excludes credentials, HOME, unrelated files, and the two already-promoted
  seeds (11264, 18923).

**Approve:** staging release `intake-02` from this exact 99-file scope.

## B. Compute allocations (within measured limits)

- **Jed:** account `cs-433`, partition/QoS `academic` (7-day wall, 1152 CPU
  GrpTRES). Request: one resumable campaign of up to 24 h wall, 2–4 CPU
  workers, 4–16 GB — well inside limits. Cost estimate CHF 0.00.
- **Kuma:** QoS `academic` (3-day wall, 4 L40S/user). Request: one L40S
  inference worker (reuse the staged 72 GB Qwen2.5-Coder-14B snapshot; no new
  download), bounded by the paired launcher's GPU-minute ceiling.
- Clusters are not federated: Jed and Kuma are submitted independently and
  communicate through shared `/home`.

**Approve:** the bounded Jed campaign + one Kuma L40S inference worker under
`cs-433`/`academic`.

## C. Inference budget

- **Swiss AI:** provide `SWISSAI_RESEARCH_API_KEY` in the operator terminal and
  a token/request ceiling (proposed: ≤24 synthesis reservations for a first
  tranche, cumulative budget never reset across resumes). Model
  `SwissAI-Research/Qwen/Qwen3.8-27B`.
- **Kuma local inference:** genuine on-GPU generation only, never an API proxy.
- **Codex:** quota currently exhausted; not required for Stage-G production.

**Approve:** the Swiss AI key + token ceiling, and local Kuma inference.

## D. Data permissions

- The 27 eligible sources are already rights-reviewed (content-license or
  author-generated data in the authors' own permissive repos).
- **Pending (highest leverage):** reviewer authorization to clear the **105
  pending-review sources** (per-input data rights). This is the single change
  that roughly triples productive supply toward the 1,000 target.

**Approve:** (i) production use of the 27 cleared sources; (ii) a rights-review
pass on the 105 pending sources.

## E. Remote dependency install

Jed venv currently has only numpy + pandas. **Approve** adding `scipy` +
`openpyxl` (and `scikit-learn` if sklearn workflows are in scope) to widen
extraction coverage. Pinned versions recorded in the deployment config.

## F. Stage H & promotion policy

- Stage-G production (reference + deterministic evaluator) is authorized by A–E
  and produces **candidates**, not accepted tasks.
- **Promotion to FINAL_ACCEPTED stays blocked** until an approved independent
  solver boundary exists (institutionally assessed Apptainer/bubblewrap on Kuma
  for an open-weight solver, or a scoped blinded Codex/Swiss AI protocol). The
  114 accepted tasks are preserved untouched.

**Decide:** which Stage-H boundary to pursue; until then, candidates queue.

---

## What runs after approval (laptop can then power off)

```bash
# From the Jed frontend (operator SSH), after intake-02 is staged + verified:
cd /home/hmidi/scientific-factory
PRODUCTION_PYTHON="$PWD/.runtime/jed/bin/python" \
  ./production.sh setup --profile scitas --policy .local/scitas-policy.json \
  --rights <reviewed-rights-files...>

# 1. Pilot (Slurm, ≤6 min) — proves Stage G on >=2 sources under this deployment
./production.sh pilot --profile scitas
./production.sh status --campaign scitas-pilot

# 2. Full 24 h campaign over ALL eligible sources (this is the scale command)
./production.sh run --profile scitas --hours 24 --target 1000
./production.sh status        # read-only, safe to poll
# -> prints the submitted Jed job id; Slurm owns it. Close SSH, power off.

# Later: collect from any checkout with the SSH master
./production.sh report
./production.sh collect --destination .local/scitas-campaign-evidence
./production.sh verify-collection .local/scitas-campaign-evidence
```

**Scale from 1,000 to 10,000:** the identical `run` command with
`--target 10000`; the coordinator ingests additional approved sources as they
arrive in the intake directory and resumes against the same campaign. The only
thing that changes between 1k and 10k is the authorized **source supply**, not
the command or the code.
