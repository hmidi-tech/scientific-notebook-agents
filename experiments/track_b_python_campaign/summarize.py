"""Export per-notebook evidence and usable local copies of the recovered code."""

import hashlib
import json
from collections import Counter, defaultdict

from campaign import HERE, IMAGES, RAW, ROOT, complete, dump

PASSED = "PASSED_HEADLESS_TWICE"
PARTIAL = "PARTIAL_HEADLESS_TWICE"
CHECKED = "VALIDATED_CALCULATION"


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def recovered_copy(case, variant, attempt, queue):
    notebook = case["id"]
    saved = RAW / "recovered-code" / variant / f"{notebook}.json"
    if saved.is_file():
        cells = read_json(saved)
    elif not case["display_mode_cells"]:
        cells = queue[str(notebook)]
    else:
        # The first batches retained the archived digest and cell indices only.
        return False
    digest = hashlib.sha256(json.dumps(cells).encode()).hexdigest()
    if attempt.get("execution_input_sha256", digest) != digest:
        raise ValueError(f"Replay source changed for {notebook}")
    if not all(complete(run, cells) for run in attempt["runs"]):
        raise ValueError(f"Recorded execution does not match exported cells for {notebook}")
    document = {
        "nbformat": 4, "nbformat_minor": 5,
        "metadata": {
            "kernelspec": {"name": "python3", "display_name": "Python 3", "language": "python"},
            "zenodo_recovery": {
                "id": notebook, "repository": case["repository"], "revision": case["revision"],
                "path": case["path"], "code_license": attempt["code_license"],
                "dataset_sha256": attempt.get("dataset_sha256", {}),
                "source_archive_sha256": case["archive_code_sha256"], "image": attempt["image"],
                "execution_input_sha256": digest, "evidence_type": "ARCHIVED_CELL_RECONSTRUCTION",
            },
        },
        "cells": [
            {
                "id": f"archived-{cell['index']}", "cell_type": "code",
                "metadata": {}, "execution_count": None, "outputs": [], "source": cell["source"],
            }
            for cell in cells
        ],
    }
    dump(RAW / "recovered-notebooks" / f"{notebook}.ipynb", document)
    return True


def summarize():
    registry = read_json(HERE / "registry.json")
    queue = read_json(RAW / "queue.json")
    evidence = defaultdict(list)
    for file in sorted((RAW / "attempts").glob("*/*.json")):
        attempt = read_json(file)
        if attempt["image"] not in IMAGES.values():
            raise ValueError(f"Unexpected Docker image in receipt {file.name}")
        evidence[attempt["id"]].append((file.parent.name, attempt))
    outcomes, full, ignored = [], [], []
    if not set(evidence).issubset({case["id"] for case in registry["cases"]}):
        raise ValueError("Replay receipts contain IDs outside the target cohorts")
    for case in registry["cases"]:
        notebook = case["id"]
        prior = case.get("prior_recovery", [])
        trials = evidence[notebook]
        if any(attempt["archive_code_sha256"] != case["archive_code_sha256"]
               for _, attempt in trials):
            raise ValueError(f"Archived source differs from the receipt for {notebook}")
        result = {
            "id": notebook, "cohort": case["cohort"], "repository": case["repository"],
            "revision": case["revision"], "path": case["path"], "prior_recovery": prior,
            "trials": [{"variant": variant, **attempt} for variant, attempt in trials],
        }
        successful = [(variant, attempt) for variant, attempt in trials
                      if attempt["status"] == PASSED]
        partial = [attempt for _, attempt in trials if attempt["status"] == PARTIAL]
        if successful or PASSED in prior:
            result["status"] = PASSED
            exported = False
            for variant, attempt in successful:
                if len(attempt["runs"]) != 2:
                    raise ValueError(f"Expected two independent runs for {notebook}")
                if recovered_copy(case, variant, attempt, queue):
                    exported = True
                    break
            full.append({
                "id": notebook, "cohort": case["cohort"], "repository": case["repository"],
                "revision": case["revision"], "path": case["path"],
                "local_copy": f"{notebook}.ipynb" if exported else None,
                "campaign_recovery": bool(successful),
            })
            if successful and not exported:
                ignored.append(notebook)
        elif partial:
            result["status"] = PARTIAL
            result["passed_code_cells"] = len(partial[0]["passed_in_all_attempts"])
            result["selected_code_cells"] = partial[0]["selected_code_cells"]
        elif CHECKED in prior:
            result["status"] = CHECKED
        elif trials:
            result["status"] = "UNRESOLVED_HEADLESS"
        elif case["screen"] == "QUEUED":
            result["status"] = "NOT_RUN_QUEUE"
        else:
            result["status"] = case["screen"]
        outcomes.append(result)
    counts = Counter(row["status"] for row in outcomes)
    by_cohort = {
        cohort: Counter(row["status"] for row in outcomes if row["cohort"] == cohort)
        for cohort in registry["cohorts"]
    }
    unresolved_errors = Counter()
    for row in outcomes:
        if row["status"] != "UNRESOLVED_HEADLESS":
            continue
        final = row["trials"][-1]["runs"][-1]
        reason = final.get("errors", [])
        unresolved_errors[reason[0]["type"] if reason else final["status"]] += 1
    totals = {
        "population": len(outcomes),
        "campaign_attempted": sum(bool(row["trials"]) for row in outcomes),
        "campaign_full_recoveries": sum(row["campaign_recovery"] for row in full),
        "campaign_partial_recoveries": counts[PARTIAL],
        "local_notebook_copies": sum(row["local_copy"] is not None for row in full),
        "not_exported_campaign_ids": ignored,
        "prior_validated_calculations": sum(CHECKED in row["prior_recovery"] for row in outcomes),
        "recovered_by_repository": Counter(row["repository"] for row in full),
        "outcomes": counts, "by_cohort": by_cohort, "unresolved_errors": unresolved_errors,
    }
    dump(HERE / "results.json", {"totals": totals, "cases": outcomes}, compact=True)
    dump(HERE / "recoveries.json", full, compact=True)
    dump(RAW / "recovered-notebooks" / "manifest.json", [r for r in full if r["local_copy"]])
    print(json.dumps(totals, indent=2))
    return totals


if __name__ == "__main__":
    summarize()
