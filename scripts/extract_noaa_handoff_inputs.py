"""Project checksum-pinned NOAA NetCDF subsets in the existing climate image."""

import argparse
import base64
import hashlib
import io
import json
import zipfile
from pathlib import Path

from experiments.track_b_recovery_estimate.replay import isolated_run

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data/raw/track-b-noaa"
IMAGE_ID = "sha256:7d956f310d2e0fa23682cb62c48e7fee09ceec555bec773c1f2e6fd0043c0d41"
COMMIT = "a35297e9da2cc99c811014f0c8a4297345a5c28d"
AIR_SHA = "c606b89c35970a2983b914b76df4adbb409003ef34aa7cfd7f582e41f307482b"
OCEAN_SHA = "2ae53611d00069440641ad8ec36b216c9f543462161ae86589723c9d19ff90c6"
OCEAN_GIT_BLOB = "03a5d99552390abf2f4d7ffe6e6fb8999ba081fe"
GPCP_SHA = "f82d867432102665f9203ba01ef367c68463a37b81c23917f940dd1d8ccb8027"

EXTRACT = r"""
import base64
import csv
import io
import json
import zipfile
from collections import defaultdict, deque

import netCDF4
import numpy as np


def sample_tiles(candidates, latitudes, longitudes, start, count):
    strata = defaultdict(list)
    for i, j in candidates:
        lat = (latitudes[i] + latitudes[i+1]) / 2
        lon = (longitudes[j] + longitudes[j+1]) / 2
        band = (int((lat + 90) // 20), int(lon // 30))
        distance = abs(lat - (band[0] * 20 - 80)) + abs(lon - (band[1] * 30 + 15))
        strata[band].append((distance, i, j))
    groups = deque(deque(sorted(strata[key])) for key in sorted(strata))
    selected = []
    while groups and len(selected) < start + count:
        group = groups.popleft()
        _, i, j = group.popleft()
        selected.append((i, j))
        if group:
            groups.append(group)
    return sorted(selected[start:])


def recover(payload):
    raw = base64.b64decode(payload["data"], validate=True)
    kind = payload["kind"]
    sea = kind.startswith("ocean")
    rain = kind == "precipitation"
    var = "sst" if sea else "precip" if rain else "air"
    with netCDF4.Dataset("source.nc", mode="r", memory=raw) as source:
        values = source[var]
        if values.dimensions != ("time", "lat", "lon"):
            raise ValueError("Unexpected dimension order")
        time = source["time"]
        dates = netCDF4.num2date(time[:], time.units, getattr(time, "calendar", "standard"))
        labels = [value.isoformat()[:7 if sea or rain else 13] for value in dates]
        latitudes = np.array(source["lat"][:], dtype=float)
        longitudes = np.array(source["lon"][:], dtype=float)
        expected_shape = (89, 180) if sea else (72, 144) if rain else (25, 53)
        if (latitudes.size, longitudes.size) != expected_shape or len(set(labels)) != len(labels):
            raise ValueError("Unexpected domain or duplicate timestamps")
        reversed_latitude = rain and (np.diff(latitudes) > 0).all()
        if reversed_latitude:
            latitudes = latitudes[::-1]
        if not ((np.diff(latitudes) < 0).all() and (np.diff(longitudes) > 0).all()):
            raise ValueError("Unexpected coordinate order")
        if sea and values.units == "degC":
            value_array = np.asarray(np.ma.filled(values[:], np.nan), dtype=float)
            validity = np.isfinite(value_array).all(axis=0) & (np.ptp(value_array, axis=0) > 0)
            scale = 1000
            coordinate_pairs = [
                (i, j) for i in range(0, len(latitudes) - 1, 2)
                for j in range(0, len(longitudes) - 1, 2)
                if np.max(np.abs(latitudes[i:i+2])) <= 72 and validity[i:i+2, j:j+2].all()
            ]
            start, count = (200, 500) if kind == "ocean-extension" else (0, 200)
            points = sample_tiles(coordinate_pairs, latitudes, longitudes, start, count)
        elif rain and values.units in {"mm/day", "mm d-1"}:
            retained = [i for i, date in enumerate(labels) if "1981-01" <= date <= "2024-12"]
            labels = [labels[i] for i in retained]
            required = [f"{year}-{m:02d}" for year in range(1981, 2025) for m in range(1, 13)]
            if labels != required:
                raise ValueError("Unexpected GPCP monthly coverage")
            value_array = np.asarray(np.ma.filled(values[retained, :, :], np.nan), dtype=float)
            if reversed_latitude:
                value_array = value_array[:, ::-1, :]
            validity = np.isfinite(value_array).all(axis=0) & (value_array >= 0).all(axis=0)
            validity &= np.ptp(value_array, axis=0) > 0
            scale = 1000
            coordinate_pairs = [
                (i, j) for i in range(0, len(latitudes) - 1, 2)
                for j in range(0, len(longitudes) - 1, 2)
                if np.max(np.abs(latitudes[i:i+2])) < 75 and validity[i:i+2, j:j+2].all()
            ]
            points = sample_tiles(coordinate_pairs, latitudes, longitudes, 0, 500)
        elif not (sea or rain) and values.units == "degK" and float(values.scale_factor) == 0.01:
            values.set_auto_maskandscale(False)
            value_array = values[:].astype(np.int32) - 27315
            if not ((-10000 < value_array).all() and (value_array < 6500).all()):
                raise ValueError("Invalid encoded air temperatures")
            scale = 100
            points = coordinate_pairs = [
                (i, j) for i in range(0, len(latitudes) - 1, 2)
                for j in range(0, len(longitudes) - 1, 2)
            ]
        else:
            raise ValueError(f"Unexpected {var} units or metadata")
        source_attributes = {name: str(source.getncattr(name)) for name in
                             ("title", "dataset_title", "version", "data_modified")
                             if name in source.ncattrs()}

    buffer = io.BytesIO()
    tiles = []
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED, compresslevel=3) as output:
        def write(name, contents):
            if kind in {"ocean-extension", "precipitation"}:
                output.writestr(zipfile.ZipInfo(name), contents, compress_type=zipfile.ZIP_DEFLATED)
            else:
                output.writestr(name, contents)

        for i, j in points:
            array = value_array[:, i:i+2, j:j+2].reshape(len(labels), 4)
            if sea or rain:
                array = np.rint(array * scale).astype(np.int32)
            key = f"tile_{i:02d}_{j:03d}"
            table = io.StringIO(newline="")
            writer = csv.writer(table, lineterminator="\n")
            writer.writerow(["time", "nw", "ne", "sw", "se"])
            writer.writerows((label, *row) for label, row in zip(labels, array, strict=True))
            write(key + ".csv", table.getvalue())
            tiles.append({"key": key, "index": [i, j], "latitudes": latitudes[i:i+2].tolist(),
                          "longitudes": longitudes[j:j+2].tolist()})
        write("tiles.json", json.dumps({
            "kind": payload["kind"], "grid_shape": list(expected_shape), "candidate_tiles": len(coordinate_pairs),
            "source_period": [labels[0], labels[-1]], "rows_per_tile": len(labels),
            "units_per_measurement": scale, "source_attributes": source_attributes, "tiles": tiles,
        }))
    return {"status": "EXTRACTED", "archive": base64.b64encode(buffer.getvalue()).decode()}
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("kind", choices=("air", "ocean", "ocean-extension", "precipitation"))
    args = parser.parse_args()
    if args.kind == "air":
        origin = RAW.parent / "track-b-failure-campaign/weather/air_temperature.nc"
        digest = AIR_SHA
    elif args.kind.startswith("ocean"):
        origin = RAW / "ersstv5.nc"
        digest = OCEAN_SHA
    else:
        origin = RAW / "gpcp-precip.mon.mean.nc"
        digest = GPCP_SHA
    raw = origin.read_bytes()
    if hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError("NetCDF input hash mismatch")
    if args.kind.startswith("ocean"):
        git_header = f"blob {len(raw)}\0".encode()
        if len(raw) != 19_018_028 or hashlib.sha1(git_header + raw).hexdigest() != OCEAN_GIT_BLOB:
            raise ValueError("ERSST input differs from the pinned Git blob")
    destination = RAW / f"{args.kind}-tiles.zip"
    if destination.exists():
        parser.error("Tile archive already exists")
    result = isolated_run(IMAGE_ID, {"mode": "repair", "source": EXTRACT, "inputs": {
        "data": base64.b64encode(raw).decode(), "kind": args.kind,
    }}, container_seconds=40)
    if result.get("status") != "EXTRACTED":
        raise RuntimeError(f"NOAA projection failed: {result.get('status')}")
    data = base64.b64decode(result["archive"], validate=True)
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        metadata = json.loads(archive.read("tiles.json"))
        if archive.testzip() is not None:
            raise ValueError("Invalid projection archive")
        names = {item["key"] + ".csv" for item in metadata["tiles"]}
        if {*names, "tiles.json"} != set(archive.namelist()) or len(names) != len(metadata["tiles"]):
            raise ValueError("Projection archive has unexpected members")
    destination.write_bytes(data)
    print(json.dumps({k: v for k, v in metadata.items() if k != "tiles"}))
    print(len(metadata["tiles"]), "tiles", hashlib.sha256(data).hexdigest())


if __name__ == "__main__":
    main()
