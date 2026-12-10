"""Reference analyses of measured battery logs using their published sample order."""

import csv
import gzip
import json
import math
from collections import defaultdict
from itertools import groupby, pairwise
from pathlib import Path
from statistics import median


def energy(rows, _thresholds):
    terms = [[], []]
    for (left_t, left_p), (right_t, right_p) in pairwise(rows):
        dt = (right_t - left_t) / 1000
        left, right = left_p / 100000, right_p / 100000
        for series, sign in zip(terms, (1, -1), strict=True):
            series.append(dt * (max(sign * left, 0) + max(sign * right, 0)) / 2)
    received, delivered = (math.fsum(series) / 3600 for series in terms)
    return [{"absorbed_wh": received, "delivered_wh": delivered}]


def exposure(rows, thresholds):
    counts = [0] * (len(thresholds) + 1)
    for (left_t, left_v), (right_t, _) in pairwise(rows):
        band = sum(left_v >= threshold for threshold in thresholds)
        counts[band] += right_t - left_t
    return [{"band": band, "duration_ms": n} for band, n in enumerate(counts)]


def capacity(rows, thresholds):
    bands = [[0, 0] for _ in range(len(thresholds) + 1)]
    for left, right in pairwise(rows):
        if left[:2] != right[:2]:
            continue
        band = sum(right[2] >= threshold for threshold in thresholds)
        for i, (old, new) in enumerate(zip(left[3:], right[3:], strict=True)):
            bands[band][i] += max(new - old, 0)
    return [{"band": i, "charge_ah": a / 100000, "discharge_ah": b / 100000}
            for i, (a, b) in enumerate(bands)]


def timing(rows, _thresholds):
    intervals = defaultdict(list)
    mismatches = defaultdict(int)
    for (cycle0, step0, time0, clock0), (cycle, step, time, clock) in pairwise(rows):
        if (cycle0, step0) != (cycle, step):
            continue
        dt = time - time0
        intervals[step].append(dt)
        mismatches[step] += abs(dt - (clock - clock0)) > 2
    result = []
    for step, series in sorted(intervals.items()):
        ordered = sorted(series)
        result.append({"step": step, "intervals": len(series), "median_ms": float(median(series)),
                       "p95_ms": ordered[(95 * len(series) + 99) // 100 - 1],
                       "maximum_ms": ordered[-1], "clock_disagreements": mismatches[step]})
    return result


def power_consistency(rows, _thresholds):
    by_step = defaultdict(list)
    for step, voltage, current, power in rows:
        by_step[step].append(power * 100_000 - voltage * current)
    result = []
    for step, errors in sorted(by_step.items()):
        watts = [error / 10**10 for error in errors]
        count = len(errors)
        result.append({
            "step": step, "samples": count,
            "mean_signed_w": math.fsum(watts) / count,
            "mean_absolute_w": math.fsum(map(abs, watts)) / count,
            "rms_w": math.sqrt(math.fsum(w * w for w in watts) / count),
            "above_1mw": sum(abs(error) > 10_000_000 for error in errors),
        })
    return result


def step_duration(rows, _thresholds):
    by_step = defaultdict(list)
    for (_, step), segment in groupby(rows, key=lambda row: row[:2]):
        times = [row[2] for row in segment]
        by_step[step].append(times[-1] - times[0])
    return [{"step": step, "segments": len(values), "total_ms": sum(values),
             "median_ms": float(median(values)), "longest_ms": max(values)}
            for step, values in sorted(by_step.items())]


def voltage_drift(rows, _thresholds):
    by_step = defaultdict(list)
    for (_, step), segment in groupby(rows, key=lambda row: row[:2]):
        voltages = [row[2] for row in segment]
        if len(voltages) >= 2:
            by_step[step].append((voltages[-1] - voltages[0], max(voltages) - min(voltages)))
    result = []
    for step, measurements in sorted(by_step.items()):
        drifts, ranges = zip(*measurements, strict=True)
        scale = 100 * len(measurements)
        result.append({"step": step, "segments": len(measurements),
                       "mean_drift_mv": sum(drifts) / scale, "mean_range_mv": sum(ranges) / scale,
                       "rising_segments": sum(change > 0 for change in drifts)})
    return result


def current_reversal(rows, _thresholds):
    result = defaultdict(lambda: [0, 0, 0])
    for (_, step), segment in groupby(rows, key=lambda row: row[:2]):
        current = [row[2] for row in segment]
        active = [value > 0 for value in current if value]
        entry = result[step]
        entry[0] += sum(a and not b for a, b in pairwise(active))
        entry[1] += sum(b and not a for a, b in pairwise(active))
        entry[2] += current.count(0)
    return [{"step": step, "positive_to_negative": down, "negative_to_positive": up,
             "zero_current_samples": zeros}
            for step, (down, up, zeros) in sorted(result.items())]


def power_ramp(rows, _thresholds):
    values = defaultdict(list)
    for left, right in pairwise(rows):
        if left[:2] == right[:2] and right[2] > left[2]:
            slope = ((right[3] - left[3]) / 100000) / ((right[2] - left[2]) / 1000)
            values[left[1]].append(slope)
    return [{"step": step, "intervals": len(slopes),
             "maximum_rise_w_per_s": max(0.0, max(slopes)), "maximum_fall_w_per_s": max(0.0, -min(slopes))}
            for step, slopes in sorted(values.items())]


def energy_counter_resets(rows, _thresholds):
    by_step = defaultdict(lambda: ([], []))
    for left, right in pairwise(rows):
        if left[:2] == right[:2]:
            for column, decreases in enumerate(by_step[left[1]], 2):
                if right[column] < left[column]:
                    decreases.append(left[column] - right[column])
    return [{"step": step, "charge_decreases": len(charge), "discharge_decreases": len(discharge),
             "charge_loss_wh": sum(charge) / 100000, "discharge_loss_wh": sum(discharge) / 100000}
            for step, (charge, discharge) in sorted(by_step.items())]


def main():
    root = Path(__file__).resolve().parent
    config = json.loads((root / "computation.json").read_text())
    functions = {"energy_flow": energy, "voltage_exposure": exposure,
                 "capacity_by_voltage": capacity, "clock_consistency": timing,
                 "power_consistency": power_consistency, "step_duration": step_duration,
                 "voltage_drift": voltage_drift, "current_reversal": current_reversal,
                 "power_ramp": power_ramp, "energy_counter_resets": energy_counter_resets}
    with gzip.open(root / "benchmark/datasets/input.csv.gz", "rt", encoding="utf-8", newline="") as stream:
        reader = csv.reader(stream)
        next(reader)
        rows = (tuple(map(int, row)) for row in reader)
        result = functions[config["family"]](rows, config["thresholds"])
    output = Path("pred_results/result.json")
    output.parent.mkdir(exist_ok=True)
    output.write_text(json.dumps(result, allow_nan=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
