"""Remove Lcapy's external importlib requirement for the Python 3.12 image."""

import argparse
import base64
import csv
import hashlib
import io
import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("build_context", type=Path)
    args = parser.parse_args()
    context = args.build_context
    wheel, = (context / "wheels").glob("lcapy-1.26-*.whl")
    source = json.loads((context / "wheels.json").read_text())["lcapy"]
    original_sha256 = hashlib.sha256(wheel.read_bytes()).hexdigest()
    if original_sha256 != source["sha256"]:
        raise ValueError("Lcapy source wheel differs from the PyPI release")
    with ZipFile(wheel) as package:
        files = {name: package.read(name) for name in package.namelist()}
    metadata, = (name for name in files if name.endswith(".dist-info/METADATA"))
    record, = (name for name in files if name.endswith(".dist-info/RECORD"))
    obsolete = b"Requires-Dist: importlib\n"
    if files[metadata].count(obsolete) != 1:
        raise ValueError("Expected one unqualified importlib dependency")
    files[metadata] = files[metadata].replace(obsolete, b"")
    listing = io.StringIO(newline="")
    writer = csv.writer(listing, lineterminator="\n")
    for name, data in files.items():
        if name == record:
            continue
        digest = base64.urlsafe_b64encode(hashlib.sha256(data).digest()).rstrip(b"=").decode()
        writer.writerow((name, f"sha256={digest}", len(data)))
    writer.writerow((record, "", ""))
    files[record] = listing.getvalue().encode()
    patched = wheel.with_suffix(".tmp")
    with ZipFile(patched, "w", compression=ZIP_DEFLATED) as package:
        for name, data in files.items():
            package.writestr(name, data)
    patched_sha256 = hashlib.sha256(patched.read_bytes()).hexdigest()
    patched.replace(wheel)
    lock = context / "environment.lock"
    lock.write_text(lock.read_text().replace(original_sha256, patched_sha256))
    (context / "lcapy-metadata-repair.json").write_text(json.dumps({
        "source_sha256": original_sha256, "patched_sha256": patched_sha256,
        "change": "Removed the external importlib requirement. Python 3.12 provides importlib.",
    }, indent=2) + "\n")


if __name__ == "__main__":
    main()
