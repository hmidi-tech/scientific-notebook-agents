"""Exact-arithmetic independent checks for the precipitation task families."""

from calendar import monthrange
from fractions import Fraction
from itertools import combinations
from math import sqrt


INSTRUCTIONS = {
    "precip_seasonality": (
        "Compute each monthly depth as the four-point mean rate times the Gregorian days in "
        "that month. Separately for 1981–2002 and 2003–2024 inclusive, average those depths by "
        "calendar month. Sum the 12 means for annual_mean_mm. Find the consecutive three-month "
        "climatological season with the largest total, permitting the season to wrap around "
        "December, and use the earliest start month on ties. Divide that season's total by "
        "annual_mean_mm for wettest_season_fraction. Calculate monthly_concentration_index as "
        "the sum of the squares of the 12 fractions of annual precipitation. Return two rows in "
        "period order with integer start_year, integer wettest_season_start_month, and the three "
        "numeric metrics specified above."
    ),
    "precip_dry_episodes": (
        "Compute the four-point mean daily rate at each timestamp. For each calendar month "
        "derive a dry threshold from 1981–2010 using the 20th percentile by nearest rank, i.e. "
        "the sixth smallest of 30 mean rates. Between January 2011 and December 2024 inclusive, "
        "mark months strictly below their threshold. Treat every maximal sequence of at least "
        "three consecutive marked months as one episode, including sequences across December "
        "and January. For each episode sum its monthly deficits (threshold minus mean rate "
        "times the Gregorian days in that month). Return one row with integer episodes, "
        "integer longest_episode_months and numeric largest_deficit_mm. Use zero for both "
        "summary values if there are no episodes."
    ),
    "precip_annual_trend": (
        "For each year, sum the monthly precipitation depths, each the four-point mean "
        "daily rate times the Gregorian days in that month. Use all 44 years from 1981 to 2024. "
        "Compute the Theil–Sen slope as the median of all pairwise slopes between annual "
        "totals, then multiply by ten. Return one row with numeric theil_sen_mm_per_decade, "
        "median_annual_mm, and recent_minus_early_mm (the mean annual depth in 2014–2024 "
        "minus 1981–1991). Also return integer wettest_year, choosing the earliest on a tie."
    ),
    "precip_forecasts": (
        "For each month use the arithmetic mean of the four corner rates. Calculate the "
        "1981–2010 baseline mean for each calendar month and subtract the matching baseline "
        "from every month's rate to obtain an anomaly. For January 2011 through December 2024, "
        "compare two anomaly forecasts: zero (climatology) and the previous month's observed "
        "anomaly (persistence). December 2010 is available for the first persistence forecast. "
        "Group errors by the calendar quarter of the target month. Return rows in quarter "
        "order with integer quarter and samples and numeric climatology_rmse_mm_per_day "
        "and persistence_rmse_mm_per_day. Use the number of forecast errors in the RMSE denominator."
    ),
}


def median(values):
    ordered = sorted(values)
    return (ordered[(len(ordered)-1)//2] + ordered[len(ordered)//2]) / 2


def evaluate(family, rows):
    values = {(int(date[:4]), int(date[5:7])): sum(corners) for date, corners in rows}
    assert len(values) == 44 * 12
    amounts = {date: value * monthrange(*date)[1] for date, value in values.items()}
    if family == "precip_seasonality":
        result = []
        for start in (1981, 2003):
            buckets = [sum(amounts[y, m] for y in range(start, start + 22)) for m in range(1, 13)]
            doubled = buckets + buckets
            season = max(range(12), key=lambda month: sum(doubled[month:month+3]))
            total = sum(buckets)
            result.append({"start_year": start, "wettest_season_start_month": season + 1,
                           "annual_mean_mm": total / 88_000,
                           "wettest_season_fraction": sum(doubled[season:season+3]) / total,
                           "monthly_concentration_index": sum(value**2 for value in buckets) / total**2})
        return result
    if family == "precip_annual_trend":
        years = list(range(1981, 2025))
        totals = {year: sum(amounts[year, month] for month in range(1, 13)) for year in years}
        slopes = [Fraction(totals[y] - totals[x], y - x) for x, y in combinations(years, 2)]
        return [{"theil_sen_mm_per_decade": float(median(slopes) / 400),
                 "median_annual_mm": median(totals.values()) / 4000,
                 "recent_minus_early_mm": (sum(totals[y] for y in years[-11:])
                                           - sum(totals[y] for y in years[:11])) / 44_000,
                 "wettest_year": max(years, key=totals.__getitem__)}]
    if family == "precip_dry_episodes":
        limits = {m: sorted(values[y, m] for y in range(1981, 2011))[5] for m in range(1, 13)}
        streaks = []
        for year, month in sorted(values):
            if year < 2011:
                continue
            deficit = limits[month] * monthrange(year, month)[1] - amounts[year, month]
            if deficit <= 0:
                streaks.append([])
            elif not streaks:
                streaks.append([deficit])
            else:
                streaks[-1].append(deficit)
        episodes = [entries for entries in streaks if len(entries) >= 3]
        return [{"episodes": len(episodes), "longest_episode_months": max(map(len, episodes), default=0),
                 "largest_deficit_mm": max(map(sum, episodes), default=0) / 4000}]
    baselines = {m: sum(values[y, m] for y in range(1981, 2011)) for m in range(1, 13)}
    result = []
    for quarter in range(1, 5):
        residuals = []
        for year in range(2011, 2025):
            for month in range(quarter*3-2, quarter*3+1):
                prior_year, prior_month = (year-1, 12) if month == 1 else (year, month-1)
                target = 30 * values[year, month] - baselines[month]
                previous = 30 * values[prior_year, prior_month] - baselines[prior_month]
                residuals.append((target, target - previous))
        n = len(residuals)
        result.append({"quarter": quarter, "samples": n,
                       "climatology_rmse_mm_per_day": sqrt(Fraction(sum(a*a for a, _ in residuals), n)) / 120_000,
                       "persistence_rmse_mm_per_day": sqrt(Fraction(sum(b*b for _, b in residuals), n)) / 120_000})
    return result
