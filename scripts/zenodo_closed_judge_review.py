"""Compare original Qwen and closed validation decisions without model calls."""

import argparse
import json
import re
from datetime import UTC, datetime
from pathlib import Path

from scripts import zenodo106_creation as handoff
from scripts import zenodo_factory_creation as creation
from scripts import zenodo_task_factory as factory
from scripts.zenodo_judge_verdict import extract_final_verdict

REVIEW_STATUSES = ("QWEN_CONFIRMED", "CLOSED_CONFIRMED", "UNRESOLVED")


def _original_decision(state, task_id):
    stage = state.get("judge", {})
    if stage.get("state") not in ("PASS", "FAILED"):
        return "NOT_RUN", None
    log = Path(stage["directory"]) / "step3_validated/logs" / f"{task_id}_judge.json"
    if not log.is_file():
        return "NO_VERDICT", None
    receipt = factory.read(log)
    try:
        parsed = extract_final_verdict(receipt.get("raw_response"))["verdict"]
    except ValueError:
        return "INVALID_RESPONSE", factory.batch.sha(log.read_bytes())
    if receipt.get("valid") is not parsed["valid"]:
        raise ValueError(f"Original Judge receipt contradicts raw verdict: {task_id}")
    return ("PASS" if parsed["valid"] else "REJECT"), factory.batch.sha(log.read_bytes())


def comparison(original_root, closed_root, task_ids):
    """Return decision-only rows; never copy either model's response text."""
    rows = []
    for task_id in task_ids:
        original_file = original_root / task_id / "creation-state.json"
        closed_file = closed_root / task_id / "creation-state.json"
        if not original_file.is_file() or not closed_file.is_file():
            continue
        original = factory.read(original_file)
        closed = factory.read(closed_file)
        if original.get("task_id") != task_id or closed.get("task_id") != task_id:
            raise ValueError(f"Creation state task ID differs: {task_id}")
        if original.get("model", "").casefold().find("qwen") < 0:
            raise ValueError("Original comparison must use Qwen")
        if closed.get("judge_condition", {}).get("mode") != "closed":
            raise ValueError("Closed comparison run has wrong Judge mode")
        original_ref = original.get("reference", {})
        closed_ref = closed.get("reference", {})
        if original_ref.get("state") != "PASS" or closed_ref.get("state") != "PASS":
            continue
        original_sha = creation.judge_input_fingerprint(original_ref["directory"], task_id)
        closed_sha = creation.judge_input_fingerprint(closed_ref["directory"], task_id)
        if original_sha != closed_sha:
            raise ValueError(f"Reference fingerprints differ: {task_id}")
        open_decision, open_receipt_sha = _original_decision(original, task_id)
        stage = closed.get("judge", {})
        provenance_file = (
            (Path(stage["directory"]) / "step3_validated" / "validation-provenance.json")
            if stage.get("directory")
            else None
        )
        if provenance_file is None or not provenance_file.is_file():
            continue
        provenance = factory.read(provenance_file)
        if (
            provenance.get("version") != "closed-validation-v1"
            or provenance.get("task_id") != task_id
            or provenance.get("reference_sha256") != closed_sha
            or provenance.get("judge_model") != closed["judge_condition"]["model"]
        ):
            raise ValueError(f"Closed validation provenance differs: {task_id}")
        closed_decision = provenance["verdict"]
        if closed_decision not in ("PASS", "REJECT", "INVALID_RESPONSE", "PROVIDER_FAILURE"):
            raise ValueError(f"Unknown closed validation verdict: {task_id}")
        if open_decision in ("PASS", "REJECT") and closed_decision in ("PASS", "REJECT"):
            review_type = "DISAGREEMENT" if open_decision != closed_decision else "AGREEMENT"
        elif open_decision == "INVALID_RESPONSE":
            review_type = "QWEN_INVALID_RESPONSE"
        else:
            review_type = "INCOMPLETE"
        rows.append(
            {
                "task_id": task_id,
                "qwen_verdict": open_decision,
                "closed_verdict": closed_decision,
                "review_type": review_type,
                "reference_sha256": closed_sha,
                "qwen_receipt_sha256": open_receipt_sha,
                "closed_provenance_sha256": factory.batch.sha(provenance_file.read_bytes()),
            }
        )
    return rows


def review_report(original_root, closed_root, task_ids):
    rows = comparison(original_root, closed_root, task_ids)
    review_file = closed_root / "manual-review.json"
    decisions = factory.read(review_file).get("reviews", {}) if review_file.is_file() else {}
    for row in rows:
        history = decisions.get(row["task_id"], [])
        saved = history[-1] if history else None
        identity = {
            key: row[key]
            for key in ("reference_sha256", "qwen_receipt_sha256", "closed_provenance_sha256")
        }
        if saved and all(saved.get(key) == value for key, value in identity.items()):
            row["manual_review_status"] = saved["status"]
            row["reviewer"] = saved["reviewer"]
            row["review_timestamp"] = saved["timestamp"]
        else:
            row["manual_review_status"] = "NOT_REVIEWED" if not saved else "STALE_REVIEW"
    return {
        "scope": "Judge validation comparison; no evaluator correctness claim",
        "eligible_total": len(task_ids),
        "compared": len(rows),
        "disagreements": sum(row["review_type"] == "DISAGREEMENT" for row in rows),
        "rows": rows,
    }


def record_review(closed_root, row, reviewer, status):
    if row["review_type"] != "DISAGREEMENT":
        raise ValueError("Manual decision requires two disagreeing valid Judge verdicts")
    if status not in REVIEW_STATUSES or not re.fullmatch(r"[A-Za-z0-9_.@-]{1,80}", reviewer):
        raise ValueError("Invalid review status or reviewer identifier")
    file = closed_root / "manual-review.json"
    ledger = factory.read(file) if file.is_file() else {"reviews": {}}
    history = ledger["reviews"].setdefault(row["task_id"], [])
    identity = {
        key: row[key]
        for key in ("reference_sha256", "qwen_receipt_sha256", "closed_provenance_sha256")
    }
    if history and any(history[-1].get(key) != value for key, value in identity.items()):
        raise ValueError("Review evidence changed; preserve the existing decision")
    if history and history[-1]["status"] == status:
        raise ValueError("Manual review status is already recorded")
    history.append(
        {
            "status": status,
            "reviewer": reviewer,
            "timestamp": datetime.now(UTC).isoformat(),
            **identity,
        }
    )
    factory.atomic_json(file, ledger)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("report", "record"))
    parser.add_argument("--original-output", type=Path, required=True)
    parser.add_argument("--closed-output", type=Path, required=True)
    parser.add_argument("--task")
    parser.add_argument("--reviewer")
    parser.add_argument("--status", choices=REVIEW_STATUSES)
    args = parser.parse_args()
    original = handoff.under_runs(args.original_output)
    closed = handoff.under_runs(args.closed_output)
    task_ids = [row["task_id"] for row in handoff.accepted_queue()["tasks"]]
    report = review_report(original, closed, task_ids)
    if args.action == "report":
        factory.atomic_json(closed / "judge-disagreements.json", report)
        print(
            json.dumps({"compared": report["compared"], "disagreements": report["disagreements"]})
        )
        return
    if not args.task or not args.reviewer or not args.status:
        parser.error("Recording a review needs task, reviewer and status")
    matches = [row for row in report["rows"] if row["task_id"] == args.task]
    if len(matches) != 1:
        raise ValueError("Task is absent from the comparable eligible queue")
    record_review(closed, matches[0], args.reviewer, args.status)
    print(json.dumps({"task_id": args.task, "manual_review_status": args.status}))


if __name__ == "__main__":
    main()
