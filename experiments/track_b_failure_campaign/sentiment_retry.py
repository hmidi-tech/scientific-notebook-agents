"""Replay the Udacity sentiment examples against their archived course files."""

import argparse
import json

from recover import HERE, RAW, replay

IDS = {16310, 16311}
REVISION = "6d8bdf6596a1243cf95981ccc815e4ab49bf5cc8"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--long-run", action="store_true")
    parser.add_argument("--compatibility", action="store_true")
    args = parser.parse_args()
    environment = json.loads((HERE / "sentiment-assets-receipt.json").read_text())
    image = replay.docker("image", "inspect", "--format", "{{.Id}}", environment["tag"]).strip()
    if image != environment["image_id"]:
        raise ValueError("Unexpected sentiment image")
    for row in json.loads((RAW / "screen.json").read_text()):
        if row["id"] not in IDS or row["revision"] != REVISION or row["screen"] != "QUEUED":
            continue
        if (args.long_run or args.compatibility) and row["id"] != 16311:
            continue
        cells = row["cells"]
        changes = []
        for filename, receipt in environment["files"].items():
            if filename.endswith(".png"):
                before = repr(filename)
                after = repr(f"/opt/recovery-inputs/sentiment/{filename}")
            else:
                before = f"open('{filename}','r')"
                after = f"open('/opt/recovery-inputs/sentiment/{filename}','r')"
            if any(before in c["source"] for c in cells):
                cells = [{**c, "source": c["source"].replace(before, after)} for c in cells]
                changes.append({"archived": before, "replacement": after, "input": receipt})
        if args.compatibility:
            for before, after in (
                ("density=True, bins=100, normed=True", "density=True, bins=100"),
                ("tsne.fit_transform(vectors_list)", "tsne.fit_transform(np.asarray(vectors_list))"),
            ):
                assert any(before in c["source"] for c in cells)
                cells = [{**c, "source": c["source"].replace(before, after)} for c in cells]
                changes.append({"archived": before, "replacement": after})
        variant = "sentiment-long" if args.long_run else "sentiment-assets"
        if args.compatibility:
            variant = "sentiment-compat"
        longer = args.long_run or args.compatibility
        replay.attempt(
            row, cells, image, "scientific",
            output_root=RAW / variant,
            reviewed_changes=changes, cell_seconds=90 if longer else 24,
            container_seconds=230 if longer else None,
        )


if __name__ == "__main__":
    main()
