"""Distribution and predictive checks using the archived NERACOOS SST extract."""

import math
from collections import Counter, defaultdict
from itertools import accumulate, combinations_with_replacement
from statistics import median

ANCHOR = "task_zenodo_986_cold_run"
DATASET = "benchmark/datasets/panel.csv"
CASES = {
    "seasonal_histogram_hellinger_distance": (
        ANCHOR,
        DATASET,
        "Pool readings from March through May as spring and September through November as "
        "autumn. Assign every reading in either season to the shared one-degree Celsius bin "
        "indexed by the floor of its temperature. Normalize the two histograms separately. "
        "Calculate the Hellinger distance as the Euclidean distance of their square-root "
        "probability vectors divided by square root of two. Include zero counts for bins "
        "missing from one season. Return one row with spring_readings, autumn_readings and "
        "hellinger_distance.",
        "NumPy histograms with squared Hellinger distance from the affinity identity.",
    ),
    "paired_midday_midnight_hodges_lehmann": (
        ANCHOR,
        DATASET,
        "For each UTC day with observations at both exactly 00:00 and 12:00, subtract midnight "
        "temperature from midday temperature. Compute all Walsh averages (d_i+d_j)/2 for "
        "i<=j, including i=j. Return one row with paired_days and hodges_lehmann_shift_c "
        "(the median of the Walsh averages).",
        "NumPy triangular sum matrix and partition-based median of exact millidegree sums.",
    ),
    "monthly_asymmetric_least_squares_expectiles": (
        ANCHOR,
        DATASET,
        "Pool observations by calendar month number across years. For each month calculate "
        "the 0.20 and 0.80 expectiles. Each expectile e minimizes the sum of weighted squared "
        "residuals, assigning weight tau to observations above e and weight 1-tau to "
        "observations below e. Return month, lower_expectile_c and upper_expectile_c in "
        "ascending numeric month order.",
        "SciPy bracketed root finder on the asymmetric balance, using all observations.",
    ),
    "rolling_absolute_residual_prediction_interval": (
        ANCHOR,
        DATASET,
        "Retain the readings at exactly 12:00 UTC in chronological order. Forecast each "
        "reading from the median of the previous seven retained readings, skipping the "
        "first seven. Use the 54th smallest of the preceding 59 eligible absolute forecast "
        "errors as the symmetric half-width. Forecasts with fewer than 59 previous errors "
        "do not contribute to evaluation. Return one row with evaluated_readings, "
        "covered_readings (including errors equal to the half-width), and mean_interval_width_c "
        "(twice the mean half-width). Missing noon observations are skipped. Use observed "
        "values and do not round intermediate quantities.",
        "NumPy indexed sliding windows, exact integer errors, and partition rank selection.",
    ),
}
DIVERSITY = {
    "seasonal_histogram_hellinger_distance": (
        "Uses the square-root geometry of normalized probability masses from shared bins. "
        "The earlier Wasserstein calculation measures transport on ordered observations."
    ),
    "paired_midday_midnight_hodges_lehmann": (
        "Uses Walsh averages for a robust paired location shift. Existing diurnal summaries "
        "estimate peak hour or range."
    ),
    "monthly_asymmetric_least_squares_expectiles": (
        "Fits asymmetric squared-loss locations. Existing percentile and tail-mean "
        "calculations are order statistics or averages over selected tails."
    ),
    "rolling_absolute_residual_prediction_interval": (
        "Uses prior forecast residuals to form and evaluate sequential prediction intervals. "
        "Existing coastal interpolation reconstructs held-out observations from both sides."
    ),
}

SEASONS = ((3, 4, 5), (9, 10, 11))


def millidegrees(value):
    """Convert the source's at-most-three-decimal values to exact integers."""
    return round(float(value) * 1000)


def seasonal_distance(rows):
    spring, autumn = (
        Counter(millidegrees(row["temperature_c"]) // 1000 for row in rows
                if int(row["month"]) in season)
        for season in SEASONS
    )
    count_spring, count_autumn = spring.total(), autumn.total()
    squared_distance = math.fsum(
        (math.sqrt(spring[b] / count_spring) - math.sqrt(autumn[b] / count_autumn)) ** 2
        for b in spring.keys() | autumn.keys()
    )
    return [{"spring_readings": count_spring, "autumn_readings": count_autumn,
             "hellinger_distance": math.sqrt(squared_distance / 2)}]


def paired_shift(rows):
    daily = defaultdict(dict)
    for row in rows:
        clock = row["time"][11:]
        if clock in ("00:00:00Z", "12:00:00Z"):
            daily[row["day"]][clock] = millidegrees(row["temperature_c"])
    differences = [
        values["12:00:00Z"] - values["00:00:00Z"]
        for values in daily.values() if len(values) == 2
    ]
    walsh = (left + right for left, right in combinations_with_replacement(differences, 2))
    return [{"paired_days": len(differences),
             "hodges_lehmann_shift_c": median(walsh) / 2000}]


def expectile(values, prefix, upper_weight):
    lower_weight = 5 - upper_weight
    total = prefix[-1]
    count = len(values)
    for split, left in enumerate(values, start=1):
        weight = lower_weight * split + upper_weight * (count - split)
        weighted_sum = lower_weight * prefix[split] + upper_weight * (total - prefix[split])
        if left * weight <= weighted_sum and (
            split == count or weighted_sum <= weight * values[split]
        ):
            return weighted_sum / weight
    raise ValueError("No interval contains the expectile")


def monthly_expectiles(rows):
    monthly = defaultdict(list)
    for row in rows:
        monthly[int(row["month"])].append(millidegrees(row["temperature_c"]))
    result = []
    for month, values in sorted(monthly.items()):
        values.sort()
        prefix = list(accumulate(values, initial=0))
        result.append({"month": month,
                       "lower_expectile_c": expectile(values, prefix, 1) / 1000,
                       "upper_expectile_c": expectile(values, prefix, 4) / 1000})
    return result


def rolling_interval(rows):
    noon = [
        millidegrees(row["temperature_c"])
        for row in sorted(rows, key=lambda row: row["time"])
        if row["time"][11:] == "12:00:00Z"
    ]
    errors = [abs(value - median(noon[i - 7:i])) for i, value in enumerate(noon) if i >= 7]
    widths = [sorted(errors[i - 59:i])[53] for i in range(59, len(errors))]
    covered = sum(error <= width for error, width in zip(errors[59:], widths, strict=True))
    return [{"evaluated_readings": len(widths), "covered_readings": covered,
             "mean_interval_width_c": sum(widths) / (500 * len(widths))}]


def reference(method, rows):
    return {
        "seasonal_histogram_hellinger_distance": seasonal_distance,
        "paired_midday_midnight_hodges_lehmann": paired_shift,
        "monthly_asymmetric_least_squares_expectiles": monthly_expectiles,
        "rolling_absolute_residual_prediction_interval": rolling_interval,
    }[method](rows)


def oracle(method, rows):
    import numpy as np
    from numpy.lib.stride_tricks import sliding_window_view
    from scipy.optimize import brentq

    table = sorted(rows, key=lambda row: row["time"])
    months = np.array([int(row["time"][5:7]) for row in table])
    temperature = np.array([float(row["temperature_c"]) for row in table])
    if method == "seasonal_histogram_hellinger_distance":
        a = temperature[np.isin(months, SEASONS[0])]
        b = temperature[np.isin(months, SEASONS[1])]
        edges = np.arange(math.floor(min(a.min(), b.min())), math.floor(max(a.max(), b.max())) + 2)
        p, q = (np.histogram(values, bins=edges)[0] / len(values) for values in (a, b))
        return [{"spring_readings": len(a), "autumn_readings": len(b),
                 "hellinger_distance": math.sqrt(max(0, 1 - np.sqrt(p * q).sum()))}]
    if method == "paired_midday_midnight_hodges_lehmann":
        fields = {
            suffix: {row["time"][:10]: float(row["temperature_c"])
                     for row in table if row["time"].endswith(suffix)}
            for suffix in ("T00:00:00Z", "T12:00:00Z")
        }
        midnight, noon = fields.values()
        deltas = np.array([noon[day] - midnight[day] for day in noon.keys() & midnight.keys()])
        exact = np.rint(deltas * 1000).astype(int)
        a, b = np.triu_indices(len(exact))
        return [{"paired_days": len(exact),
                 "hodges_lehmann_shift_c": float(np.median(exact[a] + exact[b])) / 2000}]
    if method == "monthly_asymmetric_least_squares_expectiles":
        def solve(values, tau):
            return brentq(
                lambda e: float(np.dot(values - e, np.where(values > e, tau, 1 - tau))),
                values.min(), values.max(),
            )

        return [
            {"month": int(month), "lower_expectile_c": solve(temperature[months == month], 0.20),
             "upper_expectile_c": solve(temperature[months == month], 0.80)}
            for month in sorted(set(months))
        ]
    if method == "rolling_absolute_residual_prediction_interval":
        noons = np.array([float(row["temperature_c"])
                          for row in table if row["time"].endswith("T12:00:00Z")])
        values = np.rint(1000 * noons).astype(int)
        forecasts = np.median(sliding_window_view(values, 7)[:-1], axis=1)
        errors = np.abs(values[7:] - forecasts)
        calibration = sliding_window_view(errors, 59)[:-1]
        half_widths = np.partition(calibration, 53, axis=1)[:, 53]
        return [{"evaluated_readings": len(half_widths),
                 "covered_readings": int(np.count_nonzero(errors[59:] <= half_widths)),
                 "mean_interval_width_c": float(half_widths.mean()) / 500}]
    raise KeyError(method)
