"""Bounded acquisition of pinned input data for mass-production candidates.

Downloads the publicly pinned raw-GitHub inputs declared by a set of candidates
into the mass-production factory state's ``inputs/`` cache, keyed by SHA-256.
Reuses any already-cached blob. Enforces a per-file cap and a cumulative budget,
and records a per-file outcome so an unavailable or oversized file is flagged
individually and never stops the rest. No notebook execution, no secrets.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from scripts import zenodo_task_factory as factory

ROOT = Path(__file__).resolve().parent.parent
PER_FILE_CAP = 4_000_000  # matches factory.LIMIT
DEFAULT_TOTAL_CAP = 30_000_000


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def acquire(candidates_path: Path, state_root: Path, total_cap: int) -> dict:
    inputs_dir = state_root / "inputs"
    inputs_dir.mkdir(parents=True, exist_ok=True)
    candidates = [json.loads(line) for line in candidates_path.open()]

    seen: dict[str, dict] = {}
    for cand in candidates:
        for item in cand.get("inputs", []):
            url = item.get("pinned_url")
            if url:
                seen.setdefault(url, item)

    downloaded = 0
    results = []
    for url, item in sorted(seen.items()):
        known_sha = item.get("sha256")
        if known_sha and (inputs_dir / known_sha).exists():
            results.append({"url": url, "state": "ALREADY_CACHED", "sha256": known_sha})
            continue
        if downloaded >= total_cap:
            results.append({"url": url, "state": "SKIPPED_BUDGET"})
            continue
        try:
            data = factory.fetch_retry(url, PER_FILE_CAP)
        except Exception as exc:  # noqa: BLE001
            # Any fetch failure (404, host error, timeout, budget) is recorded
            # as a per-file flag so the rest of the batch keeps going.
            results.append(
                {"url": url, "state": "FETCH_FAILED", "reason": f"{type(exc).__name__}: {exc}"}
            )
            continue
        if len(data) >= PER_FILE_CAP:
            results.append({"url": url, "state": "OVERSIZED", "bytes": len(data)})
            continue
        digest = sha256(data)
        (inputs_dir / digest).write_bytes(data)
        downloaded += len(data)
        results.append(
            {"url": url, "state": "DOWNLOADED", "sha256": digest, "bytes": len(data)}
        )

    summary = {
        "state_root": str(state_root),
        "urls": len(seen),
        "downloaded_bytes": downloaded,
        "counts": {},
        "results": results,
    }
    for record in results:
        summary["counts"][record["state"]] = summary["counts"].get(record["state"], 0) + 1
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidates", type=Path, required=True)
    parser.add_argument("--state", type=Path, required=True)
    parser.add_argument("--total-cap", type=int, default=DEFAULT_TOTAL_CAP)
    args = parser.parse_args()
    summary = acquire(args.candidates, args.state.resolve(), args.total_cap)
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
