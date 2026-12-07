#!/usr/bin/env python3
"""Import compatible teammate-recovered notebooks into the factory state.

Reads a teammate-provided, read-only recovery *manifest* (JSON) describing
recovered notebooks and stages the compatible ones into the phase-2 factory
state so they enter the normal inventory/rights/synthesis pipeline. It never
merges a Git branch, never fabricates rights, and fails closed on any notebook
whose bytes do not match the manifest checksum.

Manifest schema (one object per notebook)::

    [
      {
        "notebook_id": 22652,
        "path": "/abs/or/repo-relative/KinematicsOfRigidBody.repaired.ipynb",
        "sha256": "<hex>",
        "repository_key": "owner/repo",
        "commit": "<40-hex>",
        "code_license": {"spdx": "CC-BY-4.0", "status": "NOTICE_ACQUIRED"}
      },
      ...
    ]

For each entry the importer verifies the notebook bytes match ``sha256``,
copies the bytes into ``<state>/notebooks/<sha256>.ipynb`` (content-addressed,
idempotent), and writes a ``<state>/sources/<id>.json`` record marked
``SOURCE_ACQUIRED`` with the provenance from the manifest. Data-rights for the
notebook's inputs are NOT asserted here; they still require the normal reviewed
rights records before synthesis. Anything that fails verification is reported
and skipped; nothing is overwritten destructively.

No network, no Docker, no model inference, no branch operations.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path, PurePosixPath
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _resolve(path_str: str, manifest_dir: Path) -> Path:
    p = Path(path_str)
    return p if p.is_absolute() else (manifest_dir / p)


def import_recovered(
    manifest_path: Path, state_root: Path, *, dry_run: bool, intake_root: Path | None = None
) -> dict:
    manifest = json.loads(manifest_path.read_text())
    if not isinstance(manifest, list):
        raise ValueError("Manifest must be a JSON list of notebook records")
    manifest_dir = manifest_path.resolve().parent
    notebooks_dir = state_root / "notebooks"
    sources_dir = state_root / "sources"
    imported, skipped = [], []
    from scripts import zenodo_factory_analysis as analysis
    from scripts.zenodo_task_factory import atomic_json, save_blob

    for rec in manifest:
        nid = rec.get("notebook_id") if isinstance(rec, dict) else None
        try:
            if type(nid) is not int or nid <= 0:
                raise ValueError("Expected a positive notebook ID")
            nb_path = _resolve(rec["path"], manifest_dir).resolve(strict=True)
            if intake_root is not None and intake_root not in nb_path.parents:
                raise ValueError("Notebook lies outside approved intake directory")
            if nb_path.stat().st_size > 8_000_000:
                raise ValueError("Notebook exceeds extraction size bound")
            data = nb_path.read_bytes()
            digest = _sha256(data)
            if digest != rec.get("sha256"):
                want = str(rec.get("sha256"))[:12]
                raise ValueError(f"checksum mismatch: computed {digest[:12]} != manifest {want}")
            inspection = analysis.inspect_notebook(data)
            original = rec.get("notebook_path")
            code_license = rec.get("code_license", {"status": "UNKNOWN"})
            source_record = {
                "id": nid,
                "state": "SOURCE_ACQUIRED",
                "sha256": digest,
                "path": original or rec.get("path"),
                "repository_key": rec.get("repository_key"),
                "commit": rec.get("commit"),
                "code_license": code_license,
                "provenance": "TEAMMATE_RECOVERED_IMPORT",
                "analysis": inspection,
                "bytes": len(data),
            }
            notice = None
            if original:
                repository = rec["repository_key"]
                commit = rec["commit"]
                if (
                    not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repository)
                    or not re.fullmatch(r"[a-f0-9]{40}", commit)
                    or PurePosixPath(original).is_absolute()
                    or ".." in PurePosixPath(original).parts
                    or chr(92) in original
                ):
                    raise ValueError("Invalid original repository location")
                source_record.update(
                    repo=repository,
                    origin="teammate_recovered",
                    article_doi=rec.get("article_doi"),
                    source_url=(
                        f"https://raw.githubusercontent.com/{repository}/{commit}/"
                        f"{quote(original, safe='/')}"
                    ),
                )
            if notice_path := rec.get("license_notice_path"):
                notice_file = _resolve(notice_path, manifest_dir).resolve(strict=True)
                if intake_root is not None and intake_root not in notice_file.parents:
                    raise ValueError("License notice lies outside approved intake directory")
                if notice_file.stat().st_size > 65_536:
                    raise ValueError("License notice exceeds size bound")
                notice = notice_file.read_bytes()
                if _sha256(notice) != code_license.get("sha256"):
                    raise ValueError("License notice checksum mismatch")
            if not dry_run:
                src = sources_dir / f"{nid}.json"
                if src.exists():
                    skipped.append({"notebook_id": nid, "reason": "SOURCE_EXISTS"})
                    continue
                save_blob(notebooks_dir / f"{digest}.ipynb", data)
                if notice is not None:
                    save_blob(state_root / "licenses" / code_license["sha256"], notice)
                atomic_json(src, source_record)
            imported.append({"notebook_id": nid, "sha256": digest})
        except (KeyError, OSError, ValueError, TypeError) as exc:
            skipped.append({"notebook_id": nid, "reason": str(exc)[:200]})
    return {
        "manifest": str(manifest_path),
        "dry_run": dry_run,
        "imported": imported,
        "skipped": skipped,
        "note": "Rights for inputs are NOT asserted; reviewed rights records are "
        "still required before synthesis. No Git branch was merged.",
    }


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--manifest", type=Path, required=True, help="Teammate recovery manifest JSON (read-only)"
    )
    p.add_argument("--state", type=Path, default=ROOT / "data/raw/zenodo-task-factory-phase2")
    p.add_argument("--apply", action="store_true", help="Write imports (default is dry-run)")
    args = p.parse_args(argv)
    state = args.state.resolve()
    allowed = (ROOT / "data/raw", ROOT / ".local", ROOT / "experiments/runs")
    if not any(parent in state.parents or parent == state for parent in allowed):
        p.error("state must be a private directory under data/raw, .local or experiments/runs")
    report = import_recovered(args.manifest, state, dry_run=not args.apply)
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
