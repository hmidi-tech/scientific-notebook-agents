"""Priority-1 input recovery: resolve and acquire pinned candidate inputs.

The mass-discovery candidates store each input as a ``notebook_data_path``
(relative to the notebook's own directory inside the pinned repository) plus a
naively constructed ``pinned_url``. That naive URL appends the relative path --
including ``..`` / ``.`` segments -- directly to the raw-GitHub commit base, so
any input that steps out of the notebook directory (``../data/x.csv``) 404s even
though the file exists in the repository tree.

This tool resolves each input correctly:

* Normalizes the relative path against ``posixpath.dirname(notebook_path)`` and
  collapses ``.`` / ``..`` segments (``posixpath.normpath``).
* URL-encodes path segments (spaces, ``%`` literals) without touching ``/``.
* Treats an absolute ``http(s)://`` data path as a direct URL (non-GitHub data
  hosts, e.g. figshare/paccanarolab), probed as-is.
* Groups work by repository and reuses the SHA-256-keyed blob cache across
  every candidate, so one download serves all candidates that reference it.
* Falls back, when the pinned-commit raw URL 404s, to the GitHub Contents API
  at the pinned commit to locate a case/slug variant of the file.

Bounded: a per-file cap and a cumulative byte budget. Every input resolves to
exactly one recorded outcome; an unavailable or oversized file is flagged and
never stops the rest. No notebook execution, no secrets, read-only HTTP GET.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import posixpath
import urllib.error
import urllib.parse
import urllib.request
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PER_FILE_CAP = 4_000_000  # matches factory.LIMIT
DEFAULT_TOTAL_CAP = 60_000_000
UA = {"User-Agent": "curl/8 (mass-production-02 input recovery; read-only)"}


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def encode_path(path: str) -> str:
    """Percent-encode each path segment, preserving the ``/`` separators."""
    return "/".join(urllib.parse.quote(seg) for seg in path.split("/"))


def resolve_raw_url(repo: str, commit: str, notebook_path: str, data_path: str) -> dict:
    """Return the corrected raw-GitHub URL (or a direct URL) for one input.

    ``kind`` is ``github`` for a repo-tree file and ``absolute`` for a data
    path that is already a full URL.
    """
    data_path = data_path.strip()
    if data_path.lower().startswith(("http://", "https://")):
        return {"kind": "absolute", "url": data_path, "repo_rel": None}
    nb_dir = posixpath.dirname(notebook_path)
    joined = posixpath.join(nb_dir, data_path) if nb_dir else data_path
    norm = posixpath.normpath(joined)
    # normpath can leave a leading '..' if the path escapes the repo root;
    # strip leading parent segments defensively (repo root is the ceiling).
    parts = [p for p in norm.split("/") if p not in ("", ".")]
    while parts and parts[0] == "..":
        parts.pop(0)
    repo_rel = "/".join(parts)
    url = f"https://raw.githubusercontent.com/{repo}/{commit}/{encode_path(repo_rel)}"
    return {"kind": "github", "url": url, "repo_rel": repo_rel}


def head(url: str) -> tuple:
    req = urllib.request.Request(url, method="HEAD", headers=UA)
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            cl = r.headers.get("Content-Length")
            return r.status, int(cl) if cl else None
    except urllib.error.HTTPError as e:
        return e.code, None
    except Exception as e:  # noqa: BLE001
        return type(e).__name__, None


def fetch(url: str, cap: int) -> bytes:
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read(cap + 1)


def github_contents_lookup(repo: str, commit: str, repo_rel: str) -> str | None:
    """Fall back to the Contents API at the pinned commit for a case variant.

    Returns a download URL for a file in the same directory whose name matches
    the target case-insensitively, else ``None``. Unauthenticated; one call.
    """
    directory = posixpath.dirname(repo_rel)
    target = posixpath.basename(repo_rel).lower()
    api = f"https://api.github.com/repos/{repo}/contents/{encode_path(directory)}?ref={commit}"
    req = urllib.request.Request(api, headers={**UA, "Accept": "application/vnd.github+json"})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            listing = json.loads(r.read(2_000_000))
    except Exception:  # noqa: BLE001
        return None
    if not isinstance(listing, list):
        return None
    for entry in listing:
        if entry.get("type") == "file" and entry.get("name", "").lower() == target:
            return entry.get("download_url")
    return None


def load_candidates(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.open() if line.strip()]


def run(candidates_path: Path, state_root: Path, total_cap: int, do_download: bool) -> dict:
    inputs_dir = state_root / "inputs"
    inputs_dir.mkdir(parents=True, exist_ok=True)
    candidates = load_candidates(candidates_path)

    # Deduplicate inputs by resolved URL; remember which repo + original path.
    resolved: dict[str, dict] = {}
    per_repo: dict[str, set] = defaultdict(set)
    for cand in candidates:
        repo = cand.get("repo")
        commit = cand.get("commit")
        nb_path = cand.get("notebook_path", "")
        for item in cand.get("inputs", []):
            dp = item.get("notebook_data_path", "")
            if not dp:
                continue
            info = resolve_raw_url(repo, commit, nb_path, dp)
            url = info["url"]
            if url not in resolved:
                resolved[url] = {
                    "url": url,
                    "kind": info["kind"],
                    "repo": repo,
                    "commit": commit,
                    "repo_rel": info["repo_rel"],
                    "original_data_path": dp,
                    "original_pinned_url": item.get("sha256")
                    and item.get("pinned_url")
                    or item.get("pinned_url"),
                }
            per_repo[repo].add(url)

    downloaded = 0
    results = []
    cache_index: dict[str, str] = {}  # url -> sha256
    for url in sorted(resolved):
        meta = resolved[url]
        rec = {"url": url, "repo": meta["repo"], "repo_rel": meta["repo_rel"], "kind": meta["kind"]}
        status, size = head(url)
        rec["head_status"] = status
        rec["content_length"] = size
        # Contents-API fallback for a 404 on a GitHub file.
        if status == 404 and meta["kind"] == "github" and meta["repo_rel"]:
            alt = github_contents_lookup(meta["repo"], meta["commit"], meta["repo_rel"])
            if alt:
                rec["fallback_url"] = alt
                url = alt
                status, size = head(url)
                rec["head_status_after_fallback"] = status
                rec["content_length"] = size
        if status != 200:
            rec["state"] = "UNRESOLVED"
            results.append(rec)
            continue
        if size is not None and size >= PER_FILE_CAP:
            rec["state"] = "OVERSIZED"
            results.append(rec)
            continue
        if not do_download:
            rec["state"] = "RESOLVED"
            results.append(rec)
            continue
        if downloaded >= total_cap:
            rec["state"] = "SKIPPED_BUDGET"
            results.append(rec)
            continue
        try:
            data = fetch(url, PER_FILE_CAP)
        except Exception as exc:  # noqa: BLE001
            rec["state"] = "FETCH_FAILED"
            rec["reason"] = f"{type(exc).__name__}: {exc}"
            results.append(rec)
            continue
        if len(data) > PER_FILE_CAP:
            rec["state"] = "OVERSIZED"
            rec["bytes"] = len(data)
            results.append(rec)
            continue
        digest = sha256(data)
        blob = inputs_dir / digest
        if not blob.exists():
            blob.write_bytes(data)
            downloaded += len(data)
        rec["state"] = "DOWNLOADED"
        rec["sha256"] = digest
        rec["bytes"] = len(data)
        cache_index[meta["url"]] = digest
        results.append(rec)

    counts: dict[str, int] = {}
    for rec in results:
        counts[rec["state"]] = counts.get(rec["state"], 0) + 1
    summary = {
        "state_root": str(state_root),
        "candidates": len(candidates),
        "distinct_inputs": len(resolved),
        "repos": len(per_repo),
        "downloaded_bytes": downloaded,
        "counts": counts,
        "results": results,
        "cache_index": cache_index,
    }
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidates", type=Path, required=True)
    parser.add_argument("--state", type=Path, required=True)
    parser.add_argument("--total-cap", type=int, default=DEFAULT_TOTAL_CAP)
    parser.add_argument(
        "--download",
        action="store_true",
        help="Actually download resolved inputs (else resolve-only).",
    )
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args()
    summary = run(args.candidates, args.state.resolve(), args.total_cap, args.download)
    text = json.dumps(summary, indent=2)
    if args.out:
        args.out.write_text(text)
    # Compact console summary.
    print(
        json.dumps(
            {
                k: summary[k]
                for k in ("candidates", "distinct_inputs", "repos", "downloaded_bytes", "counts")
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
