"""Calculate regional NOAA GPCP precipitation diagnostics from monthly rates."""

import csv
import datetime
import json
import math
import statistics
from collections import defaultdict
from itertools import groupby
from pathlib import Path


def following_month(year, month):
    return datetime.date(year + (month == 12), month % 12 + 1, 1)


def depth(year, month, rate_sum):
    return rate_sum * (following_month(year, month) - datetime.date(year, month, 1)).days / 4000


def seasonality(rows):
    result = []
    for start, finish in ((1981, 2002), (2003, 2024)):
        grouped = defaultdict(list)
        for year, month, value in rows:
            if start <= year <= finish:
                grouped[month].append(depth(year, month, value))
        means = [statistics.mean(grouped[month]) for month in range(1, 13)]
        # Use the unrounded integer depth sums for tie-breaking.
        sums = [round(statistics.fsum(grouped[month]) * 4000) for month in range(1, 13)]
        rolling = [sums[i] + sums[(i + 1) % 12] + sums[(i + 2) % 12] for i in range(12)]
        annual = math.fsum(means)
        result.append({"start_year": start, "wettest_season_start_month": rolling.index(max(rolling)) + 1,
                       "annual_mean_mm": annual, "wettest_season_fraction": max(rolling) / sum(sums),
                       "monthly_concentration_index": math.fsum((value / annual) ** 2 for value in means)})
    return result


def dry_episodes(rows):
    thresholds = {}
    for month in range(1, 13):
        values = sorted(total for year, m, total in rows if 1981 <= year <= 2010 and m == month)
        thresholds[month] = values[5]
    recent = [(year, month, thresholds[month] - value)
              for year, month, value in rows if year >= 2011]
    episodes = []
    for dry, entries in groupby(recent, key=lambda row: row[2] > 0):
        if dry:
            group = list(entries)
            if len(group) >= 3:
                episodes.append((len(group), math.fsum(depth(*row) for row in group)))
    return [{"episodes": len(episodes),
             "longest_episode_months": max((length for length, _ in episodes), default=0),
             "largest_deficit_mm": max((total for _, total in episodes), default=0.0)}]


def annual_trend(rows):
    totals = [(year, math.fsum(depth(y, m, v) for y, m, v in series))
              for year, series in groupby(rows, key=lambda row: row[0])]
    slopes = [(b - a) / (right - left) for i, (left, a) in enumerate(totals)
              for right, b in totals[i + 1:]]
    annual = [value for _, value in totals]
    return [{"theil_sen_mm_per_decade": 10 * statistics.median(slopes),
             "median_annual_mm": statistics.median(annual),
             "recent_minus_early_mm": statistics.mean(annual[-11:]) - statistics.mean(annual[:11]),
             "wettest_year": max(totals, key=lambda row: round(row[1] * 4000))[0]}]


def forecasts(rows):
    baseline = defaultdict(list)
    for year, month, total in rows:
        if year <= 2010:
            baseline[month].append(total)
    means = {month: statistics.mean(values) for month, values in baseline.items()}
    results = defaultdict(list)
    previous = None
    for year, month, total in rows:
        anomaly = (total - means[month]) / 4000
        if year >= 2011:
            results[(month - 1) // 3 + 1].append((anomaly, anomaly - previous))
        previous = anomaly
    return [{"quarter": q, "samples": len(errors),
             "climatology_rmse_mm_per_day": math.sqrt(statistics.mean(a * a for a, _ in errors)),
             "persistence_rmse_mm_per_day": math.sqrt(statistics.mean(b * b for _, b in errors))}
            for q, errors in sorted(results.items())]


METHODS = {"precip_seasonality": seasonality, "precip_dry_episodes": dry_episodes,
           "precip_annual_trend": annual_trend, "precip_forecasts": forecasts}


def main():
    root = Path(__file__).resolve().parent
    config = json.loads((root / "computation.json").read_text())
    with (root / "benchmark/datasets/input.csv").open(newline="", encoding="utf-8") as stream:
        reader = csv.reader(stream)
        next(reader)
        rows = [(int(date[:4]), int(date[5:7]), sum(map(int, values))) for date, *values in reader]
    result = METHODS[config["family"]](rows)
    output = Path("pred_results/result.json")
    output.parent.mkdir(exist_ok=True)
    output.write_text(json.dumps(result, allow_nan=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
