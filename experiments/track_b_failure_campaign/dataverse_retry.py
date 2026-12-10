"""Retry with pinned CC0 CSV inputs from the original Dataverse study."""

import hashlib
import json
import re
from pathlib import Path

from recover import HERE, RAW, replay, save_file

REPOSITORY = "atrisovic/dataverse-r-study"
DATA_LICENSE = "https://doi.org/10.7910/DVN/UZLXSZ"
PATH = re.compile(r"""['"](data/(?:[A-Za-z0-9_-]+/)*[A-Za-z0-9_.-]+\.csv)['"]""")
REPAIRS = {
    7910: (("temp.append(df)", "pd.concat([temp, df])"),),
    7911: (('read_csv("aggregate_results_env.csv"', 'read_csv("data/aggregate_results_env.csv"'),
           ('read_csv("aggregate_results_no_env.csv"', 'read_csv("data/aggregate_results_no_env.csv"')),
    7912: (("groupby('publicationDate').mean()", "groupby('publicationDate').mean(numeric_only=True)"),),
    7913: (("labels.append(pd.Series('other'))", "pd.concat([labels, pd.Series('other')])"),
           ("sizes.append(pd.Series(64))", "pd.concat([sizes, pd.Series(64)])"),
           ("df.encoding.value_counts().reset_index().head(4)",
            'df.encoding.value_counts().rename_axis("index").reset_index(name="encoding").head(4)')),
}


def main():
    candidates = [r for r in json.loads((RAW / "screen.json").read_text())
                  if r["repository"] == REPOSITORY and r["screen"] == "QUEUED"]
    if not candidates:
        raise ValueError("Missing reviewed Dataverse candidates")
    revisions = {r["revision"] for r in candidates}
    if len(revisions) != 1:
        raise ValueError("Expected one pinned Dataverse source revision")
    revision, = revisions
    inventory = {Path(r["path"]).name: r for r in json.loads(
        (RAW / "dataverse-tree.json").read_text()) if r["path"].startswith("analysis/data/")}
    required = {name for row in candidates for cell in row["cells"]
                for name in PATH.findall(cell["source"])}
    planned = {Path(name).name: inventory[Path(name).name] for name in required
               if Path(name).name in inventory}
    if sum(entry["size"] for entry in planned.values()) > 20_000_000:
        raise ValueError("Verified inputs exceed the file budget")
    receipts = {}
    for name, entry in planned.items():
        receipts[name] = save_file(REPOSITORY, revision, entry, RAW / "dataverse")
    replay.dump(HERE / "dataverse-inputs.json", {
        "dataset": DATA_LICENSE, "license": "CC0-1.0", "source_revision": revision,
        "files": receipts,
    })
    environment = json.loads((HERE / "environment-receipt.json").read_text())
    image = replay.docker("image", "inspect", "--format", "{{.Id}}", environment["tag"]).strip()
    if image != environment["image_id"]:
        raise ValueError("Unexpected local runtime")
    for row in candidates:
        notebook = row["id"]
        previous = (RAW / label / "attempts/scientific" / f"{notebook}.json"
                    for label in ("data-retry", "data-compatibility"))
        if any(p.is_file() and json.loads(p.read_text())["status"].startswith("PASSED_")
               for p in previous):
            continue
        cells = row["cells"]
        changes = [{"output_directory_created": "plots/"}]
        for before, after in REPAIRS.get(notebook, ()):
            assert any(before in cell["source"] for cell in cells)
            cells = [{**cell, "source": cell["source"].replace(before, after)} for cell in cells]
            changes.append({"archived": before, "replacement": after})
        inputs = {}
        needed = {name for cell in cells for name in PATH.findall(cell["source"])}
        for name in sorted(needed):
            record = receipts.get(Path(name).name)
            if record is not None:
                data = (RAW / "dataverse" / record["path"]).read_bytes()
                if hashlib.sha256(data).hexdigest() != record["sha256"]:
                    raise ValueError("Dataset changed")
                inputs[name] = data
        if inputs:
            replay.attempt(row, cells, image, "scientific", output_root=RAW / "data-paths",
                           local_data=inputs, reviewed_changes=changes)


if __name__ == "__main__":
    main()
