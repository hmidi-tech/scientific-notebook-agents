"""Replay curriculum examples with byte-identical cached Iris and Tips inputs."""

import hashlib
import json

from recover import HERE, RAW, environment_receipt, replay

REPOSITORY = "GWC-DCMB/curriculum-notebooks"
REVISION = "949d1e4ce31df2659fdf0d6ecdbc20921b0afa33"
ORIGINAL_URL = f"https://raw.githubusercontent.com/{REPOSITORY}/master/"
INPUTS = {
    "iris.csv": "9cc1c345c71bcc9b486b74cbf6063fa66f4bb5e0f603a4b3c3471ec2e5e8e355",
    "tips.csv": "e54cc4d2ce1bff65d32ca60b3e4b802e06bde1d7e7caf6f796f6bf7370e863b0",
}


def main():
    environment = environment_receipt("extended")
    image = replay.docker("image", "inspect", "--format", "{{.Id}}", environment["tag"]).strip()
    if image != environment["image_id"]:
        raise ValueError("Unexpected local runtime")
    receipts = {}
    cache = replay.RAW / "inputs" / "seaborn"
    for name, checksum in INPUTS.items():
        if hashlib.sha256((cache / name).read_bytes()).hexdigest() != checksum:
            raise ValueError(f"Cached curriculum input has changed: {name}")
        receipts[name] = {
            "pinned_url": f"https://raw.githubusercontent.com/{REPOSITORY}/{REVISION}/SampleData/{name}",
            "sha256": checksum,
            "equivalence": "Byte-identical to the reviewed seaborn cache",
        }
    replay.dump(HERE / "curriculum-inputs.json", receipts)
    rows = json.loads((RAW / "screen.json").read_text())
    for row in rows:
        if row["repository"] != REPOSITORY or row["revision"] != REVISION or row["screen"] != "QUEUED":
            continue
        previous = RAW / "extended" / "attempts/scientific" / f"{row['id']}.json"
        if not previous.exists() or json.loads(previous.read_text())["status"] != "UNRESOLVED_HEADLESS":
            continue
        source = "\n".join(cell["source"] for cell in row["cells"])
        datasets = [name for name in INPUTS if f"SampleData/{name}" in source]
        if not datasets or ORIGINAL_URL not in source:
            continue
        replacement = "data/"
        cells = [{**cell, "source": cell["source"].replace(ORIGINAL_URL, replacement)
                  .replace("SampleData/", "")} for cell in row["cells"]]
        replay.attempt(
            row, cells, image, "scientific", output_root=RAW / "curriculum",
            local_data={f"data/{name}": (cache / name).read_bytes() for name in datasets},
            reviewed_changes=[{"archived": ORIGINAL_URL, "replacement": replacement,
                               "paths": {name: receipts[name] for name in datasets}}],
        )


if __name__ == "__main__":
    main()
