"""Route two archived Xarray tutorial inputs to the pinned NetCDF file."""

import argparse
import hashlib
import json

from recover import RAW, WEATHER_RETRIES, environment_receipt, replay

FILE = "air_temperature.nc"
INPUT = {
    "url": (
        "https://raw.githubusercontent.com/pydata/xarray-data/"
        "a35297e9da2cc99c811014f0c8a4297345a5c28d/air_temperature.nc"
    ),
    "sha256": "c606b89c35970a2983b914b76df4adbb409003ef34aa7cfd7f582e41f307482b",
    "bytes": 7751328,
    "source": "NCEP/NCAR Reanalysis, distributed as a tutorial subset by Xarray",
    "citation": "https://psl.noaa.gov/data/gridded/data.ncep.reanalysis.html",
}
REPLACEMENTS = {
    "xr.tutorial.load_dataset('air_temperature')": (
        "xr.load_dataset('/tmp/data/air_temperature.nc')"
    ),
    'xr.tutorial.open_dataset("air_temperature")': (
        'xr.open_dataset("/tmp/data/air_temperature.nc")'
    ),
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rasm", action="store_true")
    args = parser.parse_args()
    environment = environment_receipt("climate" if args.rasm else "statistics")
    image = replay.docker("image", "inspect", "--format", "{{.Id}}", environment["tag"]).strip()
    if image != environment["image_id"]:
        raise ValueError("Unexpected weather image")
    data = (RAW / "weather" / FILE).read_bytes()
    if len(data) != INPUT["bytes"] or hashlib.sha256(data).hexdigest() != INPUT["sha256"]:
        raise ValueError("Weather input differs from the pinned source")
    files = {f"data/{FILE}": data}
    replacements = {old: (new, INPUT) for old, new in REPLACEMENTS.items()}
    if args.rasm:
        rasm = (RAW / "weather/rasm.nc").read_bytes()
        receipt = json.loads((RAW / "weather/rasm-input.json").read_text())
        if len(rasm) != receipt["bytes"] or hashlib.sha256(rasm).hexdigest() != receipt["sha256"]:
            raise ValueError("RASM input differs from the pinned source")
        files["data/rasm.nc"] = rasm
        replacements['xr.tutorial.open_dataset("rasm")'] = (
            'xr.open_dataset("/tmp/data/rasm.nc")', receipt,
        )
    rows = json.loads((RAW / "screen.json").read_text())
    for row in rows:
        if row["id"] not in WEATHER_RETRIES or row["screen"] != "QUEUED":
            continue
        if args.rasm and row["id"] != 20524:
            continue
        cells = row["cells"]
        changes = []
        for old, (new, receipt) in replacements.items():
            if any(old in cell["source"] for cell in cells):
                cells = [{**c, "source": c["source"].replace(old, new)} for c in cells]
                changes.append({"archived": old, "replacement": new, "data_source": receipt})
        if changes:
            replay.attempt(
                row, cells, image, "scientific",
                output_root=RAW / ("weather-rasm" if args.rasm else "weather"),
                reviewed_changes=changes, local_data=files,
            )


if __name__ == "__main__":
    main()
