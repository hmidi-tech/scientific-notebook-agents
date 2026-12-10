"""Independently recount the 10-per-notebook and 30-per-record caps over a whole union."""

import hashlib
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from zipfile import ZipFile

RECORD = re.compile(r"(?:zenodo\.org/records?/|10\.5281/zenodo\.)(\d+)")
# The notebook catalogue itself is not a per-task data record.
CATALOGUE = {"8226725", "6803048"}


def verify(union):
    union = Path(union)
    report = json.loads((union.parent / "verification-report.json").read_bytes())
    ids, hashes, records = Counter(), Counter(), defaultdict(set)
    missing_hash = []
    with ZipFile(union) as archive:
        if archive.testzip() is not None:
            raise ValueError("CRC failure")
        names = {n.split("/")[1] for n in archive.namelist() if n.startswith("matched_tasks/")}
        rows = report["tasks"]
        if names != {r["task_id"] for r in rows} or len(names) != len(rows):
            raise ValueError("Union and report inventories differ")
        for row in rows:
            task = row["task_id"]
            provenance = archive.read(f"matched_tasks/{task}/provenance.json").decode()
            parsed = json.loads(provenance)
            ids[str(row["source_notebook_id"])] += 1
            digest = parsed.get("notebook_sha256") or row.get("notebook_sha256")
            if digest:
                hashes[digest] += 1
            else:
                missing_hash.append(task)
            found = set(RECORD.findall(provenance)) | set(row.get("zenodo_record_ids", []))
            for record in found - CATALOGUE:
                records[record].add(task)
    result = {
        "union": union.name,
        "union_sha256": hashlib.sha256(union.read_bytes()).hexdigest(),
        "tasks": len(rows),
        "notebook_ids": len(ids),
        "max_per_notebook_id": max(ids.values()),
        "max_per_notebook_sha256": max(hashes.values()),
        "tasks_without_notebook_sha256": missing_hash,
        "per_zenodo_record": {k: len(v) for k, v in sorted(records.items())},
        "tasks_without_zenodo_record": len(rows) - len(set().union(*records.values())),
    }
    result["caps_ok"] = (
        result["max_per_notebook_id"] <= 10
        and result["max_per_notebook_sha256"] <= 10
        and all(count <= 30 for count in result["per_zenodo_record"].values())
    )
    return result


if __name__ == "__main__":
    outcome = verify(sys.argv[1])
    print(json.dumps(outcome, indent=1))
    raise SystemExit(0 if outcome["caps_ok"] else 1)
