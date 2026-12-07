#!/usr/bin/env python3
"""Deterministic provenance extraction for factory input data rights.

For each acquired notebook this resolves the repository-relative data paths
it loads to pinned ``raw.githubusercontent.com`` URLs, fetches them within a
byte budget, records the checksum and size, and attaches the SPDX license
captured for the repository. It never asserts data rights from a code
license: only a content license that covers the whole repository by its
terms (Creative Commons family) is auto-accepted as covering the data.
Code licenses (MIT, BSD, Apache) yield a PENDING_DATA_REVIEW skeleton for a
reviewer to complete with the real data-level license and attribution.

This is the "Select" half of a Select-and-Adapt pass: it finds eligible,
rights-cleared inputs. The "Adapt" half (recipe synthesis) still runs
separately and the independent oracle still gates acceptance.
"""

import argparse
import hashlib
import json
import posixpath
import re
import sys
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "experiments/track_b_recovery_estimate"))

from retrieve import RAW, fetch  # noqa: E402

# Licenses whose terms cover repository data content, not only source code.
CONTENT_LICENSES = {
    "cc-by-4.0": "CC-BY-4.0",
    "cc-by-sa-4.0": "CC-BY-SA-4.0",
    "cc0-1.0": "CC0-1.0",
    "cc-by-3.0": "CC-BY-3.0",
}
# Code licenses: the data they ship needs an independent rights review.
CODE_LICENSES = {"mit", "bsd-3-clause", "bsd-2-clause", "apache-2.0", "isc"}
DATA_SUFFIXES = (".csv", ".tsv", ".txt", ".mot", ".frc", ".dat", ".json")
BYTE_BUDGET = 8_000_000


def load(path):
    return json.loads(Path(path).read_bytes())


def license_index(state):
    """Map lowercase ``owner/repo`` to the archived SPDX from receipts."""
    index = {}
    for receipt in (state / "license-receipts").glob("*.json"):
        record = json.loads(receipt.read_bytes())
        url = record.get("url")
        if not url or "archived_spdx" not in record:
            continue
        parts = url.split("/")
        index[f"{parts[3]}/{parts[4]}".lower()] = record["archived_spdx"]
    return index


def resolve(notebook_path, reference):
    """Resolve a repository-relative data reference against the notebook dir.

    Returns the repository-relative path, or ``None`` when the reference is
    absolute, escapes the repository, or is a remote URL handled elsewhere.
    """
    if reference.startswith("http://") or reference.startswith("https://"):
        return None
    if reference.startswith("/") or "\\" in reference or ":" in reference:
        return None
    resolved = posixpath.normpath(posixpath.join(posixpath.dirname(notebook_path), reference))
    if resolved.startswith("../") or resolved == ".." or ".git" in resolved.split("/"):
        return None
    return resolved


def tabular_format(blob, filename):
    """Detect delimiter and header-skip for a cached tabular data file.

    OpenSim motion/force files (``.mot``/``.frc``) carry a metadata block that
    ends with an ``endheader`` line, followed by a tab-delimited table. Plain
    ``.tsv`` is tab-delimited with no skip. Returns a dict with ``delimiter``
    and ``skip_rows`` when non-default, else ``None``. Deterministic and
    read-only; the independent oracle still gates any resulting task.
    """
    suffix = Path(filename).suffix.lower()
    try:
        with blob.open("r", encoding="utf-8-sig", newline="") as stream:
            head = [stream.readline() for _ in range(200)]
    except OSError:
        return None
    if suffix in (".mot", ".frc"):
        for index, line in enumerate(head):
            if line.strip().lower() == "endheader":
                return {"delimiter": "\t", "skip_rows": index + 1}
        return None
    if suffix == ".tsv" or (head and "\t" in head[0] and "," not in head[0]):
        return {"delimiter": "\t", "skip_rows": 0}
    return None


def fetch_cached(state, repo, commit, repo_path):
    """Fetch one pinned data file, caching by content hash under inputs/."""
    url = f"{RAW}/{repo}/{commit}/{quote(repo_path, safe='/')}"
    data = fetch(url, BYTE_BUDGET)
    digest = hashlib.sha256(data).hexdigest()
    blob = state / "inputs" / digest
    if not blob.exists():
        blob.parent.mkdir(parents=True, exist_ok=True)
        tmp = blob.with_suffix(".part")
        tmp.write_bytes(data)
        tmp.rename(blob)
    return url, digest, len(data)


def explicit_file_license(raw):
    """Recognize an unambiguous REUSE declaration for one exact file."""
    text = raw.decode("utf-8")
    if "REUSE-Ignore" in text:
        raise ValueError("Ignored SPDX text requires review")
    licenses = re.findall(r"^\s*SPDX-License-Identifier:\s*([^\r\n]+)", text, re.M)
    holders = re.findall(r"^\s*SPDX-FileCopyrightText:\s*([^\r\n]+)", text, re.M)
    if (
        len(licenses) != 1
        or licenses[0].strip().lower() not in CONTENT_LICENSES
        or not any(holder.strip().upper() not in {"", "NONE", "NOASSERTION"} for holder in holders)
    ):
        raise ValueError("Expected one supported content license and named attribution")
    return CONTENT_LICENSES[licenses[0].strip().lower()], "; ".join(h.strip() for h in holders)


def check_file_license(source, path, output):
    repo, commit = source["repository_key"], source["commit"]
    if not (
        re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repo)
        and re.fullmatch(r"[a-f0-9]{40}", commit)
    ):
        raise ValueError("Expected a pinned repository and commit")
    url = f"{RAW}/{repo}/{commit}/{quote(path, safe='/')}.license"
    try:
        raw = fetch(url, 16_384)
    except HTTPError as exc:
        if exc.code == 404:
            return {"path": path, "state": "NO_FILE_LICENSE"}
        raise
    digest = hashlib.sha256(raw).hexdigest()
    from scripts.zenodo_task_factory import save_blob

    save_blob(output / "notices" / digest, raw)
    receipt = {
        "path": path,
        "url": url,
        "sha256": digest,
        "downloaded_bytes": len(raw),
        "source_commit": commit,
    }
    try:
        license_id, attribution = explicit_file_license(raw)
    except ValueError:
        return {**receipt, "state": "LICENSE_REVIEW_REQUIRED"}
    return {
        **receipt,
        "state": "FILE_LEVEL_LICENSE_EVIDENCE",
        "license": license_id,
        "attribution": attribution,
    }


def extract_source(source, licenses, state, *, fetch_data):
    """Build rights records and a decision for one acquired source."""
    notebook_id = source["id"]
    repo = source.get("repository_key")
    commit = source.get("commit")
    notebook_path = source.get("resolved_path", source["path"])
    spdx = (licenses.get((repo or "").lower()) or "").lower()
    analysis = source.get("analysis", {})
    data_paths = analysis.get("data_paths", [])
    records, notes = [], []
    seen = set()
    for reference in data_paths:
        resolved = resolve(notebook_path, reference)
        if resolved is None:
            notes.append({"reference": reference, "state": "SKIPPED_NONLOCAL"})
            continue
        if resolved in seen:
            continue
        seen.add(resolved)
        if not resolved.lower().endswith(DATA_SUFFIXES):
            notes.append({"reference": resolved, "state": "SKIPPED_SUFFIX"})
            continue
        filename = posixpath.basename(resolved).replace(" ", "_")
        base = {
            "notebook_id": notebook_id,
            "path": resolved,
            "repository_key": repo,
            "commit": commit,
            "source_path": resolved,
        }
        if spdx in CONTENT_LICENSES:
            decision = "CONTENT_LICENSE_COVERS_DATA"
            if fetch_data and commit and len(commit) == 40:
                try:
                    url, digest, size = fetch_cached(state, repo, commit, resolved)
                except (OSError, ValueError) as exc:
                    notes.append(
                        {"reference": resolved, "state": "FETCH_FAILED", "reason": str(exc)}
                    )
                    continue
                base["asset"] = {
                    "url": url,
                    "bytes": size,
                    "sha256": digest,
                    "filename": filename,
                    "license": CONTENT_LICENSES[spdx],
                    "license_url": f"{RAW}/{repo}/{commit}/LICENSE",
                    "attribution": f"{repo} repository at {commit[:12]}, {CONTENT_LICENSES[spdx]}.",
                    "source_path": resolved,
                }
                table = tabular_format(state / "inputs" / digest, filename)
                if table:
                    base["asset"].update(table)
            else:
                decision = "CONTENT_LICENSE_PENDING_FETCH"
            records.append({**base, "data_rights": decision})
        elif spdx in CODE_LICENSES:
            notes.append(
                {
                    "reference": resolved,
                    "state": "PENDING_DATA_REVIEW",
                    "code_license": spdx,
                    "reason": (
                        "Repository ships a code license; the data file needs an "
                        "independent data-rights review before use."
                    ),
                }
            )
        else:
            notes.append(
                {"reference": resolved, "state": "NO_LICENSE", "reason": "No archived SPDX"}
            )
    decision = {
        "id": notebook_id,
        "repository_key": repo,
        "spdx": spdx or None,
        "auto_records": len(records),
        "notes": notes,
    }
    return records, decision


def run(args):
    state = Path(args.state).resolve()
    licenses = license_index(state)
    sources = [json.loads(p.read_bytes()) for p in (state / "sources").glob("*.json")]
    sources = [s for s in sources if s["state"] == "SOURCE_ACQUIRED"]
    if args.id:
        sources = [s for s in sources if s["id"] in set(args.id)]
    all_records, decisions = [], []
    for source in sorted(sources, key=lambda s: s["id"]):
        records, decision = extract_source(source, licenses, state, fetch_data=args.fetch_data)
        all_records.extend(records)
        decisions.append(decision)
    output = Path(args.output).resolve()
    if ROOT not in output.parents:
        raise ValueError("Rights output must be inside this checkout")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(all_records, indent=2) + "\n")
    summary = {
        "sources_examined": len(decisions),
        "auto_rights_records": len(all_records),
        "content_licensed_sources": sum(1 for d in decisions if d["auto_records"]),
        "pending_data_review": sum(
            1 for d in decisions for n in d["notes"] if n["state"] == "PENDING_DATA_REVIEW"
        ),
        "no_license": sum(1 for d in decisions for n in d["notes"] if n["state"] == "NO_LICENSE"),
    }
    Path(args.output).with_suffix(".decisions.json").write_text(
        json.dumps({"summary": summary, "decisions": decisions}, indent=2) + "\n"
    )
    print(json.dumps(summary))
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--state", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--id", type=int, nargs="+")
    parser.add_argument(
        "--fetch-data",
        action="store_true",
        help="Download and checksum content-licensed inputs into the state cache.",
    )
    return run(parser.parse_args())


if __name__ == "__main__":
    raise SystemExit(main())
