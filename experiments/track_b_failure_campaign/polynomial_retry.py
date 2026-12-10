"""Retry unresolved polynomial examples with a compatible LassoLars call."""

import argparse
import json
from concurrent.futures import ThreadPoolExecutor

from recover import HERE, RAW, replay


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--with-directions", action="store_true")
    parser.add_argument("--headless", action="store_true")
    args = parser.parse_args()
    variant = "polynomial-data" if args.with_directions or args.headless else "polynomial-compat"
    environment = json.loads((HERE / f"{variant}-receipt.json").read_text())
    image = replay.docker("image", "inspect", "--format", "{{.Id}}", environment["tag"]).strip()
    if image != environment["image_id"]:
        raise ValueError("Unexpected polynomial compatibility image")
    rows = json.loads((RAW / "screen.json").read_text())
    pending = []
    for row in rows:
        if row["repository"] != "konstantinweise/pygpc" or row["screen"] != "QUEUED":
            continue
        if args.headless and row["id"] != 21919:
            continue
        path = RAW / "polynomial/attempts/scientific" / f"{row['id']}.json"
        if not path.is_file():
            continue
        outcome = json.loads(path.read_text())
        previous = RAW / "polynomial-compat/attempts/scientific" / path.name
        if args.with_directions and previous.is_file():
            outcome = json.loads(previous.read_text())
        if outcome["status"] != "PASSED_HEADLESS_TWICE":
            pending.append(row)

    def retry(row):
        cells = row["cells"]
        changes = [environment["compatibility"]]
        output = RAW / variant
        if args.headless:
            before, after = 'matplotlib.use("Qt5Agg")', 'matplotlib.use("Agg")'
            assert sum(c["source"].count(before) for c in cells) == 1
            cells = [{**c, "source": c["source"].replace(before, after)} for c in cells]
            changes.append({"archived": before, "replacement": after})
            output = RAW / "polynomial-ui"
        replay.attempt(
            row, cells, image, "scientific", output_root=output,
            reviewed_changes=changes, cell_seconds=24,
        )

    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(retry, pending))


if __name__ == "__main__":
    main()
