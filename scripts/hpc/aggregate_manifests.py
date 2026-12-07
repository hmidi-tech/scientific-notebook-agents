#!/usr/bin/env python3
"""Central aggregator for Jed/Kuma worker manifests.

Workers write isolated, append-only result manifests; this aggregator is the
**only** component that reads them together and proposes an acceptance update.
It is deliberately conservative:

* It never runs a model, a Docker container or a remote job; it only reads the
  manifests the workers already produced.
* It reconciles the per-shard isolated results into a single campaign summary
  and reports which task ids are REFERENCE_VALIDATED across all shards, which
  had cross-check or reference failures, and which notebook ids overlapped
  between shards (a sharding bug — flagged, never silently merged).
* It does **not** mutate the committed acceptance ledger. A task is accepted
  only after operator-gated Stage G/H evidence; the aggregator emits a
  ``proposed-acceptance.json`` for review, keeping the 112-task committed ledger
  unchanged. This preserves the "only the central aggregator modifies acceptance
  state, and only under review" contract.

    python -m scripts.hpc.aggregate_manifests --run experiments/runs/jed_pilot
"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def aggregate(run: Path) -> dict:
    manifests_dir = run / "manifests"
    manifests = []
    for path in sorted(manifests_dir.glob("*.json")):
        try:
            manifests.append((path, json.loads(path.read_text())))
        except (OSError, ValueError) as exc:
            manifests.append((path, {"_error": str(exc)}))

    all_ids: Counter[int] = Counter()
    validated: dict[str, str] = {}
    failed: dict[str, str] = {}
    errors: list = []
    inference = []
    for path, manifest in manifests:
        if "_error" in manifest:
            errors.append([path.name, manifest["_error"]])
            continue
        if manifest.get("schema") not in {
            "jed-extraction-manifest-v1",
            "kuma-inference-manifest-v1",
        }:
            errors.append([path.name, "unknown manifest schema"])
            continue
        for nid in manifest.get("ids", []):
            all_ids[nid] += 1
        for tid in manifest.get("reference_validated", []):
            validated[tid] = path.name
        for tid, state in manifest.get("reference_states", {}).items():
            if state != "REFERENCE_VALIDATED":
                failed[tid] = state
        errors.extend(manifest.get("errors", []))
        if manifest.get("schema") == "kuma-inference-manifest-v1":
            inference.append(
                {
                    "manifest": path.name,
                    "model": manifest.get("model"),
                    "provider": manifest.get("provider"),
                    "requests": manifest.get("requests"),
                    "tokens": manifest.get("tokens"),
                }
            )

    overlaps = sorted(nid for nid, count in all_ids.items() if count > 1)
    summary = {
        "manifests": len(manifests),
        "distinct_notebook_ids": len(all_ids),
        "reference_validated": sorted(validated),
        "reference_failed": failed,
        "shard_id_overlaps": overlaps,
        "errors": errors,
        "inference_accounting": inference,
        "committed_ledger_modified": False,
        "note": (
            "Aggregator is read-only over worker manifests. REFERENCE_VALIDATED "
            "tasks are proposed for acceptance; the committed ledger is unchanged "
            "until operator-gated Stage G/H evidence is attached."
        ),
    }
    return summary


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--run", type=Path, required=True)
    p.add_argument("--output", type=Path)
    args = p.parse_args(argv)
    run = args.run.resolve()
    summary = aggregate(run)
    out = args.output or (run / "proposed-acceptance.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
