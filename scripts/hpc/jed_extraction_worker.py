#!/usr/bin/env python3
"""Jed (Slurm) distributed source-grounded extraction/preparation worker.

One worker processes a **distinct static shard** of notebook ids with the
offline source-grounded route (``scripts.zenodo_source_grounded``), runs the
local factory Docker reference, and writes an **isolated result manifest**. A
worker never modifies shared acceptance state; only the central aggregator
(:mod:`scripts.hpc.aggregate_manifests`) reads these manifests and updates
acceptance. This keeps many Slurm array tasks from racing on one ledger.

Design constraints (mission "Resource integration"):

* Static sharding: the full authorized id list is partitioned deterministically
  by ``--shard-index`` / ``--shard-count`` so two workers never share an id.
* Isolated output: each worker writes
  ``<run>/manifests/shard_<index>_of_<count>.json`` and its own factory state
  mirror under ``<run>/shards/<index>/`` (symlinked caches, fresh ``tasks/``).
* No external inference, no remote submission from inside the worker: the
  source-grounded route is fully offline. The worker refuses to run if a
  Swiss AI / Codex credential is visible, so a GPU/CPU batch job cannot
  accidentally bill an external provider.
* Explicit resource limits are enforced by the Slurm submission script
  (:mod:`scripts.hpc.submit_jed`); this worker additionally caps its own
  Docker execution seconds.

Run locally (one shard) exactly as Slurm would:

    python -m scripts.hpc.jed_extraction_worker \\
        --run experiments/runs/jed_pilot --ids 11264 18923 \\
        --shard-index 0 --shard-count 1 \\
        --rights experiments/runs/automated_mass_production_v2/rights_v2.json
"""

from __future__ import annotations

import argparse
import json
import os
import socket
import time
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[2]
PHASE2 = ROOT / "data/raw/zenodo-task-factory-phase2"
_FORBIDDEN_CREDENTIALS = (
    "SWISSAI_RESEARCH_API_KEY",
    "SWISSAI_BASE_URL",
    "OPENAI_API_KEY",
    "CODEX_API_KEY",
    "ANTHROPIC_API_KEY",
)


def _shard(ids: list[int], index: int, count: int) -> list[int]:
    if not 0 <= index < count:
        raise SystemExit("--shard-index must be in [0, --shard-count)")
    return [nid for position, nid in enumerate(sorted(set(ids))) if position % count == index]


def _refuse_external_credentials() -> None:
    present = [name for name in _FORBIDDEN_CREDENTIALS if os.environ.get(name)]
    if present:
        raise SystemExit(
            "Refusing to run: external-inference credentials are visible "
            f"({', '.join(present)}). The Jed extraction worker is offline-only; "
            "unset them in the batch environment."
        )


def _mirror_state(shard_dir: Path, ids: list[int]) -> Path:
    state = shard_dir / "state"
    (state / "sources").mkdir(parents=True, exist_ok=True)
    for name in ("inputs", "notebooks", "licenses", "license-receipts"):
        link = state / name
        if not link.exists():
            link.symlink_to(PHASE2 / name)
    for nid in ids:
        src = PHASE2 / "sources" / f"{nid}.json"
        if src.exists():
            (state / "sources" / src.name).write_bytes(src.read_bytes())
    return state


def run_worker(args) -> dict:
    _refuse_external_credentials()
    from scripts import zenodo_source_grounded as seeded
    from scripts import zenodo_task_factory as factory

    ids = _shard(args.ids, args.shard_index, args.shard_count)
    shard_dir = args.run / "shards" / str(args.shard_index)
    shard_dir.mkdir(parents=True, exist_ok=True)
    started = time.time()

    # 1. Offline source-grounded generation (+ independent oracle cross-check).
    gen_args = SimpleNamespace(run=shard_dir, rights=[Path(p) for p in args.rights], id=ids)
    seeded.generate(gen_args)
    gen_report = json.loads((shard_dir / "generate-report.json").read_text())
    recipes = json.loads((shard_dir / "recipes.json").read_text())

    # 2. Local factory Docker reference in an isolated, per-shard state mirror.
    reference_states: dict[str, str] = {}
    if recipes:
        state = _mirror_state(shard_dir, ids)
        batch_args = SimpleNamespace(
            state=state,
            recipes=shard_dir / "recipes.json",
            id=ids,
            cached_only=True,
            execution_workers=args.execution_workers,
            execution_seconds=args.execution_seconds,
            attempts=2,
            retry_failed=False,
            auto_repair=False,
        )
        factory.process_batch(factory.private_root(state), batch_args)
        for state_file in sorted((state / "tasks").glob("*/state.json")):
            record = json.loads(state_file.read_text())
            reference_states[record["task_id"]] = record["state"]

    manifest = {
        "worker": {
            "host": socket.gethostname(),
            "slurm_job_id": os.environ.get("SLURM_JOB_ID"),
            "slurm_array_task_id": os.environ.get("SLURM_ARRAY_TASK_ID"),
            "shard_index": args.shard_index,
            "shard_count": args.shard_count,
        },
        "ids": ids,
        "generated": gen_report.get("seeds", []),
        "errors": gen_report.get("errors", []),
        "cross_checked": gen_report.get("cross_checked", []),
        "reference_states": reference_states,
        "reference_validated": sorted(
            tid for tid, st in reference_states.items() if st == "REFERENCE_VALIDATED"
        ),
        "elapsed_seconds": round(time.time() - started, 3),
        "schema": "jed-extraction-manifest-v1",
    }
    out = args.run / "manifests" / f"shard_{args.shard_index}_of_{args.shard_count}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix(".tmp")
    tmp.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, out)
    print(
        json.dumps(
            {
                "manifest": out.relative_to(ROOT).as_posix(),
                **manifest["worker"],
                "reference_validated": len(manifest["reference_validated"]),
            }
        )
    )
    return manifest


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--run",
        type=Path,
        required=True,
        help="Shared campaign run directory (manifests collect here)",
    )
    p.add_argument(
        "--ids",
        type=int,
        nargs="+",
        required=True,
        help="Full authorized id list (the worker takes its static shard)",
    )
    p.add_argument("--shard-index", type=int, required=True)
    p.add_argument("--shard-count", type=int, required=True)
    p.add_argument(
        "--rights",
        type=Path,
        nargs="+",
        default=[ROOT / "experiments/runs/automated_mass_production_v2/rights_v2.json"],
    )
    p.add_argument("--execution-workers", type=int, default=1, choices=range(1, 5), metavar="1-4")
    p.add_argument(
        "--execution-seconds", type=int, default=30, choices=range(1, 61), metavar="1-60"
    )
    args = p.parse_args(argv)
    args.run = args.run.resolve()
    runs = (ROOT / "experiments/runs").resolve()
    local = (ROOT / ".local").resolve()
    if runs not in args.run.parents and local not in args.run.parents:
        raise SystemExit("--run must be under experiments/runs/ or .local/")
    run_worker(args)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
