"""Restore checksum-pinned templates from the private D3-Gym creation archive."""

import argparse
import hashlib
import json
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FACTORY = ROOT / "experiments/zenodo_task_handoff"
RECEIPT = ROOT / "reports/d3-generation-validation-20261208.json"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("creation_archive", type=Path)
    args = parser.parse_args()
    templates = json.loads(RECEIPT.read_text())["private_reference_templates"]
    with zipfile.ZipFile(args.creation_archive) as archive:
        contents = {}
        for name, receipt in templates.items():
            data = archive.read(receipt["member"])
            if hashlib.sha256(data).hexdigest() != receipt["sha256"]:
                raise ValueError(f"Reference template differs from the receipt: {name}")
            target = FACTORY / name
            if target.exists() and target.read_bytes() != data:
                raise FileExistsError(f"Refusing to replace a different template: {name}")
            contents[target] = data
    for target, data in contents.items():
        if not target.exists():
            with target.open("xb") as output:
                output.write(data)
    print(f"Restored or verified {len(contents)} local curator reference templates.")


if __name__ == "__main__":
    main()
