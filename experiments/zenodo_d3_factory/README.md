# Zenodo task factory

[Batch 01](batch-01/matched_tasks/) contains ten new D3-Gym matched tasks
from eight notebooks. Each reference ran twice in network-disabled Docker
and passed its independent oracle. The [production receipt](production.json)
records the denominators, failures, timings and bounds. The prior
[three-task pilot](../zenodo_d3_batch/README.md) is kept with its original
candidate IDs and evidence.

The factory uses the selection, dependency identification and standalone
adaptation sequence in AutoSDT at
`744a3c70a49c6e53effae65a93d2a7ad9ce923ba`. Its implementation is original.
It does not invoke AutoSDT's API pipeline or Conda installer.
[AutoSDT source](https://github.com/OSU-NLP-Group/AutoSDT)

## Resume or extend

```bash
python scripts/zenodo_task_factory.py status
python scripts/zenodo_task_factory.py acquire --limit 12 --download-workers 6
python scripts/zenodo_task_factory.py batch --cached-only \
  --recipes experiments/zenodo_d3_factory/recipes.json \
  --retry-failed --attempts 2 --execution-workers 2 --execution-seconds 20
python scripts/zenodo_task_factory.py export \
  --output experiments/runs/zenodo_factory_export_02
```

State is stored under ignored `data/raw/zenodo-task-factory/` by default.
Use `--state` for independent runs and `--id` to select source notebook IDs.
`rank` validates and writes the full queue. `acquire` downloads pinned
files, caches by hash, and writes a second queue ranked by AST evidence.
`--recovered experiments/track_b_recovery_estimate/sample.json` accepts
Omar's recovery format. `--reprocess` includes previously released IDs when
rebuilding from a new state directory. The regular resume reuses passing
references and hash-checks downloaded notebooks.

The file-based recipe interface takes source cell indices, reviewed input
rights, and checksums. Tabular templates cover grouped summaries and
paired-error metrics. More involved adaptations use a reviewed program,
instruction and independently frozen oracle. The production oracles use
separate NumPy, SciPy, pandas or scikit-learn calculations. Those libraries
are used for oracle authoring in the existing environment. Reference
containers use the Python standard library. Static AST findings mark
potential computations and dependencies. A reviewer still confirms the
scientific interpretation, data rights and oracle. Zero external synthesis
calls were used in this batch.

## Simo's existing creation backend

Use a fresh private creator directory, a patched D3-Gym workflow at
`5c981359b0e1cde597e7f1142bb8ddc7ea0c3cdb`, and the provider configuration
already approved for Simo. The [pilot handoff](../zenodo_d3_batch/README.md#run-one-candidate-using-simos-existing-backend)
contains the exact local checkout instructions for Simo's patch. Replace
the task and model as required. Commands assume the environment variable
`D3_WORKFLOW` points to the patched `workflow/` directory.

```bash
set -euo pipefail
ROOT="$(pwd -P)"
PACKAGE="$ROOT/experiments/zenodo_d3_factory/batch-01"
TASK=task_zenodo_22663_flight
MODEL_ID=qwen3.7-plus
RUN="$ROOT/experiments/runs/factory_${TASK}_$(date -u +%Y%m%dT%H%M%S%NZ)"
OUT="$RUN/creation"
umask 077
mkdir -p "$RUN/matched_tasks"
cp -a "$PACKAGE/matched_tasks/$TASK" "$RUN/matched_tasks/"
cd "$D3_WORKFLOW"

python run_d3_creation_workflow.py --start-from 1 --stop-at 1 \
  --input-dir "$RUN/matched_tasks" --output-dir "$OUT" \
  --filter-backend claude_cli --filter-model "$MODEL_ID" --filter-workers 1

python "$ROOT/scripts/zenodo_task_factory.py" reference --package "$PACKAGE" \
  --task "$TASK" --filtered "$OUT/step1_filtered" --output "$RUN/reference"

python run_d3_creation_workflow.py --start-from 3 --stop-at 3 \
  --input-dir "$RUN/reference/step2_executed" --output-dir "$OUT" \
  --judge-engine "claude_cli:$MODEL_ID" --judge-workers 1
python - "$OUT/step3_validated/logs/${TASK}_judge.json" <<'PY'
import json
import sys

with open(sys.argv[1], encoding="utf-8") as stream:
    receipt = json.load(stream)
if receipt["valid"] is not True or json.loads(receipt["raw_response"])["valid"] is not True:
    raise SystemExit("Stage 3 did not produce an accepted boolean verdict")
PY

python run_d3_creation_workflow.py --start-from 4 --stop-at 4 \
  --input-dir "$OUT/step3_validated" --output-dir "$OUT" \
  --eval-engine "claude_cli:$MODEL_ID" --eval-workers 1
test -s "$OUT/step4_final/$TASK/eval_script.py"

# Run after inspecting the generated evaluator.
python "$ROOT/scripts/validate_zenodo_d3_batch_evaluator.py" --package "$PACKAGE" \
  --task "$TASK" --reference "$RUN/reference" \
  --evaluator "$OUT/step4_final/$TASK/eval_script.py" --run "$RUN/controls"
```

On a machine with the factory state, `creation-plan --task <id> --backend
claude_cli --model <id> --inference-budget 4 --output <private-run>`
prepares the same four invocations as an argument-list receipt. It makes
zero model calls. Use `--backend codex_cli` for the existing private Codex
configuration and its alternative upstream patch.

The export and the entire repository are for curators. Start a blinded
solver in a separate filesystem and tool boundary with just the task
instruction, permitted dataset and reviewed previews. Keep reference code,
the verification folder, outputs, original notebooks and evaluation logs
outside that boundary. Disable solver network and reference-bearing
connectors. [Project isolation protocol](../../docs/ISOLATION_PROTOCOL.md)
