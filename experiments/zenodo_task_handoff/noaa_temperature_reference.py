"""Calculate the specified diagnostics on one NOAA temperature tile."""

import csv
import json
import math
import statistics as stats
from collections import defaultdict
from itertools import groupby
from pathlib import Path


def monthly_days(rows):
    return [(date, list(group)) for date, group in groupby(rows, key=lambda row: row[0][:10])]


def diurnal(rows, scale):
    monthly = defaultdict(list)
    for date, day in monthly_days(rows):
        monthly[int(date[5:7])].extend(max(cell) - min(cell) for cell in zip(*(r[1] for r in day)))
    return [{"month": month, "days": len(ranges) // 4,
             "mean_sampled_range_c": stats.mean(ranges) / scale}
            for month, ranges in sorted(monthly.items())]


def contrast(rows, scale):
    by_month = defaultdict(list)
    for label, (nw, ne, sw, se) in rows:
        by_month[label[:7]].append(((nw + ne - sw - se) / 2, (ne + se - nw - sw) / 2))
    return [{"month": month, "north_minus_south_c": stats.mean(ns for ns, _ in sample) / scale,
             "east_minus_west_c": stats.mean(ew for _, ew in sample) / scale,
             "zonal_dominant_samples": sum(abs(ew) > abs(ns) for ns, ew in sample)}
            for month, sample in sorted(by_month.items())]


def cool_spell(rows, scale):
    groups = defaultdict(list)
    for date, day in monthly_days(rows):
        groups[date[:7]].append(sum(sum(cells) for _, cells in day))
    result = []
    for month in range(1, 13):
        baseline = stats.median(groups[f"2013-{month:02d}"])
        flags = [value < baseline for value in groups[f"2014-{month:02d}"]]
        longest = max((sum(1 for _ in run) for cold, run in groupby(flags) if cold), default=0)
        result.append({"month": month, "baseline_median_c": baseline / (16 * scale),
                       "cool_days": sum(flags), "longest_cool_spell_days": longest})
    return result


def persistence(rows, scale):
    totals = [sum(cells) / (4 * scale) for _, cells in rows]
    quarters = defaultdict(list)
    for i, (label, _) in enumerate(rows):
        if label.startswith("2014-"):
            q = (int(label[5:7]) - 1) // 3 + 1
            quarters[q].append((totals[i] - totals[i - 1], totals[i] - totals[i - 4]))
    return [{"quarter": q, "samples": len(pairs),
             "six_hour_mae_c": stats.mean(abs(now) for now, _ in pairs),
             "daily_mae_c": stats.mean(abs(now) for _, now in pairs),
             "six_hour_rmse_c": math.sqrt(stats.mean(now * now for now, _ in pairs)),
             "daily_rmse_c": math.sqrt(stats.mean(now * now for _, now in pairs))}
            for q, pairs in sorted(quarters.items())]


def ocean_seasons(rows, scale):
    months = [defaultdict(list), defaultdict(list)]
    for label, cells in rows:
        period = int(label[:4]) >= 1996
        months[period][int(label[5:7])].append(sum(cells))
    result = []
    for period, data in enumerate(months):
        means = {month: stats.mean(values) for month, values in data.items()}
        cold = min(sorted(means), key=lambda month: means[month])
        warm = max(sorted(means), key=lambda month: means[month])
        result.append({"start_year": 1970 + 26 * period,
                       "coolest_month": cold, "warmest_month": warm,
                       "seasonal_range_c": (means[warm] - means[cold]) / (4 * scale)})
    return result


def ocean_trend(rows, scale):
    annual = [(int(year), stats.mean(sum(cells) / (4 * scale) for _, cells in group))
              for year, group in groupby(rows, key=lambda row: row[0][:4])]
    result = []
    for series in (annual, annual[:26], annual[26:]):
        x, y = zip(*series)
        fit = stats.linear_regression(x, y)
        mse = stats.mean((record - (fit.slope * year + fit.intercept)) ** 2
                         for year, record in series)
        result.append({"start_year": x[0], "end_year": x[-1],
                       "degrees_c_per_decade": 10 * fit.slope, "residual_rmse_c": math.sqrt(mse)})
    return result


def ocean_anomalies(rows, scale):
    baseline = defaultdict(list)
    recent = defaultdict(list)
    for label, cells in rows:
        year, month = map(int, label.split("-"))
        total = sum(cells)
        if 1971 <= year <= 2000:
            baseline[month].append(total)
        if 2001 <= year <= 2021:
            recent[year].append((month, total))
    totals = {month: sum(values) for month, values in baseline.items()}
    result = []
    for year, months in sorted(recent.items()):
        deltas = [total * 30 - totals[month] for month, total in months]
        unit = 120 * scale
        flags = [change > unit for change in deltas]
        longest = max((sum(1 for _ in run) for hot, run in groupby(flags) if hot), default=0)
        result.append({"year": year, "mean_anomaly_c": stats.mean(deltas) / unit,
                       "months_above_one_c": sum(flags), "longest_warm_spell_months": longest})
    return result


ANALYSES = {
    "diurnal_range": diurnal, "horizontal_contrast": contrast, "cool_spell": cool_spell,
    "persistence": persistence, "ocean_seasons": ocean_seasons, "ocean_trend": ocean_trend,
    "ocean_anomalies": ocean_anomalies,
}


def main():
    root = Path(__file__).parent
    config = json.loads((root / "computation.json").read_text())
    with (root / "benchmark/datasets/input.csv").open(newline="", encoding="utf-8") as stream:
        data = csv.reader(stream)
        next(data)
        rows = [(timestamp, tuple(map(int, values))) for timestamp, *values in data]
    results = ANALYSES[config["family"]](rows, config["scale"])
    output = Path("pred_results/result.json")
    output.parent.mkdir(exist_ok=True)
    output.write_text(json.dumps(results, allow_nan=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
