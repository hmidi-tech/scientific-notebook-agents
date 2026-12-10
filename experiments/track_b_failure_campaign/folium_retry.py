"""Replay the Folium state-map notebooks with pinned local example inputs."""

import argparse
import hashlib
import json
from concurrent.futures import ThreadPoolExecutor

from recover import RAW, environment_receipt, replay

IDS = {24585, 24599, 24602, 24613}
REVISION = "32d65f4c7ad52ca33a551d6cb1894a777cac4601"
ORIGINAL_ROOT = "https://raw.githubusercontent.com/python-visualization/folium/main/examples/data"
LOCAL_ROOT = "/tmp/data/folium"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--tile-provider", action="store_true")
    mode.add_argument("--jenks", action="store_true")
    args = parser.parse_args()
    ids = IDS
    output = RAW / "folium-inputs-replay"
    if args.tile_provider:
        ids = {24613}
        output = RAW / "folium-tiles"
    if args.jenks:
        ids = {24585}
        output = RAW / "folium-jenks"
    environment = environment_receipt("spatial-analysis")
    image = replay.docker("image", "inspect", "--format", "{{.Id}}", environment["tag"]).strip()
    if image != environment["image_id"]:
        raise ValueError("Unexpected Folium image")
    cache = RAW / "folium-inputs"
    receipts = json.loads((cache / "inputs.json").read_text())
    rows = json.loads((RAW / "screen.json").read_text())

    def retry(row):
        source = "\n".join(cell["source"] for cell in row["cells"])
        files = {}
        for name, evidence in receipts.items():
            if name in source:
                data = (cache / name).read_bytes()
                if hashlib.sha256(data).hexdigest() != evidence["sha256"]:
                    raise ValueError(f"Unexpected Folium input: {name}")
                files[f"data/folium/{name}"] = data
        changes = [{"archived": ORIGINAL_ROOT, "replacement": LOCAL_ROOT, "files": receipts}]
        cells = []
        for cell in row["cells"]:
            source = cell["source"].replace(ORIGINAL_ROOT, LOCAL_ROOT)
            old = "requests.get(us_states).text"
            if old in source:
                new = "Path(us_states).read_text(encoding='utf-8')"
                source = "from pathlib import Path\n" + source.replace(old, new)
                changes.append({"archived": old, "replacement": new, "cell": cell["index"]})
            old_tiles = 'tiles="Stamen Toner"'
            if args.tile_provider and old_tiles in source:
                new_tiles = "tiles=tile_providers.Stadia.StamenToner"
                source = "import xyzservices.providers as tile_providers\n" + source.replace(old_tiles, new_tiles)
                changes.append({
                    "archived": old_tiles, "replacement": new_tiles, "cell": cell["index"],
                    "verification_scope": "Map HTML and overlay construction; remote tiles are not fetched",
                    "provider_migration": "https://docs.stadiamaps.com/guides/migrating-from-stamen-map-tiles/",
                })
            if args.jenks and "use_jenks=True," in source:
                old_jenks = "use_jenks=True,"
                new_jenks = "bins=jenks_edges,"
                source = (
                    "from mapclassify import FisherJenks\n"
                    "jenks_values = labor_force[clf].to_numpy()\n"
                    "jenks_edges = np.r_[jenks_values.min(), FisherJenks(jenks_values, k=6).bins]\n"
                    + source.replace(old_jenks, new_jenks)
                )
                changes.append({
                    "archived": old_jenks, "replacement": new_jenks, "cell": cell["index"],
                    "classification": "Six Fisher-Jenks classes on the archived labor-force data",
                    "reference": "https://pysal.org/mapclassify/generated/mapclassify.FisherJenks.html",
                })
            cells.append({**cell, "source": source})
        replay.attempt(
            row, cells, image, "scientific", output_root=output,
            local_data=files, reviewed_changes=changes,
        )

    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(retry, [row for row in rows if row["id"] in ids
                              and row["revision"] == REVISION and row["screen"] == "QUEUED"]))


if __name__ == "__main__":
    main()
