# Zenodo scientific task factory — D3-Gym handoff

Audience: Mohamed Yebari (Simo), for open-model D3-Gym experiments.
Author: Mohamed Amine Hmidi. Branch: `feat/zenodo-d3gym-batch`.
Status date: 6 December 2026.

This document is the single authoritative entry point for reusing the Zenodo
scientific-task contribution. It tells you exactly what the corpus is, how to
retrieve it, how to reconstruct every task from Git alone, how to run the
existing evaluation and solver tooling, and what is cleared to run now versus
what is permission-blocked. It invents no new CLI commands: every command below
is either an existing script in this repository or part of your own
`feature/d3-gym-open-models` integration.

---

## 1. Project overview

### Research objective

Turn published scientific analyses (Zenodo-archived notebooks) into reproducible
benchmark tasks with independent numerical checks, then measure how well agents
(closed and open models) can solve them under a blinded protocol.

### What this contribution provides

A factory that, from a catalogued Zenodo notebook, produces a self-contained
D3-Gym-style task package: a task instruction, pinned input datasets, a gold
reference program, an independent high-precision oracle, a deterministic
evaluator validated with isolated controls, and a blinded-solver isolation
proof. The packages live under `experiments/zenodo_d3_factory/` (plus the three
earliest pilot tasks under `experiments/zenodo_d3_batch/`).

The packages are already in the `matched_tasks/task_*/` layout your open-model
workflow consumes (`task_instruction.txt`, `gold_program.py`, `benchmark/datasets/`).
This fills the gap your `OPEN_MODELS.md` notes as "conversion from raw Zenodo
notebooks to `matched_tasks/` is not implemented".

### Current scientific baseline (verified, not copied)

Regenerated from package evidence by `scripts/zenodo_factory_final.py` on the
author's machine (where the gitignored Stage G/H receipts are present); the
committed `reports/final-acceptance.json` is byte-identical to that fresh
regeneration (sha256 `893feb89…1cd170bb6`), so the ledger is genuine, not
hand-edited.

| Metric | Value |
|---|---|
| Candidates total | 120 |
| Unique after dedup | 117 |
| Duplicates (excluded) | 3 |
| **FINAL_ACCEPTED** | **112** |
| Evaluator-validated but withheld | 5 |
| Distinct notebooks (all / unique) | 36 / 36 |
| Reference-validated | 120 |
| Evaluator-validated (factory deterministic) | 120 |
| Independently solved (unique) | 112 |
| Isolation verified (all solved) | true |
| Evaluator kinds | 120 factory-deterministic; 1 also has an upstream D3-Gym model evaluator (`task_zenodo_4083`) |

### Validated vs duplicate vs withheld vs permission-pending

- **112 FINAL_ACCEPTED** — every acceptance gate earned with recorded evidence
  (provenance + rights, reference, evaluator controls, blinded solve, dedup).
- **3 DEDUPLICATED_DUPLICATE** — excluded from the unique count; retained as
  evidence. Not accepted.
- **5 EVALUATOR_VALIDATED (withheld)** — passed reference + evaluator but
  intentionally not pushed through the accepted queue; outside the accepted set.
- **14 PENDING_INSTITUTIONAL_PERMISSION** across the whole 120-candidate ledger
  (all model-synthesized): of these, **6 are accepted**, 3 are duplicates, 5 are
  withheld. The permission counts apply to the full ledger, not only to the 112.

Among the **112 accepted**: **106 `ELIGIBLE_PENDING_REVIEW`** and **6
`PENDING_INSTITUTIONAL_PERMISSION`** (the model-synthesized tasks). See §5.

---

## 2. Quick start for Simo

### 2.1 Retrieve my contribution

```bash
# From anywhere; use a fresh clone so your own checkout is untouched.
git clone https://github.com/hmidi-tech/scientific-notebook-agents.git
cd scientific-notebook-agents
git fetch origin
git checkout feat/zenodo-d3gym-batch
# Or pin the exact commit (see the final report / git log on the branch):
# git checkout <commit-hash-from-feat/zenodo-d3gym-batch>
```

### 2.2 Environment

Runtime is Python standard library only (per `AGENTS.md`); no extra install is
needed to run the factory tooling. Use Python 3.12.

```bash
# Existing ml26 Conda environment (what this contribution was validated in):
conda activate ml26            # Python 3.12.14

# Or a fresh venv with the dev extras (matches CI):
python -m venv .venv && source .venv/bin/activate
python -m pip install -e ".[dev,figures,notebooks]"
```

Pinned dependencies for isolated reference/evaluator/solver execution:

- Docker image: `python@sha256:1aaa65a85fda306ffb8b910824d4e93bdce61e212c7e87168123ea3073b41a1a`
  (run with `--network=none --read-only --cap-drop=ALL`, 128m, 1 cpu).
- D3-Gym upstream commit: `5c981359b0e1cde597e7f1142bb8ddc7ea0c3cdb`.

### 2.3 Discover the accepted tasks

```bash
# Authoritative accepted-task inventory (JSON + flat TSV index). This reads the
# committed ledger + committed packages only, so it fully reconstructs the 112
# accepted tasks from a fresh checkout with no experiments/runs/ present:
python -m scripts.zenodo_accepted_inventory
#   -> reports/zenodo-accepted-tasks.json   (rich per-task provenance)
#   -> reports/zenodo-accepted-tasks.tsv     (compact index for analysis)

# Which accepted tasks are fully reconstructable from Git, and which are
# cleared for model inference now vs permission-pending:
python -m scripts.zenodo_runnable_queue
#   -> reports/zenodo-runnable-queue.json
```

> Note on re-deriving acceptance from scratch. `scripts/zenodo_factory_final.py`
> re-aggregates the acceptance *gates* by reading the Stage G/H evidence
> **receipts** under `experiments/runs/`, which is gitignored. In a fresh clone
> without those receipts it will report `final_accepted: 0` — that is expected,
> not a regression. The committed `reports/final-acceptance.json` is the source
> of truth (it regenerated byte-identically on the author's machine where the
> receipts exist), and the inventory/runnable-queue tools read from it. To
> re-run the gate aggregation yourself, import the trusted receipts via the
> evidence manifest in §6 first.


### 2.4 Acquire the pinned D3-Gym implementation and apply your patch

Your own open-model integration owns this step (branch
`feature/d3-gym-open-models`). From that branch's instructions:

```bash
# On your branch, from the project root:
bash scripts/setup_d3_gym_integration.sh
# Checks out commit 5c98135..., applies patches/d3_gym/open_model_workflow.patch
# into a new ignored external/D3-Gym directory (refuses an existing destination).
```

My branch ships only `patches/d3_gym/codex_cli_workflow.patch` and its pinned
setup README. The open-model patch and `setup_d3_gym_integration.sh` are on your
branch; do not apply both patches to one checkout.

### 2.5 One-task smoke test (no model inference)

Verify a package reconstructs and the blinded agent workspace leaks no gold:

```bash
# Prepare-only (no --execute): builds the blinded workspace + isolation probe,
# then stops. Spends zero model quota.
python scripts/zenodo_factory_solver.py \
  --package experiments/zenodo_d3_factory/batch-15 \
  --output experiments/runs/smoke_stageH_batch15 \
  --task task_zenodo_18913_rich_e674d77f030150d4
# Expect: {"status": "PREPARED", "attempts": 0, "isolation_verified": true}
# The blinded solver_inputs/ dir contains ONLY task_instruction.txt and
# benchmark/datasets/ — no gold_program.py, oracle, reference or verification.
```

Local Docker/image availability check (never pulls, never runs):

```bash
python scripts/d3_smoke.py --solution <path/to/solution.py> --dry-run
```

### 2.6 A small authorized batch, and the full authorized corpus

Deterministic evaluator validation (Stage G, offline Docker, no model):

```bash
python scripts/scientific_task_pipeline.py evaluate \
  --package experiments/zenodo_d3_factory/batch-06 \
  --output experiments/runs/evaluator_stageG_batch-06
```

Blinded independent solve (Stage H, **spends model quota** — do this from your
own authenticated terminal, with explicit budget):

```bash
# One package, bounded budget, one attempt each:
python scripts/zenodo_factory_solver.py \
  --package experiments/zenodo_d3_factory/batch-06 \
  --output experiments/runs/solver_stageH_batch06 \
  --execute --budget 2 --max-attempts 1

# Resume: re-running the same command skips tasks already SOLVED in --output
# (state is written per task under the output directory); only unfinished tasks
# are attempted. Budget is a hard ceiling on new model calls.
```

For the full authorized corpus, iterate the packages you are cleared to run
(see §5 runnable queue) with the same command per package. For your open-model
runs, drive the patched D3-Gym `workflow/run_d3_creation_workflow.py` with your
`matched_tasks/` input directories exactly as in your `OPEN_MODELS.md`; point
`--input-dir` at a **copy** of the accepted packages' `matched_tasks/` folders
(Stage 1 writes previews into inputs), one copy per model.

### 2.7 Open-model endpoint without exposing keys

Per your `OPEN_MODELS.md`: set only the variable **names** in the launching
shell — `ANTHROPIC_AUTH_TOKEN`, `ANTHROPIC_BASE_URL`, `ANTHROPIC_MODEL` — and
pass the model with `--model` / `--filter-model`. Never put credentials in
commands, files, or logs. The Swiss AI synthesis backend (if you reuse it) reads
`SWISSAI_RESEARCH_API_KEY` from the environment only; it is never printed,
cached, logged or committed (`docs/SWISSAI_BACKEND.md`).

### 2.8 Interpreting results

A task is solved only with a SOLVED `solver-state.json`: the blinded solver's
program ran in the hardened Docker sandbox and its output matched the
independent oracle within tolerance. Use the inventory's fingerprints
(`oracle_fingerprint`, `semantic_fingerprint`) and the `training_permission_status`
to compare open-model results against the closed-model baseline on the same task
IDs. Distinguish a WRONG_ANSWER (model solved but incorrect) from an
infrastructure failure (NONZERO_EXIT, timeout, provider auth) — the solver
records the attempt category.

---

## 3. Task structure: two views

Each task has two distinct views. The D3-Gym solver harness enforces the
separation; the package layout alone does not.

### A. Agent-visible workspace (blinded)

The blinded solver (`export_solver` inside `scripts/zenodo_factory_solver.py`)
builds a workspace containing **only**:

- `task_instruction.txt`
- `benchmark/datasets/` (the projected input tables the task needs)

Gold program, oracle, reference, evaluator, curator prompts and prior solutions
are never copied in. Before every solve, sentinel decoys are planted outside the
workspace and the export is probed to confirm nothing leaked and no path
escapes. The smoke test in §2.5 exercises exactly this.

### B. Trusted evaluation / research workspace

The committed package additionally holds the trusted material a benchmark
operator needs:

- `gold_program.py` (reference implementation)
- `verification/<task_id>.json` (independent oracle expected output; the three
  pilot tasks instead carry `expected_rows`/`expected_values` inline in
  `candidates.json` with `oracles.py`)
- `evidence/<task_id>.json`, `candidates.json`, `licenses/`, `readiness.json`

You may read both views as a researcher. **The agent process must never read the
trusted view.** Do not mount a package directory that contains `gold_program.py`
directly into an agent workspace; always go through `export_solver` (or your
own equivalent blinded copy), which strips the trusted files.

### Output schema and evaluator interface

Every accepted task declares an output contract. For the reviewed-program
(rich-plan) tasks it is an explicit `output_schema` with `key` (group columns)
and `values` (metric names); e.g. the pilot `task_zenodo_18913_rich_...` uses
`key: [sample_name]`, `values: [mean_f12c_cyto]`. The factory-deterministic
templates derive their schema from the template and columns. The evaluator
(`FACTORY_DETERMINISTIC`, emitted by `scripts/zenodo_factory_evaluator.py`)
reads `pred_results/<output>.json`, parses it against the schema, and compares
to the verified gold output within a numerical tolerance, in the same hardened
Docker sandbox. Each evaluator was validated with 8 isolated controls.

---

## 4. Experimental protocol (closed-model baseline → open-model comparison)

The closed-model baseline: all 112 accepted tasks were independently solved on
the first attempt by a blinded Codex session (`gpt-6.2-sol`, medium reasoning,
individual subscription), isolation verified for all, output checked against the
independent oracle in Docker. Per-task receipts (tokens, seconds, isolation
proof) are recorded under the gitignored `experiments/runs/` and indexed in
`reports/zenodo-evidence-manifest.json`.

To obtain comparable open-model results, hold these fixed and vary only the
model:

- Same task IDs (from `reports/zenodo-accepted-tasks.tsv`).
- Same packaged datasets and `task_instruction.txt`.
- Same evaluators and numerical tolerances.
- Record model identity and full configuration (endpoint, model ID, reasoning).
- Explicit attempt budget (`--budget`, `--max-attempts`).
- Execution isolation (blinded workspace + hardened Docker, verified per task).
- Record trajectories and token/cost usage.
- Categorize failures; separate "solved but wrong" from infrastructure failures.

Then compute per-model success rate over the shared task IDs and compare to the
closed-model baseline.

---

## 5. Two queues: full inventory vs runnable subset

### Queue 1 — complete accepted inventory (technical acceptance)

`reports/zenodo-accepted-tasks.json` / `.tsv` — all **112** FINAL_ACCEPTED
tasks, each with task ID, notebook ID, batch, title, domain, repository URL,
commit, article DOI, notebook SHA-256, source cells, dataset filenames and
source checksums, license metadata, attribution, synthesis method, output
filename and schema, evaluator kind/controls/receipt, solver state/receipt,
isolation status, acceptance status and permission status.

### Queue 2 — runnable subset cleared for team + model execution

`reports/zenodo-runnable-queue.json`:

- **Runnable from Git: 112 / 112.** Every accepted task's agent-visible inputs
  and committed trusted artifacts are present and self-contained in the pushed
  packages; no gitignored local state is needed to reconstruct and run a task.
- **Reference + evaluator execution cleared: 112 / 112.**
- **Model inference cleared (`ELIGIBLE_PENDING_REVIEW`): 106 / 112.**
- **Model inference permission-pending: 6 / 112** — all model-synthesized:
  `task_zenodo_5859_model_405c08e2be`, `task_zenodo_22604_model_e0e6ccf2d5`,
  `task_zenodo_22642_model_192c0d5c94`, `task_zenodo_22642_model_af4ab3e6d9`,
  `task_zenodo_5862_model_b65e8b62e4`, `task_zenodo_18913_rich_e674d77f030150d4`.

Technical acceptance is not redistribution, external-inference, or
post-training permission. Per-artifact rights (code license, dataset usage,
internal sharing, dataset redistribution, external inference, publication,
training/post-training) are tracked separately. For the model-synthesized
tasks, `training_permission_status` stays `PENDING_INSTITUTIONAL_PERMISSION`
until the supervisor confirms; do not promote these fields to unblock a run.

### Excluded / pending, with resolution

| Set | Count | Reason | Action to resolve |
|---|---|---|---|
| Duplicates | 3 | Collapsed by three-level dedup (content / computation / semantics) | None; intentionally excluded |
| Withheld (evaluator-validated) | 5 | Passed reference + evaluator, not advanced to the accepted queue | Needs a blinded Stage H solve + review before acceptance |
| Model-inference pending (accepted) | 6 | Recipe produced by a model (`UNATTENDED_MODEL`); post-training/inference rights unconfirmed | Supervisor confirmation of institutional permission |
| Data-rights blocked (not in ledger) | — | Third-party reference tables the source repo cannot relicense (de Leva / Dempster–Winter, etc.) | Separate rights clearance; see `docs/DATA_PROVENANCE.md` and batch READMEs |

---

## 6. Trusted evaluation evidence (restricted transfer)

The Stage G evaluator-control receipts and Stage H blinded-solver receipts
(workspaces, trajectories, isolation proofs) substantiate acceptance but are
**not committed**: `experiments/runs/` is gitignored and the solver run
directories hold tens of thousands of files. They are trusted research
evidence, not agent-visible.

`reports/zenodo-evidence-manifest.json` records, for every accepted task, the
exact receipt path, size and SHA-256 (224 receipts: 112 evaluator + 112 solver,
across 28 run roots). All receipts are present on the author's machine. To
obtain them:

1. Request the transfer through an approved institutional sharing mechanism
   (not GitHub, not an external service).
2. Restore the paths under `experiments/runs/` as listed in the manifest.
3. Verify each SHA-256 against the manifest before use.

Regenerate the manifest any time with `python -m scripts.zenodo_evidence_manifest`.

No such transfer has been performed by this consolidation session; the manifest
only records what exists locally and how to verify it after an authorized
transfer.

---

## 7. Known limitations

- Only **one** accepted task (`task_zenodo_4083`) additionally has an upstream
  D3-Gym model-generated evaluator; the other 111 use the factory-deterministic
  evaluator. The pinned D3-Gym model workflow (Stage G) for the rest is
  `NOT_RUN` (needs the upstream clone + model quota).
- Factory-deterministic evaluators were validated with **8 isolated controls**
  each, per the current ledger.
- Rich-plan (reviewed-program) generation has **one** successful accepted pilot
  (`task_zenodo_18913_rich_...`). It required **human scientific review**: one
  of two proposed plans was rejected, and the surviving plan's reference was
  cross-checked with pandas against the original notebook equations. This is a
  successful hybrid path on one real task, **not** proof of unattended mass
  production.
- The rich-plan DSL supports only a subset of scientific computations (grouped
  reductions over filtered, arithmetically transformed columns).
- Fully automated mass production is **not** demonstrated. The deterministic
  AST-to-recipe generator binds 0 proposals on the examined real corpus; its
  demonstration used a synthetic driver notebook over genuine data and is
  labelled `GENERATOR_DEMONSTRATION`, never accepted.
- Deduplication reflects the implemented three-level checks, not a guarantee of
  complete semantic uniqueness.
- Post-training / external-inference permissions for model-synthesized tasks are
  unresolved.

---

## 8. Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| "Choose a private state directory" | Solver/pipeline `--output` outside the worktree | Point `--output` under `experiments/runs/` (gitignored) inside the checkout |
| Missing input files | Package not fully checked out, or wrong path | Re-run `python -m scripts.zenodo_runnable_queue`; it names the exact missing file; re-checkout the branch |
| Invalid environment | Not on Python 3.12 / ml26 | `conda activate ml26` or create the venv in §2.2 |
| Missing evaluator | Evaluator receipt lives under gitignored `experiments/runs/` | Re-run Stage G with `scientific_task_pipeline.py evaluate`, or import receipts via the evidence manifest (§6) |
| Output schema mismatch | Prediction JSON does not match `output_schema` | Check `key`/`values` in the inventory record; the evaluator reports the mismatch |
| Provider authentication failure | Endpoint env vars unset or wrong | Set `ANTHROPIC_AUTH_TOKEN` / `ANTHROPIC_BASE_URL` / `ANTHROPIC_MODEL` names only; keep secrets out of logs |
| Unsupported task format | Driving D3-Gym with a non-`matched_tasks/` input | Use the committed `matched_tasks/task_*/` packages (copy per model) |
| Permission-blocked task | `training_permission_status != ELIGIBLE_PENDING_REVIEW` | Keep it out of model runs until the supervisor confirms; see §5 |
| Interrupted run | Partial Stage H output | Re-run the same solver command; SOLVED tasks are skipped, `--budget` caps new calls |

---

## 9. Reproducibility and provenance

For the 112 accepted tasks the committed packages preserve: original source
identity (notebook URL, commit, SHA-256, DOI), data identity and attribution
(dataset filenames, source checksums, license notices), task construction
(recipe, cells), reference correctness (gold program + verification oracle),
evaluator validation (kind + controls + receipt path), independent solvability
(solver state + isolation proof path), and the final acceptance ledger.

Synthesis labels are preserved and never retrofitted: `AUTOMATIC_TEMPLATE` (2),
`SESSION_ASSISTED` (9), `TEMPLATE_OR_SESSION` (14), `CURATOR_REVIEWED` (81),
`UNATTENDED_MODEL` (6, including the rich-plan pilot). Synthetic demonstrations
are labelled and excluded from the accepted corpus. For the rich-plan pilot, the
model proposal, the rejected-plan reason, the independent scientific
verification and the corrected successful reference are preserved under
`experiments/runs/rich_plan_pilot_v2/` (local; see §6 for transfer).

---

## 10. Code consolidation notes (what changed on this branch)

- `scripts/zenodo_rich_plans.py` — archived **V1** rich-plan path, kept for
  reproducibility; not the supported entry point.
- `scripts/zenodo_rich_plans_v2.py` — supported **V2** rich-plan path. It adds an
  explicit no-plan `reason`, preserves raw model responses, and now emits each
  reviewed-program recipe with an `output_schema` derived from the compiled plan
  (so the manual schema repair the first pilot needed is no longer required).
- `scripts/zenodo_factory_recipes.py` — `supported_recipe` accepts a well-formed
  `reviewed_program` recipe (preflight fix), and `apply_projection` routes
  non-CSV inputs through the generalized adapters while keeping the CSV path
  byte-identical.
- `scripts/zenodo_factory_adapters.py`, `zenodo_factory_generator.py`,
  `zenodo_generator_demo.py` — generalized input adapters and the automatic
  recipe generator (with an honest 0-binding corpus finding).
- Lint: the two rich-plan modules are formatted and B023-clean; their verbatim
  prompt/template string literals are exempt from line-length only (they are
  part of the content-addressed synthesis cache key and the emitted reference
  program, so they must not be wrapped).
- New reusable reporting tools: `scripts/zenodo_accepted_inventory.py`,
  `scripts/zenodo_runnable_queue.py`, `scripts/zenodo_evidence_manifest.py`.

Future work (documented, not implemented here): a pinned D3-Gym model evaluator
for the non-4083 tasks; broader rich-plan DSL coverage; an unattended
mass-production demonstration; institutional permission resolution for
model-synthesized tasks.
