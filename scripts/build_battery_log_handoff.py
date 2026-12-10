"""Prepare and validate measurement-log analyses for the Zenodo battery study."""

import argparse
import csv
import gzip
import io
import json
import math
import re
import subprocess
import tarfile
import tempfile
from bisect import bisect_right
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from fractions import Fraction
from pathlib import Path

from scripts.build_battery_task_handoff import DATA, DATA_PATH, URL, verified_file
from scripts.build_zenodo_task_handoff import (
    FACTORY, IMAGE_ID, IMAGE_TAG, ROOT, check_task, docker, encoded, pack, sha, stage_task,
    write_file,
)

COLUMNS = {
    "energy_flow": ("time_ms", "power_10uw"),
    "voltage_exposure": ("time_ms", "voltage_10uv"),
    "capacity_by_voltage": ("cycle", "step", "voltage_10uv", "charge_10uah", "discharge_10uah"),
    "clock_consistency": ("cycle", "step", "time_ms", "step_time_ms"),
}
THRESHOLDS = (250000, 325000, 375000, 415000)
DIAGNOSTIC_COLUMNS = {
    "power_consistency": ("step", "voltage_10uv", "current_10ua", "power_10uw"),
    "step_duration": ("cycle", "step", "time_ms"),
    "voltage_drift": ("cycle", "step", "voltage_10uv"),
}
FOLLOWUP_COLUMNS = {
    "current_reversal": ("cycle", "step", "current_10ua"),
    "power_ramp": ("cycle", "step", "time_ms", "power_10uw"),
    "energy_counter_resets": ("cycle", "step", "charge_10uwh", "discharge_10uwh"),
}
INPUT_COLUMNS = (
    "Cycle_Index", "Step_Index", "Test_Time(s)", "Step_Time(s)", "Voltage(V)", "Power(W)",
    "Charge_Capacity(Ah)", "Discharge_Capacity(Ah)",
)
BANDS = (
    "Use five zero-based voltage bands with boundaries 250000, 325000, 375000, and 415000 "
    "(2.50, 3.25, 3.75, and 4.15 V). A value exactly at a boundary belongs to the band above it. "
    "Include all five bands, even empty ones, in ascending order. "
)
INSTRUCTIONS = {
    "current_reversal": (
        "Within every contiguous equal-cycle-and-step segment, remove zero-current rows for "
        "the purpose of detecting sign reversals. Count positive-to-negative and negative-to-positive "
        "transitions in the remaining sequence. Pool counts by step across all segments and report "
        "step, positive_to_negative, negative_to_positive, and zero_current_samples in step order."
    ),
    "power_ramp": (
        "For consecutive samples in the same cycle and step with positive timestamp spacing, "
        "compute the signed change in power divided by elapsed time in seconds. The logged unit "
        "is 10 microwatts. For each step with at least one eligible pair return step, intervals, "
        "maximum_rise_w_per_s (maximum of zero and all slopes), and maximum_fall_w_per_s "
        "(maximum of zero and all negated slopes), sorted by step."
    ),
    "energy_counter_resets": (
        "For consecutive rows in the same cycle and step, compute each cumulative energy-counter "
        "increment. For each step with eligible pairs report step, charge_decreases, discharge_decreases, "
        "charge_loss_wh and discharge_loss_wh. Count only strictly negative increments and sum their "
        "absolute magnitudes, converting the logged 10-microwatt-hour units to Wh. Sort by step."
    ),
    "power_consistency": (
        "For each step, compare logged power to voltage times signed current at every sample. "
        "Divide voltage_10uv, current_10ua and power_10uw by 100000 for SI units. Define residual "
        "as logged minus calculated power. Report step, samples, mean_signed_w, mean_absolute_w, "
        "rms_w, and above_1mw (count with absolute residual strictly greater than 0.001 W). "
        "Sort by increasing step."
    ),
    "step_duration": (
        "Treat each contiguous run of equal (cycle, step) as a separate instrument segment. "
        "Measure duration as last timestamp minus first timestamp in that segment, in milliseconds. "
        "Include singleton segments with zero duration. Group by step, pooling cycles. Return step, "
        "segments, total_ms, median_ms (average the middle two if even), and longest_ms, sorted by step."
    ),
    "voltage_drift": (
        "For each contiguous run of equal (cycle, step) containing at least two samples, calculate "
        "the end-to-start signed voltage change and within-run voltage range. Voltage counts are "
        "10 microvolts each. Pool runs by step, weighting all runs equally. Return step, segments, "
        "mean_drift_mv, mean_range_mv, and rising_segments (strictly positive change) sorted by step. "
        "Omit steps with no eligible runs."
    ),
    "energy_flow": (
        "Estimate absorbed and delivered electrical energy from sampled power. Separate each power "
        "sample into its positive part max(P, 0) and negative magnitude max(-P, 0). Apply the "
        "trapezoidal rule to each of these two sampled series, over all adjacent rows. The rate "
        "unit power_10uw equals 10 microwatts and time_ms is in milliseconds. Convert the two "
        "integrals to watt-hours using 3600 seconds per hour. Return one object with numeric "
        "absorbed_wh and delivered_wh, both nonnegative."
    ),
    "voltage_exposure": (
        "Calculate how long the cell spent in voltage bands using a left-endpoint hold. For every "
        "pair of consecutive rows, attribute the time difference in milliseconds to the band of "
        "the earlier row, even across instrument step transitions. Voltage is in 10-microvolt "
        "units. " + BANDS + "Return objects with integer band and duration_ms."
    ),
    "capacity_by_voltage": (
        "Construct a capacity-accumulation profile from the instrument's cumulative counters. "
        "For each pair of consecutive rows with the same cycle and step, compute each counter "
        "increment independently, replacing negative increments with zero. Attribute those "
        "increments to the voltage band of the later row. Voltage is in 10-microvolt units; "
        "charge_10uah and discharge_10uah count 10 microampere-hours each. Convert the accumulated "
        "increments to ampere-hours. " + BANDS + "Return objects with integer band and numeric "
        "charge_ah and discharge_ah."
    ),
    "clock_consistency": (
        "Audit acquisition timing by instrument step. Use consecutive row pairs that share both "
        "cycle and step. For each step, pooling across cycles, calculate the number of intervals, "
        "the median of the differences in time_ms (average the middle two when even), the "
        "95th-percentile difference using ascending nearest rank ceil(0.95 * n), and the maximum "
        "difference. Count intervals where the absolute difference between the change in time_ms "
        "and the change in step_time_ms exceeds 2 milliseconds. Return rows sorted by step, "
        "with integer step, intervals, p95_ms, maximum_ms and clock_disagreements, and numeric median_ms."
    ),
}


def exact_units(value, scale):
    factor = 10 ** scale
    whole, _, fraction = value.partition(".")
    if fraction.isdecimal() and len(fraction) <= scale:
        magnitude = abs(int(whole or 0)) * factor + int(fraction.ljust(scale, "0"))
        return -magnitude if whole.startswith("-") else magnitude
    scaled = Decimal(value) * factor
    if not scaled.is_finite() or scaled != scaled.to_integral_value():
        raise ValueError("Measurement cannot be represented in the declared units")
    return int(scaled)


def order_statistic(counts, rank):
    for value in sorted(counts):
        rank -= counts[value]
        if rank <= 0:
            return value
    raise ValueError("Empty interval order statistic")


def prepare_log(raw):
    source = csv.reader(io.TextIOWrapper(io.BytesIO(raw), encoding="utf-8-sig", newline=""))
    names = next(source)
    indices = tuple(names.index(column) for column in INPUT_COLUMNS)
    text = {family: io.StringIO(newline="") for family in COLUMNS}
    writers = {family: csv.writer(stream, lineterminator="\n") for family, stream in text.items()}
    for family, columns in COLUMNS.items():
        writers[family].writerow(columns)
    net = magnitude = total_duration = 0
    durations_below = [0] * len(THRESHOLDS)
    capacity_bands = [[0, 0] for _ in range(len(THRESHOLDS) + 1)]
    intervals, disagreements = defaultdict(Counter), Counter()
    previous = None
    samples = 0
    for row in source:
        fields = [row[index] for index in indices]
        cycle, step = map(int, fields[:2])
        time, clock = (exact_units(value, 3) for value in fields[2:4])
        volt, power, charge, discharge = (exact_units(value, 5) for value in fields[4:])
        writers["energy_flow"].writerow((time, power))
        writers["voltage_exposure"].writerow((time, volt))
        writers["capacity_by_voltage"].writerow((cycle, step, volt, charge, discharge))
        writers["clock_consistency"].writerow((cycle, step, time, clock))
        if previous is not None:
            old_cycle, old_step, old_time, old_clock, old_volt, old_power, old_c, old_d = previous
            dt = time - old_time
            if dt < 0:
                raise ValueError("Measured global timestamps are not monotone")
            total_duration += dt
            net += dt * (old_power + power)
            magnitude += dt * (abs(old_power) + abs(power))
            for index, threshold in enumerate(THRESHOLDS):
                durations_below[index] += dt * (old_volt < threshold)
            if (cycle, step) == (old_cycle, old_step):
                intervals[step][dt] += 1
                disagreements[step] += abs(dt + old_clock - clock) > 2
                bin_index = bisect_right(THRESHOLDS, volt)
                if charge > old_c:
                    capacity_bands[bin_index][0] += charge - old_c
                if discharge > old_d:
                    capacity_bands[bin_index][1] += discharge - old_d
        previous = (cycle, step, time, clock, volt, power, charge, discharge)
        samples += 1
    if samples < 20 or total_duration <= 0 or not intervals:
        raise ValueError("Measurement log has insufficient timestamped samples")
    scale = 4 * 100_000 * 1000 * 3600
    cumulative = [0, *durations_below, total_duration]
    oracle = {
        "energy_flow": [{"absorbed_wh": float(Fraction(magnitude + net, scale)),
                         "delivered_wh": float(Fraction(magnitude - net, scale))}],
        "voltage_exposure": [
            {"band": index, "duration_ms": right - left}
            for index, (left, right) in enumerate(zip(cumulative[:-1], cumulative[1:], strict=True))
        ],
        "capacity_by_voltage": [
            {"band": index, "charge_ah": float(Fraction(a, 100_000)),
             "discharge_ah": float(Fraction(b, 100_000))}
            for index, (a, b) in enumerate(capacity_bands)
        ],
        "clock_consistency": [],
    }
    for step, counts in sorted(intervals.items()):
        n = sum(counts.values())
        middle1 = order_statistic(counts, (n + 1) // 2)
        middle2 = order_statistic(counts, (n + 2) // 2)
        oracle["clock_consistency"].append({
            "step": step, "intervals": n, "median_ms": (middle1 + middle2) / 2,
            "p95_ms": order_statistic(counts, math.ceil(Fraction(95 * n, 100))),
            "maximum_ms": max(counts), "clock_disagreements": disagreements[step],
        })
    return text, oracle, samples


def prepare_diagnostics(raw):
    source = csv.reader(io.TextIOWrapper(io.BytesIO(raw), encoding="utf-8-sig", newline=""))
    header = next(source)
    indices = [header.index(name) for name in (
        "Cycle_Index", "Step_Index", "Test_Time(s)", "Voltage(V)", "Current(A)", "Power(W)",
    )]
    streams = {name: io.StringIO(newline="") for name in DIAGNOSTIC_COLUMNS}
    power_writer, time_writer, drift_writer = (
        csv.writer(stream, lineterminator="\n") for stream in streams.values()
    )
    for writer, columns in zip(
        (power_writer, time_writer, drift_writer), DIAGNOSTIC_COLUMNS.values(), strict=True,
    ):
        writer.writerow(columns)
    residuals = defaultdict(lambda: [0, 0, 0, 0, 0])
    segments = defaultdict(Counter)
    drift = defaultdict(lambda: [0, 0, 0, 0])
    first = previous = None
    run_length = samples = 0

    def finish_segment():
        step = first[1]
        segments[step][previous[2] - first[2]] += 1
        if run_length >= 2:
            delta = previous[3] - first[3]
            stats = drift[step]
            stats[0] += 1
            stats[1] += delta
            stats[2] += max_voltage - min_voltage
            stats[3] += delta > 0

    for row in source:
        cycle, step, time, voltage, current, power = (row[i] for i in indices)
        cycle, step, time = int(cycle), int(step), exact_units(time, 3)
        voltage, current, power = (exact_units(item, 5) for item in (voltage, current, power))
        record = cycle, step, time, voltage
        if previous is not None and previous[2] > time:
            raise ValueError("Measured global timestamps are not monotone")
        if first is None or first[:2] != record[:2]:
            if first is not None:
                finish_segment()
            first = record
            min_voltage = max_voltage = voltage
            run_length = 0
        min_voltage, max_voltage = min(min_voltage, voltage), max(max_voltage, voltage)
        run_length += 1
        previous = record
        samples += 1
        power_writer.writerow((step, voltage, current, power))
        time_writer.writerow((cycle, step, time))
        drift_writer.writerow((cycle, step, voltage))
        error = power * 100_000 - voltage * current
        stats = residuals[step]
        stats[0] += 1
        stats[1] += error
        stats[2] += abs(error)
        stats[3] += error * error
        stats[4] += abs(error) > 10_000_000
    if samples < 20:
        raise ValueError("Measurement log has insufficient timestamped samples")
    finish_segment()
    expected = {
        "power_consistency": [
            {"step": step, "samples": n, "mean_signed_w": signed / (n * 10**10),
             "mean_absolute_w": magnitude / (n * 10**10),
             "rms_w": math.sqrt(squared / n) / 10**10, "above_1mw": above}
            for step, (n, signed, magnitude, squared, above) in sorted(residuals.items())
        ],
        "step_duration": [],
        "voltage_drift": [
            {"step": step, "segments": n, "mean_drift_mv": change / (n * 100),
             "mean_range_mv": spread / (n * 100), "rising_segments": rising}
            for step, (n, change, spread, rising) in sorted(drift.items())
        ],
    }
    for step, counts in sorted(segments.items()):
        n = sum(counts.values())
        median = (order_statistic(counts, (n + 1) // 2) + order_statistic(counts, (n + 2) // 2)) / 2
        expected["step_duration"].append({
            "step": step, "segments": n, "total_ms": sum(t * c for t, c in counts.items()),
            "median_ms": median, "longest_ms": max(counts),
        })
    return streams, expected, samples


def source_pairs(team_file, receipts):
    with tarfile.open(team_file, "r:gz") as archive:
        member = archive.getmember("candidate-specifications/candidates-1020.json")
        if not member.isfile() or member.size > 3_000_000:
            raise ValueError("Unexpected team candidate catalog")
        entries = json.load(archive.extractfile(member))
    catalog = {Path(row["source_path"]).name: row for row in entries
               if row["repository"] == "zenodo/8276087"}
    by_name = {name.casefold(): name for name in receipts}
    pairs, excluded = [], []
    for notebook_name, row in sorted(catalog.items()):
        try:
            receipt = receipts[notebook_name]
            if receipt["sha256"] != row["notebook_sha256"]:
                raise ValueError("Published notebook differs from the team's pinned input")
            notebook = json.loads(verified_file(notebook_name, receipt))
            code = "\n".join("".join(cell["source"]) for cell in notebook["cells"]
                             if cell["cell_type"] == "code")
            named = set(re.findall(r"read_csv\(['\"]([^'\"]+\.csv)['\"]", code, flags=re.I))
            if len(named) != 1:
                raise ValueError("Notebook does not name one unique measurement log")
            data_name = by_name[next(iter(named)).casefold()]
            cell_id = int(re.match(r"Cell(\d+)", notebook_name)[1])
            pairs.append((cell_id, notebook_name, data_name, row))
        except (KeyError, ValueError, TypeError) as error:
            excluded.append({"source": notebook_name, "reason": str(error)})
    distinct = {(cell, data_name) for cell, _, data_name, _ in pairs}
    if len({cell for cell, _ in distinct}) != len(pairs) or len({data for _, data in distinct}) != len(pairs):
        raise ValueError("Multiple eligible notebooks or logs describe the same cell")
    return sorted(pairs), excluded


def prepare_followup(raw, families):
    source = csv.reader(io.TextIOWrapper(io.BytesIO(raw), encoding="utf-8-sig", newline=""))
    header = next(source)
    fields = ("Cycle_Index", "Step_Index", "Test_Time(s)", "Current(A)", "Power(W)",
              "Charge_Energy(Wh)", "Discharge_Energy(Wh)")
    indices = [header.index(field) for field in fields]
    streams = {name: io.StringIO(newline="") for name in families}
    writers = {name: csv.writer(stream, lineterminator="\n") for name, stream in streams.items()}
    for name, writer in writers.items():
        writer.writerow(FOLLOWUP_COLUMNS[name])
    reversals = defaultdict(lambda: [0, 0, 0])
    ramps = defaultdict(lambda: [0, (0, 1), (0, 1)])
    resets = defaultdict(lambda: [0, 0, 0, 0])
    previous_key = previous_time = previous_power = previous_c = previous_d = None
    previous_sign = 0
    samples = 0
    for row in source:
        cycle, step, time, current, power, charge, discharge = (row[i] for i in indices)
        key = int(cycle), int(step)
        time = exact_units(time, 3)
        current, power, charge, discharge = (exact_units(item, 5) for item in (current, power, charge, discharge))
        step = key[1]
        if "current_reversal" in writers:
            writers["current_reversal"].writerow((*key, current))
            sign = (current > 0) - (current < 0)
            if key != previous_key:
                previous_sign = 0
            entry = reversals[step]
            entry[0] += previous_sign == 1 and sign == -1
            entry[1] += previous_sign == -1 and sign == 1
            entry[2] += sign == 0
            if sign:
                previous_sign = sign
        if "power_ramp" in writers:
            writers["power_ramp"].writerow((*key, time, power))
            if key == previous_key and time > previous_time:
                magnitude = power - previous_power
                elapsed = time - previous_time
                entry = ramps[step]
                entry[0] += 1
                for index, amount in enumerate((magnitude, -magnitude), 1):
                    num, den = entry[index]
                    if amount * den > num * elapsed:
                        entry[index] = (amount, elapsed)
        if "energy_counter_resets" in writers:
            writers["energy_counter_resets"].writerow((*key, charge, discharge))
            if key == previous_key:
                entry = resets[step]
                for index, lost in enumerate((previous_c - charge, previous_d - discharge)):
                    if lost > 0:
                        entry[index] += 1
                        entry[index + 2] += lost
        previous_key, previous_time, previous_power, previous_c, previous_d = key, time, power, charge, discharge
        samples += 1
    expected = {
        "current_reversal": [
            {"step": step, "positive_to_negative": down, "negative_to_positive": up,
             "zero_current_samples": zeros}
            for step, (down, up, zeros) in sorted(reversals.items())
        ],
        "power_ramp": [
            {"step": step, "intervals": n, "maximum_rise_w_per_s": rise[0] / (100 * rise[1]),
             "maximum_fall_w_per_s": fall[0] / (100 * fall[1])}
            for step, (n, rise, fall) in sorted(ramps.items())
        ],
        "energy_counter_resets": [
            {"step": step, "charge_decreases": c, "discharge_decreases": d,
             "charge_loss_wh": c_loss / 100000, "discharge_loss_wh": d_loss / 100000}
            for step, (c, d, c_loss, d_loss) in sorted(resets.items())
        ],
    }
    return streams, expected, samples


def build_checks(pair, receipts, templates, families):
    cell, notebook_name, dataset_name, notebook = pair
    dataset = receipts[dataset_name]
    try:
        raw = verified_file(dataset_name, dataset)
        if families[0] in FOLLOWUP_COLUMNS:
            columns = FOLLOWUP_COLUMNS
            texts, expected, samples = prepare_followup(raw, families)
        else:
            diagnostic = families[0] in DIAGNOSTIC_COLUMNS
            prepare = prepare_diagnostics if diagnostic else prepare_log
            columns = DIAGNOSTIC_COLUMNS if diagnostic else COLUMNS
            texts, expected, samples = prepare(raw)
    except (ArithmeticError, KeyError, ValueError, IndexError, OSError) as error:
        return [(None, {"source": notebook_name, "reason": str(error)})]
    tasks = []
    for family in families:
        task_id = f"task_zenodo_8276087_cell{cell}_{family}"
        data = texts[family].getvalue().encode()
        compressed = gzip.compress(data, compresslevel=3, mtime=0)
        oracle = expected[family]
        if len(compressed) > 9_990_000 or len(oracle) < 1:
            tasks.append((None, {"id": task_id, "reason": "Input budget or output size failed"}))
            continue
        instruction = (
            f"Analyze the published measurements for battery cell {cell}.\n\n"
            "Read the gzip-compressed CSV input.csv.gz in the supplied dataset directory, "
            f"preserving row order. {INSTRUCTIONS[family]}\n\n"
            "Write a JSON array to pred_results/result.json. Use exactly the specified keys.\n"
        )
        task = {
            "id": task_id, "instruction": instruction,
            "preview": "CSV columns: " + ", ".join(columns[family]) + ".\n",
            "data_path": DATA_PATH, "oracle": oracle,
            "files": {
                DATA_PATH: compressed, "gold_program.py": templates["reference"],
                "eval_script.py": templates["evaluator"],
                "computation.json": encoded({"family": family, "thresholds": THRESHOLDS}).decode(),
                "gold_results/result.json": encoded(oracle).decode(),
            },
            "provenance": {
                "source_notebook_id": notebook["notebook_id"], "source_path": notebook_name,
                "source_url": URL, "source_code_terms": "CC-BY-4.0",
                "notebook_sha256": receipts[notebook_name]["sha256"],
                "analysis_origin": "NEW_ANALYSIS_OF_PUBLISHED_MEASUREMENTS",
                "input": {**dataset, "license": "CC-BY-4.0", "terms_url": URL,
                          "projected_columns": columns[family], "source_samples": samples,
                          "projection_sha256": sha(data), "archive_sha256": sha(compressed)},
                "task_fingerprint": sha(f"battery-log-{family}-v1\0".encode() + data),
            },
        }
        try:
            evidence = check_task(task, templates["worker"])
        except (OSError, ValueError, subprocess.SubprocessError) as error:
            evidence = {"status": "VALIDATION_ERROR", "reason": type(error).__name__}
        tasks.append((task, evidence))
    return tasks


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--team", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--offset", type=int, default=0)
    parser.add_argument("--limit", type=int, default=12)
    parser.add_argument("--jobs", type=int, choices=range(1, 7), default=4)
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument("--family", choices=(*COLUMNS, *DIAGNOSTIC_COLUMNS))
    selection.add_argument("--diagnostics", action="store_true")
    selection.add_argument("--followup-coverage", type=Path)
    args = parser.parse_args()
    out = args.output.resolve()
    if ROOT not in out.parents or out.exists() or args.offset < 0 or not 1 <= args.limit <= 16:
        parser.error("Use a new output directory, nonnegative offset and a batch size from 1 to 16")
    if docker("image", "inspect", "--format", "{{.Id}}", IMAGE_TAG).strip() != IMAGE_ID:
        raise ValueError("Recorded Docker image unavailable")
    receipts = json.loads((DATA / "inputs.json").read_text())
    pairs, excluded = source_pairs(args.team, receipts)
    families = (args.family,) if args.family else tuple(DIAGNOSTIC_COLUMNS if args.diagnostics else COLUMNS)
    if args.followup_coverage:
        counts = json.loads(args.followup_coverage.read_text())["cumulative_tasks_by_notebook"]
        requested = [
            (pair, tuple(FOLLOWUP_COLUMNS)[:max(0, 10 - counts[str(pair[3]["notebook_id"])])])
            for pair in pairs
        ]
        selected = [(pair, methods) for pair, methods in requested if methods][args.offset:args.offset + args.limit]
        families = tuple(FOLLOWUP_COLUMNS)
    else:
        selected = [(pair, families) for pair in pairs[args.offset:args.offset + args.limit]]
    if not selected:
        parser.error("No measurement logs in the selected batch")
    templates = {key: (FACTORY / name).read_text() for key, name in (
        ("reference", "battery_log_reference.py"), ("evaluator", "evaluator.py"),
        ("worker", "verification_worker.py"),
    )}
    accepted, unresolved = [], []
    with tempfile.TemporaryDirectory(prefix=".battery-logs-", dir=out.parent) as temp:
        work = Path(temp)
        for name in ("solver", "curator", "delivery"):
            (work / name).mkdir()
        with ThreadPoolExecutor(max_workers=args.jobs) as pool:
            for results in pool.map(lambda item: build_checks(item[0], receipts, templates, item[1]),
                                    selected):
                for task, receipt in results:
                    if task is None or receipt["status"] != "REFERENCE_AND_EVALUATOR_VALIDATED":
                        unresolved.append(receipt if task is None else {"id": task["id"], **receipt})
                        continue
                    accepted.append(stage_task(task, work, receipt))
                    print(task["id"], receipt["status"], flush=True)
        report = {
            "verified_tasks": len(accepted), "tasks": accepted, "unresolved": unresolved,
            "eligible_source_logs": len(pairs), "attempted_source_logs": len(selected),
            "source_offset": args.offset, "source_exclusions": excluded,
            "analysis_families": families,
            "analysis_origin": "NEW_ANALYSIS_OF_PUBLISHED_MEASUREMENTS",
        }
        write_file(work / "delivery", "verification-report.json", encoded(report))
        write_file(work / "solver", "README.md", "# Battery measurement log tasks\n")
        write_file(work / "solver", "ATTRIBUTION.json",
                   encoded({row["task_id"]: row["dataset"] for row in accepted}))
        pack(work / "solver", work / "delivery/sio-solver-inputs.zip", accepted, blinded=True)
        pack(work / "curator", work / "delivery/curator-tasks.zip", accepted)
        (work / "delivery").rename(out)
    print(f"{len(accepted)} verified tasks; {len(unresolved)} unresolved entries", flush=True)


if __name__ == "__main__":
    main()
