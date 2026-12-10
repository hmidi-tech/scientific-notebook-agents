"""Replay HDBSCAN tutorials with their original numerical example array."""

import argparse
import hashlib
import json
from concurrent.futures import ThreadPoolExecutor

from recover import RAW, environment_receipt, replay

SOURCE = (
    "https://raw.githubusercontent.com/scikit-learn-contrib/hdbscan/"
    "e55f957441fa58c109971fb868a399b498578234/notebooks/clusterable_data.npy"
)
IDS = {1618, 1619, 1624}
REPAIRS = {
    1618: (("result.astype(np.int)", "result.astype(int)"),),
    1619: (
        ("cluster.MeanShift, (0.175,), {'cluster_all':False}",
         "cluster.MeanShift, (), {'bandwidth': 0.175, 'cluster_all': False}"),
    ),
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compatibility", action="store_true")
    args = parser.parse_args()
    environment = environment_receipt("clustering")
    image = replay.docker("image", "inspect", "--format", "{{.Id}}", environment["tag"]).strip()
    if image != environment["image_id"]:
        raise ValueError("Unexpected clustering image")
    cache = RAW / "clustering-inputs"
    data = (cache / "clusterable_data.npy").read_bytes()
    receipt = json.loads((cache / "input.json").read_text())
    if (receipt["url"] != SOURCE or hashlib.sha256(data).hexdigest() != receipt["sha256"]
            or len(data) != receipt["bytes"]):
        raise ValueError("Unexpected HDBSCAN input")

    def retry(row):
        previous = RAW / "clustering-compat/attempts/scientific" / f"{row['id']}.json"
        if (args.compatibility and previous.is_file()
                and json.loads(previous.read_text())["status"] == "PASSED_HEADLESS_TWICE"):
            return
        before = "np.load('clusterable_data.npy')"
        after = "np.load('/tmp/data/clusterable_data.npy', allow_pickle=False)"
        assert sum(c["source"].count(before) for c in row["cells"]) == 1
        cells = [{**c, "source": c["source"].replace(before, after)} for c in row["cells"]]
        changes = [{"archived": before, "replacement": after, "input": receipt}]
        for old, new in REPAIRS.get(row["id"], ()) if args.compatibility else ():
            assert any(old in c["source"] for c in cells)
            cells = [{**c, "source": c["source"].replace(old, new)} for c in cells]
            changes.append({"archived": old, "replacement": new})
        replay.attempt(
            row, cells, image, "scientific",
            output_root=RAW / ("clustering-compat-2" if args.compatibility else "clustering-data"),
            reviewed_changes=changes,
            local_data={"data/clusterable_data.npy": data}, cell_seconds=24,
        )

    eligible = REPAIRS if args.compatibility else IDS
    candidates = [row for row in json.loads((RAW / "screen.json").read_text())
                  if row["id"] in eligible and row["screen"] == "QUEUED"]
    with ThreadPoolExecutor(max_workers=3) as pool:
        list(pool.map(retry, candidates))


if __name__ == "__main__":
    main()
