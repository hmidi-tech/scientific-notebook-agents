#!/usr/bin/env python3
"""Build a compact, repository-level data-rights review queue for the supervisor.

This does NOT decide rights. It reuses the evidence already collected per
repository and presents the unresolved, highest-yield repositories so a human
(Antonio) can make per-repository, per-file data-rights decisions. Software
licensing, dataset licensing and third-party ownership are kept distinct, and
rights evidence is associated only with the files actually loaded by the
notebooks in each repository.

Output: one JSON queue plus a short Markdown summary. Each repository entry
lists the archived code license, the notebooks, their article DOIs, the
repository-relative data files the notebooks actually load, and the current
automated rights decision (CONTENT_LICENSE_COVERS_DATA for CC-family;
PENDING_DATA_REVIEW for code licenses; NONE for unlicensed). Internal research,
redistribution and training eligibility are tracked as separate fields, all
defaulting to PENDING until a human records a decision.
"""

import argparse
import json
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONTENT = {"cc-by-4.0", "cc0-1.0", "cc-by-sa-4.0"}


def load_sources(state):
    sources = {}
    for path in sorted((state / "sources").glob("*.json")):
        record = json.loads(path.read_text())
        if record.get("state") == "SOURCE_ACQUIRED":
            sources[record["id"]] = record
    return sources


def data_files(record):
    """Repository-relative data references the notebook actually loads."""
    analysis = record.get("analysis") or {}
    paths = set(analysis.get("data_paths") or [])
    return sorted(p for p in paths if not p.startswith(("http://", "https://")))


def automated_decision(code_license):
    spdx = (code_license or "").lower()
    if spdx in CONTENT:
        return "CONTENT_LICENSE_COVERS_DATA"
    if spdx and spdx != "none":
        return "PENDING_DATA_REVIEW"
    return "NO_LICENSE_FOUND"


def build(state):
    sources = load_sources(state)
    repos = defaultdict(
        lambda: {
            "notebooks": [],
            "code_licenses": set(),
            "article_dois": set(),
            "data_files": set(),
            "loads_data": 0,
        }
    )
    for record in sources.values():
        repo = record.get("repository_key") or record.get("repo")
        entry = repos[repo]
        entry["notebooks"].append(record["id"])
        entry["code_licenses"].add(record.get("archived_code_license"))
        if record.get("article_doi"):
            entry["article_dois"].add(record["article_doi"])
        files = data_files(record)
        entry["data_files"].update(files)
        if files:
            entry["loads_data"] += 1

    queue = []
    for repo, entry in repos.items():
        licenses = sorted(x for x in entry["code_licenses"] if x)
        decision = automated_decision(licenses[0] if len(licenses) == 1 else None)
        if decision == "CONTENT_LICENSE_COVERS_DATA":
            continue  # already auto-cleared; not for human review
        queue.append(
            {
                "repository": repo,
                "notebooks": sorted(entry["notebooks"]),
                "notebook_count": len(entry["notebooks"]),
                "notebooks_loading_data": entry["loads_data"],
                "code_licenses": licenses,
                "article_dois": sorted(entry["article_dois"]),
                "data_files_referenced": sorted(entry["data_files"]),
                "automated_decision": decision,
                "eligibility": {
                    "internal_research": "PENDING",
                    "redistribution": "PENDING",
                    "model_training": "PENDING",
                },
                "note": (
                    "Software license is not a data-rights grant. Review whether the "
                    "listed data files are author-generated (own-repo), third-party, or "
                    "restricted, and record per-use eligibility."
                ),
            }
        )
    # Highest yield first: notebooks that actually load data, then notebook count.
    queue.sort(key=lambda r: (r["notebooks_loading_data"], r["notebook_count"]), reverse=True)
    return queue


def to_markdown(queue):
    lines = [
        "# Data-rights review queue (for Antonio)",
        "",
        "Repository-level, unresolved sources ranked by yield. Software",
        "licensing is distinct from dataset rights; please record per-use",
        "eligibility (internal research / redistribution / model training).",
        "Auto-cleared CC-family repositories are excluded.",
        "",
        "| Repository | Notebooks | Load data | Code license | Data files | DOIs |",
        "|---|---|---|---|---|---|",
    ]
    for entry in queue:
        lines.append(
            f"| {entry['repository']} | {entry['notebook_count']} | "
            f"{entry['notebooks_loading_data']} | {','.join(entry['code_licenses']) or 'none'} | "
            f"{len(entry['data_files_referenced'])} | {len(entry['article_dois'])} |"
        )
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--state", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=ROOT / "reports/rights-review-queue.json")
    parser.add_argument("--markdown", type=Path, default=ROOT / "docs/RIGHTS_REVIEW_QUEUE.md")
    args = parser.parse_args()
    queue = build(args.state.resolve())
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(queue, indent=2) + "\n", encoding="utf-8")
    args.markdown.parent.mkdir(parents=True, exist_ok=True)
    args.markdown.write_text(to_markdown(queue), encoding="utf-8")
    print(
        json.dumps(
            {
                "repositories_for_review": len(queue),
                "notebooks_for_review": sum(r["notebook_count"] for r in queue),
                "top": [r["repository"] for r in queue[:5]],
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
