"""Build, validate and package NOAA diagnostic tasks with distinct geographic inputs."""

import argparse
import csv
import io
import hashlib
import json
import subprocess
import tempfile
import zipfile
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from fractions import Fraction
from math import sqrt
from pathlib import Path

from scripts.build_zenodo_task_handoff import (
    DATA_PATH, FACTORY, IMAGE_ID, IMAGE_TAG, ROOT, docker, encoded, isolated_run, pack, sha,
    stage_task, write_file,
)
from scripts.extract_noaa_handoff_inputs import (
    AIR_SHA, COMMIT, GPCP_SHA, IMAGE_ID as EXTRACT_IMAGE_ID, OCEAN_GIT_BLOB, OCEAN_SHA, RAW,
)
from scripts import noaa_precipitation_oracle

TILE_CONTENT_HASHES = {
    "air": "6063bd286fe58004cc74e042ed5f93f98201895eb6a1422ad32ca61f39a33bf5",
    "ocean": "dbecf09dc08ced50c21ca727519d57eca444325e4eb2b9f58e0a93bfcbe799d6",
    "ocean-extension": "6c57e864f0ad9fc5e8a43cc8df4b858cc803374b419d89ca80f3a7b3e4d90069",
    "precipitation": "8c76c8cf4b2f95604517371264321631528318e114bd717f80d342c3a2f295fc",
}
# Byte hashes of the tile archives used by build_climate_diagnostics_tasks, which
# reuses one recorded snapshot. New builds here verify TILE_CONTENT_HASHES instead.
ARCHIVE_HASHES = {
    "air": "7f2cda855a985caf851f920013af45f14ca527b51723d1d6335060c970d17e23",
    "ocean": "3c5c00c80cf935a8bbf2ebf9767b41c6a602bd6dc62f1ae93a96c0e09a4063b2",
    "ocean-extension": "106a4e69a77b4b1166a3a15f9b5b22edc8465b9c91a06e51bbb60c29590d7a1b",
    "precipitation": "8bc68e6e429ef779a9933755e8f8b47435217fd9b3652146e704f39044e43b5e",
}
ROOT_URL = f"https://raw.githubusercontent.com/pydata/xarray-data/{COMMIT}/"
DATA_SOURCES = {
    "air": {
        "sha256": AIR_SHA, "bytes": 7_751_328, "url": ROOT_URL + "air_temperature.nc",
        "terms_url": "https://www.psl.noaa.gov/disclaimer/",
        "license": "US_GOVERNMENT_PUBLIC_DOMAIN",
        "citation": "Kalnay et al. (1996), The NCEP/NCAR 40-Year Reanalysis Project.",
        "acknowledgement": "NCEP-NCAR Reanalysis 1 data provided by the NOAA PSL, Boulder, "
                           "Colorado, USA, from their website at https://psl.noaa.gov.",
        "product_url": "https://psl.noaa.gov/data/gridded/data.ncep.reanalysis.html",
        "source_notebook_id": 20524,
        "related_workflow": "https://github.com/holoviz/holoviews/blob/"
                            "8b6296641bfe1bbbc5a951368e0e4b6a046bd31a/"
                            "examples/user_guide/09-Gridded_Datasets.ipynb",
    },
    "ocean": {
        "sha256": OCEAN_SHA, "git_blob_sha1": OCEAN_GIT_BLOB, "bytes": 19_018_028,
        "url": ROOT_URL + "ersstv5.nc", "license": "NOAA_NCEI_DATA_WITH_CITATION",
        "terms_url": "https://www.ncei.noaa.gov/access/metadata/landing-page/bin/iso"
                     "?id=gov.noaa.ncdc:C00927#constraints",
        "citation": "Huang et al. (2017), NOAA Extended Reconstructed Sea Surface Temperature "
                    "(ERSST), Version 5, NOAA NCEI, doi:10.7289/V5T72FNM.",
        "article": "https://doi.org/10.1175/JCLI-D-16-0836.1",
        "product_url": "https://www.ncei.noaa.gov/products/extended-reconstructed-sst",
        "accessed": "2026-12-08", "source_notebook_id": None,
        "related_workflow": "https://tutorial.xarray.dev/fundamentals/03.1_computation_with_xarray.html",
    },
    "precipitation": {
        "sha256": GPCP_SHA, "bytes": 20_357_627, "version": "2.3",
        "url": "https://downloads.psl.noaa.gov/Datasets/gpcp/precip.mon.mean.nc",
        "snapshot_last_modified": "2026-11-11", "accessed": "2026-12-08",
        "license": "NOAA_CDR_OPEN_DATA",
        "terms_url": "https://www.ncei.noaa.gov/pub/data/sds/cdr/CDRs/"
                     "Precipitation_GPCP-Monthly/UseAgreement_01B-34.pdf",
        "citation": "Adler, Sapiano, Wang and NOAA CDR Program (2016), NOAA Climate Data Record "
                    "of Precipitation – GPCP Monthly, Version 2.3, doi:10.7289/V56971M6.",
        "acknowledgement": "GPCP data provided by NOAA PSL, Boulder, Colorado, USA.",
        "product_url": "https://www.ncei.noaa.gov/products/climate-data-records/precipitation-gpcp-monthly",
        "source_notebook_id": None,
    },
}
FAMILIES = {
    "air": ("diurnal_range", "horizontal_contrast", "cool_spell", "persistence"),
    "ocean": ("ocean_seasons", "ocean_trend", "ocean_anomalies"),
    "precipitation": tuple(noaa_precipitation_oracle.INSTRUCTIONS),
}
FAMILIES["ocean-extension"] = FAMILIES["ocean"]
INSTRUCTIONS = {
    "diurnal_range": (
        "For each UTC day and grid point, calculate the maximum minus the minimum of the four "
        "six-hourly samples. Pool these four daily ranges per day by calendar month number across "
        "both years. Return one row per month in ascending order with integer month, integer days "
        "(the number of UTC days for that month number), and numeric mean_sampled_range_c."
    ),
    "horizontal_contrast": (
        "At each timestamp, subtract the mean southern temperature from the mean northern "
        "temperature, and subtract the mean western temperature from the mean eastern temperature. "
        "For each year-month in chronological order, return month (YYYY-MM), north_minus_south_c "
        "and east_minus_west_c (the two signed time averages), and integer zonal_dominant_samples "
        "(count samples where the east-west contrast exceeds the north-south contrast in absolute value)."
    ),
    "cool_spell": (
        "Form each UTC day's mean of its 16 readings. For each calendar month, calculate "
        "the median daily mean in that month of 2013, averaging the two middle values when "
        "necessary. In the corresponding month of 2014, count days strictly below that baseline "
        "and find the longest consecutive run of such days within that month. Return monthly "
        "rows in ascending order with integer month, numeric baseline_median_c, integer cool_days "
        "and integer longest_cool_spell_days. Use zero for the longest run if none qualify."
    ),
    "persistence": (
        "Take the arithmetic mean across the four grid points at every timestamp. At every 2014 "
        "timestamp compare this target with two persistence forecasts: the mean six hours before "
        "and the mean 24 hours before. Predictions at the start of 2014 may use the supplied "
        "2013 history. Group errors by UTC calendar quarter. Return rows in ascending quarter "
        "order with integer quarter and samples, and numeric six_hour_mae_c, daily_mae_c, "
        "six_hour_rmse_c and daily_rmse_c. Use the number of errors as the denominator for both metrics."
    ),
    "ocean_seasons": (
        "Compute the four-point mean sea surface temperature each month. Separately for "
        "1970–1995 and 1996–2021 inclusive, pool monthly means by calendar month number and average "
        "them without day weighting. Return two rows in period order with integer start_year, "
        "integer coolest_month and warmest_month, and numeric seasonal_range_c (the difference "
        "between these climatological monthly means). Use the earliest month on ties."
    ),
    "ocean_trend": (
        "Compute each year's arithmetic mean across the 12 months and the four grid points. "
        "Fit ordinary least squares with an intercept to the annual means against calendar year "
        "for 1970–2021, 1970–1995, and 1996–2021 inclusive. Return those three rows in that order "
        "with integer start_year and end_year, numeric degrees_c_per_decade (10 times slope), "
        "and numeric residual_rmse_c (in-sample root mean squared residual with n in the denominator)."
    ),
    "ocean_anomalies": (
        "Use the arithmetic mean of the four grid points at each timestamp. Compute a separate "
        "1971–2000 baseline mean for each calendar month. Subtract that baseline from the matched "
        "calendar month in 2001–2021. For each year in chronological order return integer year, "
        "numeric mean_anomaly_c (average of its 12 monthly anomalies), integer months_above_one_c "
        "(strictly above +1 °C), and integer longest_warm_spell_months (longest consecutive "
        "run of qualifying months within the year, zero if none)."
    ),
}


def maximum_run(flags):
    best = current = 0
    for flag in flags:
        current = (current + 1) if flag else 0
        best = max(best, current)
    return best


def exact_trend(annual, scale):
    result = []
    for start, stop in ((1970, 2021), (1970, 1995), (1996, 2021)):
        x = list(range(start, stop + 1))
        y = [annual[year] for year in x]
        n = len(x)
        xy = n * sum(a * b for a, b in zip(x, y, strict=True)) - sum(x) * sum(y)
        xx = n * sum(a * a for a in x) - sum(x) ** 2
        yy = n * sum(b * b for b in y) - sum(y) ** 2
        # Raw moment identities compute least squares in integer measurement units.
        slope = Fraction(xy, xx * 48 * scale)
        residual_variance = Fraction(yy * xx - xy ** 2, xx * (n * 48 * scale) ** 2)
        result.append({"start_year": start, "end_year": stop,
                       "degrees_c_per_decade": float(10 * slope),
                       "residual_rmse_c": sqrt(residual_variance)})
    return result


def ocean_oracle(family, rows, scale):
    matrix = {(int(label[:4]), int(label[5:7])): sum(values) for label, values in rows}
    if family == "ocean_trend":
        annual = {year: sum(matrix[year, month] for month in range(1, 13))
                  for year in range(1970, 2022)}
        return exact_trend(annual, scale)
    if family == "ocean_seasons":
        result = []
        for start, stop in ((1970, 1995), (1996, 2021)):
            sums = [sum(matrix[year, month] for year in range(start, stop + 1))
                    for month in range(1, 13)]
            result.append({"start_year": start, "coolest_month": sums.index(min(sums)) + 1,
                           "warmest_month": sums.index(max(sums)) + 1,
                           "seasonal_range_c": (max(sums) - min(sums)) / (26 * 4 * scale)})
        return result
    baseline = {month: Fraction(sum(matrix[year, month] for year in range(1971, 2001)), 30)
                for month in range(1, 13)}
    result = []
    for year in range(2001, 2022):
        delta = [(matrix[year, month] - baseline[month]) / (4 * scale) for month in range(1, 13)]
        flags = [value > 1 for value in delta]
        result.append({"year": year, "mean_anomaly_c": float(sum(delta) / 12),
                       "months_above_one_c": sum(flags), "longest_warm_spell_months": maximum_run(flags)})
    return result


def air_oracle(family, rows, scale):
    sums = [sum(cells) for _, cells in rows]
    if family == "persistence":
        start = next(i for i, (label, _) in enumerate(rows) if label.startswith("2014"))
        result = []
        last = start
        for quarter, days in enumerate((90, 91, 92, 92), 1):
            stop = last + days * 4
            record = {"quarter": quarter, "samples": stop - last}
            for name, lag in (("six_hour", 1), ("daily", 4)):
                errors = [abs(sums[i] - sums[i-lag]) for i in range(last, stop)]
                record[f"{name}_mae_c"] = sum(errors) / (len(errors) * 4 * scale)
                record[f"{name}_rmse_c"] = sqrt(Fraction(sum(e*e for e in errors), len(errors))) / (4*scale)
            result.append(record)
            last = stop
        return result
    if family == "horizontal_contrast":
        count, north, east, zonal = (defaultdict(int) for _ in range(4))
        for label, (nw, ne, sw, se) in rows:
            key = label[:7]
            meridional = (nw - sw) + (ne - se)
            longitudinal = (ne - nw) + (se - sw)
            count[key] += 1
            north[key] += meridional
            east[key] += longitudinal
            zonal[key] += abs(longitudinal) > abs(meridional)
        return [{"month": key, "north_minus_south_c": north[key] / (2 * count[key] * scale),
                 "east_minus_west_c": east[key] / (2 * count[key] * scale),
                 "zonal_dominant_samples": zonal[key]} for key in sorted(count)]
    daily = defaultdict(list)
    for start in range(0, len(rows), 4):
        label = rows[start][0]
        if family == "diurnal_range":
            spread = sum(
                max(rows[t][1][point] for t in range(start, start+4))
                - min(rows[t][1][point] for t in range(start, start+4))
                for point in range(4)
            )
            daily[int(label[5:7])].append(spread)
        else:
            daily[label[:7]].append(sum(sums[start:start+4]))
    if family == "diurnal_range":
        return [{"month": month, "days": len(values),
                 "mean_sampled_range_c": sum(values) / (4 * len(values) * scale)}
                for month, values in sorted(daily.items())]
    result = []
    for month in range(1, 13):
        base = sorted(daily[f"2013-{month:02d}"])
        middle = base[(len(base)-1)//2] + base[len(base)//2]
        flags = [2 * value < middle for value in daily[f"2014-{month:02d}"]]
        result.append({"month": month, "baseline_median_c": middle / (32 * scale),
                       "cool_days": sum(flags), "longest_cool_spell_days": maximum_run(flags)})
    return result


def projection_checksum(archive, metadata):
    logical_metadata = {key: value for key, value in metadata.items() if key != "source_attributes"}
    if "units_per_celsius" in logical_metadata:
        logical_metadata["units_per_measurement"] = logical_metadata.pop("units_per_celsius")
    digest = hashlib.sha256(json.dumps(
        logical_metadata, sort_keys=True, separators=(",", ":")
    ).encode())
    names = sorted(tile["key"] + ".csv" for tile in metadata["tiles"])
    actual = archive.namelist()
    if len(set(actual)) != len(actual) or set(actual) != {*names, "tiles.json"}:
        raise ValueError("Unexpected files in NOAA projection archive")
    for name in names:
        digest.update(name.encode() + b"\0" + hashlib.sha256(archive.read(name)).digest())
    return digest.hexdigest()


def make_task(kind, tile, family, data, metadata, templates):
    reader = csv.reader(io.StringIO(data.decode()))
    if next(reader) != ["time", "nw", "ne", "sw", "se"]:
        raise ValueError("Unexpected NOAA tile header")
    rows = [(label, tuple(map(int, values))) for label, *values in reader]
    if len(rows) != metadata["rows_per_tile"] or any(len(values) != 4 for _, values in rows):
        raise ValueError("Unexpected NOAA tile shape")
    scale = metadata.get("units_per_celsius", metadata.get("units_per_measurement"))
    product = "ocean" if kind == "ocean-extension" else kind
    source = DATA_SOURCES[product]
    if product == "precipitation":
        oracle = noaa_precipitation_oracle.evaluate(family, rows)
        method = noaa_precipitation_oracle.INSTRUCTIONS[family]
        variable, field, unit = "precipitation", "precip", "mm/day"
        origin = "NEW_ANALYSIS_OF_PUBLISHED_PRECIPITATION_GRIDS"
        projection = "Monthly mean daily precipitation rounded to nearest 0.001 mm/day"
    else:
        oracle = (air_oracle if kind == "air" else ocean_oracle)(family, rows, scale)
        method = INSTRUCTIONS[family]
        variable, field = ("air temperature", "air") if kind == "air" else ("sea surface temperature", "sst")
        unit = "°C"
        origin = "NEW_ANALYSIS_OF_PUBLISHED_TEMPERATURE_GRIDS"
        projection = ("Kelvin converted to Celsius" if kind == "air"
                      else "Celsius values rounded to nearest millidegree")
    task_id = f"task_noaa_{product}_{tile['key']}_{family}"
    return {
        "id": task_id, "oracle": oracle, "data_path": DATA_PATH,
        "instruction": (
            f"Analyze a 2 × 2 {variable} tile at "
            f"latitudes {tile['latitudes']} °N and longitudes {tile['longitudes']} °E.\n\n"
            f"Read input.csv in benchmark/datasets. The columns nw, ne, sw and se are the four "
            f"corner readings in units of 1/{scale} {unit}. Divide by {scale} to convert to {unit}. "
            "Use arithmetic means across grid points and preserve UTC timestamp order. "
            + method +
            "\n\nWrite the specified JSON array to pred_results/result.json with exactly the stated keys.\n"
        ),
        "preview": "CSV columns: time, nw, ne, sw, se.\n",
        "files": {
            DATA_PATH: data, "gold_program.py": templates["reference"],
            "eval_script.py": templates["evaluator"],
            "computation.json": encoded({"family": family, "scale": scale}).decode(),
            "gold_results/result.json": encoded(oracle).decode(),
        },
        "provenance": {
            "source_notebook_id": source["source_notebook_id"],
            "source_url": source["product_url"],
            "source_code_terms": "PROJECT_AUTHORED_REFERENCE",
            "analysis_origin": origin,
            "input": {
                **source, "field": field, "projection_sha256": sha(data),
                "coverage": metadata["source_period"], "sample_rows": len(rows),
                "grid_tile": tile, "extraction_image": EXTRACT_IMAGE_ID,
                "tiles_content_sha256": TILE_CONTENT_HASHES[kind],
                "projection_units": f"1/{scale} {unit}",
                "projection_note": projection,
                "analysis_family": family,
            },
            "task_fingerprint": sha(f"noaa-{product}-{family}-v1\0".encode() + data),
        },
    }


def check_batch(tasks, worker):
    payload = {"mode": "repair", "source": worker, "inputs": {"cases": {
        task["id"]: {"curator_files": {
            name: value.decode() if isinstance(value, bytes) else value
            for name, value in task["files"].items()
        }, "oracle": task["oracle"]}
        for task in tasks
    }}}
    outcomes = {task["id"]: [] for task in tasks}
    references = {}
    for run in range(2):
        try:
            answer = isolated_run(IMAGE_ID, payload, container_seconds=35)
        except (OSError, ValueError, subprocess.SubprocessError) as error:
            answer = {"status": "VERIFICATION_ERROR", "reason": type(error).__name__}
        for task_id, records in outcomes.items():
            case = answer.get("results", {}).get(task_id, {"status": answer["status"]})
            receipt = {key: value for key, value in case.items() if key != "reference"}
            receipt["elapsed_seconds_for_batch"] = answer.get("elapsed_seconds")
            receipt["validation_batch_size"] = len(tasks)
            if run == 0:
                references[task_id] = case.get("reference")
            elif case.get("reference") != references[task_id]:
                receipt["status"] = "NONDETERMINISTIC_REFERENCE"
            records.append(receipt)
    return {
        task_id: {
            "status": "REFERENCE_AND_EVALUATOR_VALIDATED"
            if all(row["status"] == "CHECKED" and row.get("controls") and
                   all(row["controls"].values()) for row in records) else "BLOCKED",
            "runs": records,
        }
        for task_id, records in outcomes.items()
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--kind", choices=FAMILIES, required=True)
    parser.add_argument("--offset", type=int, default=0)
    parser.add_argument("--limit", type=int, required=True)
    parser.add_argument("--jobs", type=int, choices=range(1, 7), default=4)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    out = args.output.resolve()
    if ROOT not in out.parents or out.exists() or args.offset < 0 or not 1 <= args.limit <= 104:
        parser.error("Use a new project output and a batch size from 1 to 104")
    if docker("image", "inspect", "--format", "{{.Id}}", IMAGE_TAG).strip() != IMAGE_ID:
        raise ValueError("Recorded verification image is unavailable")
    reference = ("noaa_precipitation_reference.py" if args.kind == "precipitation"
                 else "noaa_temperature_reference.py")
    templates = {key: (FACTORY / name).read_text() for key, name in (
        ("reference", reference), ("evaluator", "evaluator.py"),
        ("worker", "verification_worker.py"),
    )}
    compiled, accepted, rejected = [], [], []
    archive = (RAW / f"{args.kind}-tiles.zip").read_bytes()
    with zipfile.ZipFile(io.BytesIO(archive)) as source:
        metadata = json.loads(source.read("tiles.json"))
        if projection_checksum(source, metadata) != TILE_CONTENT_HASHES[args.kind]:
            raise ValueError("NOAA projection data or metadata hash mismatch")
        selected = metadata["tiles"][args.offset:args.offset + args.limit]
        if not selected:
            parser.error("No tiles in the selected range")
        families = FAMILIES[args.kind]
        for i, tile in enumerate(selected, args.offset):
            data = source.read(tile["key"] + ".csv")
            try:
                compiled.append(make_task(args.kind, tile, families[i % len(families)], data,
                                          metadata, templates))
            except (ArithmeticError, ValueError) as error:
                rejected.append({"tile": tile["key"], "status": "COMPUTATION_BLOCKED", "reason": str(error)})
    batches = [compiled[i:i+8] for i in range(0, len(compiled), 8)]
    with tempfile.TemporaryDirectory(prefix=".noaa-handoff-", dir=out.parent) as temp:
        work = Path(temp)
        delivery = work / "delivery"
        for path in (work / "solver", work / "curator", delivery):
            path.mkdir()
        with ThreadPoolExecutor(max_workers=args.jobs) as pool:
            for batch, checks in zip(batches, pool.map(lambda tasks: check_batch(tasks, templates["worker"]),
                                                      batches), strict=True):
                for task in batch:
                    receipt = checks[task["id"]]
                    if receipt["status"] != "REFERENCE_AND_EVALUATOR_VALIDATED":
                        rejected.append({"id": task["id"], **receipt})
                        continue
                    accepted.append(stage_task(task, work, receipt))
                print(f"{len(accepted)} verified {args.kind} tasks; {len(rejected)} blocked", flush=True)
        report = {
            "verified_tasks": len(accepted), "tasks": accepted, "unresolved": rejected,
            "planned_tiles": len(selected), "total_selected_tiles": len(metadata["tiles"]),
            "eligible_tiles": metadata["candidate_tiles"], "source_offset": args.offset,
            "dataset": DATA_SOURCES["ocean" if args.kind == "ocean-extension" else args.kind],
        }
        write_file(delivery, "verification-report.json", encoded(report))
        write_file(work / "solver", "README.md", "# NOAA temperature diagnostic tasks\n")
        write_file(work / "solver", "ATTRIBUTION.json", encoded({row["task_id"]: row["dataset"] for row in accepted}))
        pack(work / "solver", delivery / "sio-solver-inputs.zip", accepted, blinded=True)
        pack(work / "curator", delivery / "curator-tasks.zip", accepted)
        delivery.rename(out)


if __name__ == "__main__":
    main()
