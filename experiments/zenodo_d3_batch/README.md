# Zenodo candidates for D3-Gym creation

The three candidate directories under [matched_tasks](matched_tasks/) contain
curator inputs for Simo. The [candidate manifest](candidates.json) records
commit and blob identities, data and code rights, attribution, transformations,
and SHA-256 and byte counts for every packaged file. The
[readiness manifest](readiness.json) links the per-stage evidence and review
decisions.

| Notebook | Task | Independent checks per Docker run | Maximum absolute error |
|---|---|---:|---:|
| 18879, Omar recovery study | Daily area-normalized solar production and per-building min–max scaling | 42 values in 21 rows | 3.33 × 10⁻¹⁶ |
| 4083, Zenodo catalog | Ten-fold macro ROC AUC, average precision, means and standard errors for archived diblock phase predictions | 24 values in 12 rows | 1.11 × 10⁻¹⁶ |
| 74, Zenodo catalog | Historical slide, section and spot cost estimates for three spatial transcriptomics methods | 9 values in 3 rows | 0 |

Each reference succeeded twice and reproduced identical output bytes. Each
oracle rejected a deliberately altered value. The 18879 normalized rows
match both archived hashes from Omar's repair. The 4083 mean ROC AUC and
average precision are 0.7920219076 and 0.4699768845, which round to the
archived display values 0.79 and 0.47. The cost comparison uses the pinned
workbook's historical inputs and cached chart values.

The [real Codex creation run](evidence/4083-codex-creation.json) for 4083
used four ChatGPT CLI invocations. Filter acceptance was recovered from the
first call's recorded output after identifying three pre-turn startup warnings
that the existing transport had classified as errors. The pinned filter
accepted the task, the isolated reference passed, and the Judge recorded
a positive plausibility verdict. The original generated evaluator passed
seven of eight expanded Docker controls. The reviewed version uses the
declared absolute and relative tolerances and passed all eight. The
checksums of both versions and the list of controls are recorded in the
[comparison](evidence/4083-evaluator-comparison.json).

The catalog review verified four pinned sources. Notebook 9251 runs on a
parameter grid and notebook 22508 is a data-package landing page. Both
remain source records. The three historical 22652 fixture files were
restored by matching their hashes against its archived Stage 1 receipt.
The 6959 inputs remain excluded pending a reuse-rights decision.
[Catalog review](catalog-review.json)

## Reproduce the local evidence

From the repository root, using the cached Python 3.12.14 image identified in
the reference receipts:

```bash
ROOT="$(pwd -P)"
PINNED_D3="$(realpath ../project2ML/external/D3-Gym-codex)"
STAMP="$(date -u +%Y%m%dT%H%M%S%NZ)"

for id in 18879 4083 74; do
  python scripts/zenodo_d3_batch.py reference \
    --task "task_zenodo_$id" --run "experiments/runs/ref_${id}_$STAMP"
done

SNA_ZENODO_PINNED_UPSTREAM="$PINNED_D3" \
  python -m pytest -q tests/test_zenodo_d3_batch.py
```

The reference runner uses a read-only bind containing the reviewed task
files, a read-only container root, a tmpfs for the result, disabled
networking, resource limits and a non-root user. It uses a cached image
with pulling disabled. It checks structure, numerical values and rerun
hashes before emitting the two output copies expected by D3-Gym.

The data already ship with the candidates. To verify and reconstruct them
from the sources in a fresh acquisition directory, run the following public
download commands. They make bounded requests and write the original
notebooks only under ignored `data/raw/`.

```bash
python scripts/acquire_zenodo_d3_sources.py
for id in 18879 4083 74; do
  python scripts/acquire_zenodo_d3_sources.py --notebook "$id" --attempt "review$STAMP" --inputs
done
```

## Run one candidate using Simo's existing backend

Use a fresh private curator run for each model and task. The commands below
use the open-model patch at Simo's reviewed branch commit
`e8b8580e9212b3c06f95df2ac59a709232db92c0`. They build a workflow-only
copy from an existing Git object store. Set `PINNED_D3` to your local
D3-Gym clone if it differs from the path above. Simo's
`scripts/setup_d3_gym_integration.sh --source` provides the full checkout
alternative on his branch. The two patches target the same upstream pin and
are alternatives.

```bash
umask 077
PIN=5c981359b0e1cde597e7f1142bb8ddc7ea0c3cdb
SIMO=e8b8580e9212b3c06f95df2ac59a709232db92c0
TASK=task_zenodo_4083
MODEL_ID=qwen3.7-plus
RUN="$ROOT/experiments/runs/${TASK}_simo_$STAMP"
D3="$RUN/d3"
OUT="$RUN/creation"

mkdir -p "$RUN"
mkdir "$D3"
git -C "$PINNED_D3" archive "$PIN" workflow | tar -xf - -C "$D3"
git -C "$ROOT" show "$SIMO:patches/d3_gym/open_model_workflow.patch" \
  | (cd "$D3" && GIT_CEILING_DIRECTORIES="$RUN" git apply -)
python "$ROOT/scripts/zenodo_d3_batch.py" prepare --task "$TASK" --run "$RUN/input"
```

The next block assumes Simo has an authorized noninteractive Claude Code
provider configuration and an approved creator execution environment.
Use the provider's supported model ID. On the creation side only, the
filter can inspect the reviewed task and write previews. Keep provider
credentials out of command arguments and logs. Simo's configuration uses
the environment variable names `ANTHROPIC_AUTH_TOKEN`,
`ANTHROPIC_BASE_URL` and `ANTHROPIC_MODEL`.

```bash
set -e
cd "$D3/workflow"

# Stage 1 — filter and preview.
python run_d3_creation_workflow.py --start-from 1 --stop-at 1 \
  --input-dir "$RUN/input/matched_tasks" --output-dir "$OUT" \
  --filter-backend claude_cli --filter-model "$MODEL_ID" --filter-workers 1

# Stage 2 — only after a consistent accepted verdict and matching input hashes.
python "$ROOT/scripts/zenodo_d3_batch.py" reference --task "$TASK" \
  --filtered "$OUT/step1_filtered" --run "$RUN/reference"

# Stage 3 — Judge.
python run_d3_creation_workflow.py --start-from 3 --stop-at 3 \
  --input-dir "$RUN/reference/step2_executed" --output-dir "$OUT" \
  --judge-engine "claude_cli:$MODEL_ID" --judge-workers 1

python - "$OUT/step3_validated/logs/${TASK}_judge.json" <<'PY'
import json
import sys

with open(sys.argv[1], encoding="utf-8") as stream:
    receipt = json.load(stream)
decision = json.loads(receipt["raw_response"])
if decision.get("valid") is not True or receipt.get("valid") is not True:
    raise SystemExit("Stage 3 did not record a boolean acceptance")
PY

# Stage 4 — evaluator planner and coder.
python run_d3_creation_workflow.py --start-from 4 --stop-at 4 \
  --input-dir "$OUT/step3_validated" --output-dir "$OUT" \
  --eval-engine "claude_cli:$MODEL_ID" --eval-workers 1
test -s "$OUT/step4_final/$TASK/eval_script.py"
```

Stage 2 runs the reviewed `gold_program.py` from the task directory and
checks the single JSON output under `pred_results/`. It puts identical
bytes under `benchmark/eval_programs/gold_results/` for generation and
supplies deterministic raw-data previews over the verified input bytes.
The upstream Conda executor can install packages on the host, so these
commands use the Docker runner for Stage 2. Stage 3 receives the instruction,
previews and result. Stage 4 adds the gold result and uses a planner and
coder. Judge and generation results require artifact checks in addition
to their process exit codes.

For the existing Codex creation driver, use the local
[`codex_cli_workflow.patch`](../../patches/d3_gym/codex_cli_workflow.patch)
in a separate fresh workflow copy. Use `--filter-backend codex_cli`
without `--filter-model`, `--judge-engine codex_cli`, and
`--eval-engine codex_cli` with the approved dedicated Codex configuration.
The automated test exercises both patches on 4083 with synthetic CLI
responses. A generated evaluator requires static review and offline
positive and negative controls before release. Use the independently
computed result as a positive control. Test an altered numerical value,
malformed JSON and an absent prediction as negative controls under the
same isolated evaluator boundary.

```bash
python "$ROOT/scripts/validate_zenodo_d3_batch_evaluator.py" \
  --task "$TASK" --reference "$RUN/reference" \
  --evaluator "$OUT/step4_final/$TASK/eval_script.py" --run "$RUN/evaluator-controls"
```

The command also checks values immediately inside and outside the declared
tolerance, duplicate JSON keys and wrong row order. The real 4083 outputs and
both evaluator versions are retained in the ignored local curator run named
in the creation receipt.

## Data, sources and permissions

- 18879 ships unmodified Building Data Genome Project 2 v1.0 CSVs under
  CC BY 4.0. The notebook repository's MIT notice concerns the code. The
  recovery preserves the seven-day, three-building scope and reuses Omar's
  Python and independent rational oracle. [Dataset release](https://zenodo.org/records/3887306)
- 4083 packages only the pinned test labels and authors' numeric model
  scores from the monomers-only representation. It preserves row pairing
  and all ten archived folds. CC BY 4.0 covers the upstream phase-label
  database. The scores are numerical results distributed with the authors'
  MIT-licensed reproducibility repository. This review relied on that
  distribution and numerical reuse with attribution. [BCDB dataset rights](https://github.com/olsenlabmit/BCDB#rights) · [Authors' repository](https://github.com/coleygroup/polymer-chemprop-data)
- 74 packages only the tabular inputs needed for the historical cost
  comparison. The workbook blob matches the article-linked `v2.1` tag.
  The publication-linked source data were reviewed under CC BY 4.0.
  The pinned MIT code notice is separate. [Data availability and article](https://www.nature.com/articles/s41467-023-37111-w)
- Keep the source and attribution manifest with the curator distribution.
  Give a blinded solver only the instruction, reviewed data and reviewed
  previews in a separate, fresh filesystem and tool boundary. Keep the
  repository itself, original notebooks, reference code, outputs,
  evaluators and private logs outside that boundary. Disable solver
  egress and GitNexus, Hugging Face and other connector access. See the
  [isolation protocol](../../docs/ISOLATION_PROTOCOL.md).

The automated follow-up delivers ten additional reference-validated
candidates under the [Zenodo task factory](../zenodo_d3_factory/README.md).
This pilot's three candidate IDs and receipts are retained.
