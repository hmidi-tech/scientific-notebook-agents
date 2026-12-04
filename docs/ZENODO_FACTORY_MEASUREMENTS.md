# Zenodo task factory — measured results (Phase 2 continuation)

All numbers below are measured in `ml26` (Python 3.12.14) with Docker
29.9.3. Receipts are linked; no figure is asserted without a receipt.

## 1. Candidates validated and total available

| Set | Candidates | Notebooks | Docker runs | Values checked |
|---|---|---|---|---|
| Pilot (`zenodo_d3_batch`) | 3 | 3 | — (prior) | — (prior) |
| Batch 01 | 10 | 8 | 20 | 740 |
| Batch 02 | 9 | 8 | 18 | 1604 |
| Batch 03 | 3 | 2 | 6 | 50 |
| **Total available** | **25** | — | — | — |

Batch 03 adds two new scientific domains (microbial physiology,
structural biology). A fourth candidate (`22606_bsp_mass_fractions`) was
prepared and validated but **blocked at delivery**: the Dempster-Winter body
segment table is third-party published reference data (Dempster 1955; Winter
2009) redistributed in a CC-BY-4.0 repository, and the repository's content
license cannot relicense the underlying textbook table. It stays out of the
delivered batch. Detail:
[`production-batch-03.json`](../experiments/zenodo_d3_factory/production-batch-03.json),
[batch-03 README](../experiments/zenodo_d3_factory/batch-03/README.md).
Batch 02 detail: [`production-batch-02.json`](../experiments/zenodo_d3_factory/production-batch-02.json),
per-task table in the [batch-02 README](../experiments/zenodo_d3_factory/batch-02/README.md).
Every batch-02 reference ran twice in network-disabled Docker, matched an
independent exact-rational oracle, and rejected a SYNTHETIC negative
control. Maximum absolute error across the nine tasks was 1.1e-13.

## 2. Export paths for Simo

- `experiments/zenodo_d3_factory/batch-01/matched_tasks/` — 10 tasks.
- `experiments/zenodo_d3_factory/batch-02/matched_tasks/` — 9 tasks.
- `experiments/zenodo_d3_batch/matched_tasks/` — 3 pilot tasks.

Each `matched_tasks/<task>/` holds `task_instruction.txt`, `gold_program.py`
and `benchmark/datasets/`. Blinded-solver export (instruction + datasets
only) is produced by `zenodo_task_factory.py solver-export`.

## 3. Unattended model-assisted synthesis

`scripts/zenodo_factory_synthesis.py:ModelBackend` adds a third synthesis
path alongside the deterministic `TemplateBackend` (`AUTOMATIC_TEMPLATE`)
and the interactive `SessionBackend` (`SESSION_ASSISTED`). It is wired into
the orchestrator through `zenodo_task_factory.py synthesize --model-synthesis`.

Contract, verified by `tests/test_zenodo_model_synthesis.py`:

- Receives notebook cells, dependency slices, scientific-computation
  context, authorized dataset paths/schemas and source provenance
  (`context_payload`); the payload contains no gold program or oracle.
- Produces structured proposals; the factory attaches the reviewed,
  checksum-pinned dataset and the independent oracle itself, so the model
  cannot introduce an unlicensed input or weaken a numerical result.
- Reuses deterministic templates first (template backend runs before it).
- Configurable authorized CLI/model (`--model-command`, `--model`), bounded
  inference budget (`--inference-budget`, enforced by a file-locked
  reservation ledger), response caching keyed on
  (notebook sha, context sha, backend, model), resume (cache hits bill
  nothing), and failure handling (timeout kill, nonzero exit, malformed
  output all yield no proposal rather than a fabricated one).
- Every accepted recipe is labelled `UNATTENDED_MODEL`.

Offline demonstration (no real provider; a local SYNTHETIC stand-in CLI
emits the structured proposal). Receipt:
[`measurements/model-synthesis-demo-proposals.json`](../experiments/zenodo_d3_factory/measurements/model-synthesis-demo-proposals.json).

- `synthesize --model-synthesis` over the 96-notebook phase-2 state:
  cache-only run made 0 model calls (2 cache misses, no fabrication).
- With the stand-in CLI and budget 4: 2 model calls, 2 cached, 2
  `UNATTENDED_MODEL` proposals (notebooks 6277, 19519).
- Re-run (resume): 2 cache hits, 0 model calls.
- Both model proposals, validated cached-only through the normal `batch`
  path, passed two isolated Docker executions each against the independent
  oracle (6277: 8 rows / 40 values; 19519: 1 row / 5 values), with the
  SYNTHETIC negative control rejected.

This demonstrates the full unattended loop end to end without Codex and
without any paid provider. A real authorized backend is a drop-in
`--model-command`; **no real provider was invoked in this session.**

## 4. Paired full-notebook vs dependency-slice comparison

`scripts/zenodo_factory_compare.py` replays each registered case twice in
the pinned D3-Gym scientific image (`sha256:dcf820…`, cached locally): once
as the full notebook, once as the AST dependency slice for the probe
variable. The image has numpy, scipy and matplotlib but not pandas, sklearn,
sympy or seaborn (measured by introspection). Receipts:
[v1, 2 cases](../experiments/zenodo_d3_factory/measurements/paired-comparison-receipt.json)
and [v2, 3 cases](../experiments/zenodo_d3_factory/measurements/paired-comparison-v2-receipt.json).

| Notebook | Full notebook | Dependency slice | Outcome |
|---|---|---|---|
| 22642 (elbow forces) | FAILED — `ModuleNotFoundError: sympy`, 0/22 units | PASS — 3/3 units, 300 values match oracle | RECOVERED |
| 22662 (3D pendulum, e1 basis) | FAILED — `ModuleNotFoundError: IPython`, 0 units | PASS — 15 values match oracle | RECOVERED |
| 19519 (CSDL join) | FAILED — `ModuleNotFoundError: pandas` | FAILED — `ModuleNotFoundError: pandas` | INCONCLUSIVE |

Categorized outcomes across the three paired cases:

- **Successful recovery (2):** 22642 and 22662 — the dependency slice ran
  and its output hash equals the independent oracle hash while the full
  notebook failed on a missing dependency it never reached (sympy, IPython).
- **Inconclusive (1):** 19519 — the pinned image lacks pandas, so neither
  arm executed. Recorded as not comparable rather than adjusted. The
  delivered 19519 reference instead uses a standard-library-only adaptation,
  which is why its Docker reference passes where the raw notebook cannot.
- **Scientific mismatch (0):** none observed; no slice produced a wrong
  numeric answer against its oracle.

Three cases are not a population estimate. The measured pattern is that
dependency-aware slicing can recover a numeric result when the full
notebook aborts on an unrelated missing dependency; we do not claim a
general recovery-rate improvement from this sample.

## 5. Synthesis accounting

| Path | Delivered recipes | Mechanism |
|---|---|---|
| `AUTOMATIC_TEMPLATE` | batch-02: 2 | Static analysis + exact-rational oracle |
| `SESSION_ASSISTED` | batch-02: 7, batch-03: 3 | Reviewed standalone programs, curator session |
| `SYNTHETIC_BACKEND` | 0 (demo only) | Stand-in CLI; labelled distinctly, never counted |
| `UNATTENDED_MODEL` (authorized Codex) | 0 (quota exhausted) | Authorized CLI backend, budgeted, cached, resumable |

Phase-3 sources inspected: 126 state entries, 125 acquired, 123 distinct
notebook contents, 304 static subtask signals. New external model
invocations that produced a delivered candidate: 0. One real Codex call was
attempted (section 7) but returned nothing usable before the quota blocked
further calls. Execution times: accepted batch references complete well
under the 30 s cap (0.4–1.0 s typical). Failure categories observed:
`MISSING_DEPENDENCY` (paired full-notebook arms), `RIGHTS_UNCERTAIN`
(blocked BSP third-party table), plus one BLOCKED source (relative pointer)
and one acquisition over byte budget.

## 6. Dataset eligibility (Phase 3, `scripts/zenodo_factory_rights.py`)

Deterministic provenance extraction over the 125-source phase-3 state.
It resolves repository-relative data references to pinned
`raw.githubusercontent.com` URLs, checksums them, and attaches the archived
SPDX license, **never inferring data rights from a code license**:

- content-licensed (Creative Commons) sources auto-covering data: 4
  (demotu/bmc, CC-BY-4.0), producing 9 checksum-pinned rights records;
- data files under a code license (MIT/BSD/Apache): 38, flagged
  `PENDING_DATA_REVIEW` (not auto-accepted);
- data files with no archived license: 20, flagged `NO_LICENSE`.

The three batch-03 code-licensed sources were reviewed individually and the
rights basis documented per recipe (`rights_scope`): carboxecoli pH/OD600
are the authors' own wet-lab data in their MIT paper repo; fingernat
resolutions are public RCSB PDB factual metadata. Decisions receipt lives
beside the output under `experiments/runs/rights_probe_*/rights.decisions.json`
(private runs, gitignored).

## 7. Real vs synthetic synthesis status

| Path | Status |
|---|---|
| `AUTOMATIC_TEMPLATE` | delivered across batches |
| `SESSION_ASSISTED` | delivered (batch-03 adds 3) |
| `SYNTHETIC_BACKEND` (stand-in CLI) | demonstrated end-to-end (Phase 2); labelled distinctly, never counted as a model result |
| `UNATTENDED_MODEL` via authorized Codex CLI | ATTEMPTED; blocked by exhausted ChatGPT quota, 0 candidates, resume ready |

`ModelBackend` stamps each proposal with its provenance: a stand-in CLI must
be declared `SYNTHETIC_BACKEND` (`--synthetic-backend`), so only a genuine
authorized provider earns `UNATTENDED_MODEL`. The authorized adapter
`scripts/zenodo_synthesis_codex_cli.py` turns the factory context into one
bounded, read-only `codex exec` call, rooted in an isolated empty workspace
(`--cd`) so the model cannot read repository gold programs or oracles, and
constrained by a JSON output schema.

### Real inference experiment (Production Phase 3)

Receipt: [`measurements/real-inference-experiment.json`](../experiments/zenodo_d3_factory/measurements/real-inference-experiment.json).

Ran on a previously unprocessed source (notebook 5859, fingeRNAt
`DETAILED-all-data.tsv`, 10369 interaction rows) with no prewritten recipe.
Context isolation was verified (no gold, no oracle). One real `codex exec`
call was made. Outcome: the requested `gpt-5-codex` model is not available
on a ChatGPT account, and a direct diagnostic with the account default model
(`gpt-6.2-sol`) returned **usage limit exhausted**. Inference was stopped
immediately, state preserved, budget reset. **0 UNATTENDED_MODEL candidates**
were produced; the lone template proposal from the run is `AUTOMATIC_TEMPLATE`.

### Exact resume command (after quota reset)

```bash
# Account default model (gpt-6.2-sol); the adapter defaults to it when no model is passed:
python scripts/zenodo_task_factory.py synthesize \
  --state data/raw/zenodo-task-factory-phase2 \
  --rights experiments/runs/real_inference/rights.json \
  --model-synthesis --execute-models --inference-budget 3 --model gpt-6.2-sol \
  --model-command "$(which python)" scripts/zenodo_synthesis_codex_cli.py "{prompt_file}" \
  --output experiments/runs/real_inference/proposals.json --id 5859

# Validate any UNATTENDED_MODEL proposals through two isolated Docker runs:
python scripts/zenodo_task_factory.py batch \
  --state data/raw/zenodo-task-factory-phase2 \
  --recipes experiments/runs/real_inference/proposals.json \
  --cached-only --attempts 2 --execution-seconds 30
```

The independent oracle and the two Docker executions still gate every
accepted candidate, so a model proposal cannot weaken a scientific result.
