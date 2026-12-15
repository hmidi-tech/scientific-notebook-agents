"""Independent analyses of the published UCI Bike Sharing daily observations."""

import math
from bisect import bisect_right
from collections import defaultdict
from statistics import variance

ANCHOR = "task_zenodo_6317_uci_bike_sharing"
DATASET = "benchmark/datasets/day.csv"
INPUT_SOURCE = "uci_bike"
CASES = {
    "first_order_temperature_accumulated_local_effect": (
        ANCHOR, DATASET,
        "Fit unweighted OLS for cnt on the columns 1, temp, temp squared, hum, windspeed, "
        "workingday, temp times hum, temp times workingday, and temp squared times windspeed. "
        "Use normalized predictors as reported. For the temperature bins with edges "
        "0, 0.25, 0.40, 0.55, 0.70, 1, include a lower edge and exclude an upper edge except "
        "that the final bin includes both edges. In each bin average the difference between "
        "predicted counts at its upper and lower edges, holding each row's other predictors "
        "fixed. Cumulate the averages from coldest to warmest. Center the accumulated values "
        "by subtracting their mean weighted by the bin observation counts. Return one row per "
        "bin in order with lower_temp, upper_temp, days and centered_effect.",
        "SVD least squares, counterfactual design matrix predictions and vector binning.",
    ),
    "daily_count_box_cox_profile_likelihood": (
        ANCHOR, DATASET,
        "Fit the intercept-only Gaussian Box-Cox profile to the positive daily total rental "
        "counts cnt. Evaluate every lambda k/20 for integer k from -20 through 40. Use "
        "(cnt**lambda-1)/lambda when lambda is nonzero and log(cnt) at zero. The profile "
        "log likelihood up to a constant is (lambda-1)*sum(log(cnt)) minus n/2 times "
        "the log of the transformed population variance. Find its maximizing grid index "
        "(tie goes to smaller lambda). Also find the smallest and largest grid lambdas "
        "within 1.920729410347062 log-likelihood units of that maximum, inclusive. Return "
        "one row with days, best_lambda, profile_low and profile_high.",
        "SciPy Box-Cox likelihood evaluated on the same declared grid.",
    ),
    "matched_day_conditional_poisson_changepoint": (
        ANCHOR, DATASET,
        "Align observed days in 2011 and 2012 by MM-DD and drop February 29. Let x be each "
        "day's 2012 count and m its pooled total across years. Model x conditional on m "
        "as binomial, equivalently conditioning two independent Poisson counts on their "
        "sum. Under the single-ratio null estimate p=sum(x)/sum(m). For every split leaving "
        "at least 56 aligned days on each side, fit separate p values before and after. "
        "Maximize twice the log-likelihood gain over the null, with an exact tie resolved "
        "by the earliest split. Return one row with first_after (MM-DD), paired_days, "
        "before_share_2012, after_share_2012 and likelihood_ratio.",
        "SciPy binomial log likelihood over individual matched observations, evaluated at "
        "vectorized candidate shares.",
    ),
    "empirical_distribution_forecast_crps_skill": (
        ANCHOR, DATASET,
        "Use 2011 as the training year. For each 2012 day with observed cnt=y, form two "
        "equally weighted empirical forecasts from 2011 counts: its matching calendar "
        "month and the pooled full year. Score either ensemble X as "
        "mean(|X-y|) minus half the mean(|X-X'|) over all ordered pairs with replacement. "
        "For each 2012 month return month, evaluated_days, monthly_crps (mean score of the "
        "matching-month forecast), annual_crps (mean score of the pooled forecast), and "
        "skill=1-monthly_crps/annual_crps. Sort by month.",
        "SciPy energy distance between each empirical forecast and point observation, "
        "squared and divided by two.",
    ),
    "working_weather_rental_composition_aitchison": (
        ANCHOR, DATASET,
        "Group days by the integer workingday and weathersit codes. Within each observed "
        "group count days whose casual and registered counts are both positive. For these "
        "days report the Aitchison center expressed as a casual share: close the two "
        "component geometric means to sum to one. Also report the unbiased sample variance "
        "of the isometric log-ratio coordinate log(casual/registered)/sqrt(2). Return "
        "workingday, weathersit, eligible_days, excluded_days, center_casual_share and "
        "ilr_variance in ascending workingday then weathersit order.",
        "NumPy centered log ratio and covariance trace using independently closed compositions.",
    ),
}

DIVERSITY = {
    "first_order_temperature_accumulated_local_effect": (
        "Explains an interaction model by accumulating conditional counterfactual "
        "differences instead of marginalizing predictions at a fixed temperature."
    ),
    "daily_count_box_cox_profile_likelihood": (
        "Estimates a power transformation from its Jacobian-adjusted Gaussian profile."
    ),
    "matched_day_conditional_poisson_changepoint": (
        "Conditions on matched daily exposure totals and scans unknown count-share breaks. "
        "The graph log-linear task tests an association in a fixed design."
    ),
    "empirical_distribution_forecast_crps_skill": (
        "Compares empirical predictive distributions using an out-of-year proper scoring rule."
    ),
    "working_weather_rental_composition_aitchison": (
        "Estimates compositional centrality and scatter in log-ratio geometry."
    ),
}

TEMP_EDGES = (0.0, 0.25, 0.40, 0.55, 0.70, 1.0)
PROFILE_DROP = 1.920729410347062


def predictors(temp, humidity, wind, work):
    squared = temp * temp
    return (1, temp, squared, humidity, wind, work, temp * humidity,
            temp * work, squared * wind)


def fit_ols(design, target):
    columns = tuple(zip(*design, strict=True))
    system = [
        [math.fsum(a * b for a, b in zip(left, right, strict=True)) for right in columns]
        + [math.fsum(a * b for a, b in zip(left, target, strict=True))]
        for left in columns
    ]
    size = len(system)
    for col in range(size):
        pivot = max(range(col, size), key=lambda row: abs(system[row][col]))
        system[col], system[pivot] = system[pivot], system[col]
        diagonal = system[col][col]
        system[col] = [value / diagonal for value in system[col]]
        for row in range(col + 1, size):
            factor = system[row][col]
            system[row] = [
                value - factor * leading
                for value, leading in zip(system[row], system[col], strict=True)
            ]
    fitted = [0.0] * size
    for i in range(size - 1, -1, -1):
        fitted[i] = system[i][-1] - math.fsum(system[i][j] * fitted[j] for j in range(i + 1, size))
    return fitted


def temperature_ale(rows):
    features = [
        tuple(float(row[key]) for key in ("temp", "hum", "windspeed", "workingday"))
        for row in rows
    ]
    coefficients = fit_ols(
        [predictors(*row) for row in features], [int(row["cnt"]) for row in rows]
    )
    effects = [[] for _ in TEMP_EDGES[:-1]]
    for temp, humidity, wind, work in features:
        bucket = min(len(effects) - 1, bisect_right(TEMP_EDGES, temp) - 1)
        lo, hi = TEMP_EDGES[bucket:bucket + 2]
        linear = coefficients[1] + coefficients[6] * humidity + coefficients[7] * work
        quadratic = coefficients[2] + coefficients[8] * wind
        effects[bucket].append((hi - lo) * linear + (hi**2 - lo**2) * quadratic)
    rows_out = []
    total = 0.0
    for i, group in enumerate(effects):
        total += math.fsum(group) / len(group)
        rows_out.append({"lower_temp": TEMP_EDGES[i], "upper_temp": TEMP_EDGES[i + 1],
                         "days": len(group), "centered_effect": total})
    center = math.fsum(row["days"] * row["centered_effect"] for row in rows_out) / len(features)
    for row in rows_out:
        row["centered_effect"] -= center
    return rows_out


def box_cox_profile(rows):
    logs = [math.log(int(row["cnt"])) for row in rows]
    count = len(logs)
    total_log = math.fsum(logs)
    profile = {}
    for index in range(-20, 41):
        lam = index / 20
        transformed = [math.expm1(lam * value) / lam for value in logs] if lam else logs
        center = math.fsum(transformed) / count
        var = math.fsum((value - center) ** 2 for value in transformed) / count
        profile[index] = (lam - 1) * total_log - count * math.log(var) / 2
    best = max(profile, key=profile.get)
    accepted = [index for index, value in profile.items() if profile[best] - value <= PROFILE_DROP]
    return [{"days": count, "best_lambda": best / 20,
             "profile_low": accepted[0] / 20, "profile_high": accepted[-1] / 20}]


def matched_years(rows):
    years = defaultdict(dict)
    for row in rows:
        year, key = row["dteday"].split("-", 1)
        years[year][key] = int(row["cnt"])
    first, second = years["2011"], years["2012"]
    return [
        (date, first[date], second[date]) for date in sorted(first.keys() & second.keys())
        if date != "02-29"
    ]


def binomial_fit(day_2011, day_2012):
    share = day_2012 / (day_2011 + day_2012)
    score = day_2012 * math.log(share) + day_2011 * math.log1p(-share)
    return share, score


def conditional_changepoint(rows):
    matched = matched_years(rows)
    count = len(matched)
    a = sum(left for _, left, _ in matched)
    b = sum(right for _, _, right in matched)
    _, null_score = binomial_fit(a, b)
    left = right = 0
    best = None
    for split, (_, first, second) in enumerate(matched, 1):
        left += first
        right += second
        if 56 <= split <= count - 56:
            before, pre_score = binomial_fit(left, right)
            after, post_score = binomial_fit(a - left, b - right)
            score = pre_score + post_score
            if best is None or score > best[0]:
                best = score, split, before, after
    if best is None:
        raise ValueError("Fewer than 112 aligned daily counts")
    score, split, before, after = best
    return [{"first_after": matched[split][0], "paired_days": count,
             "before_share_2012": before, "after_share_2012": after,
             "likelihood_ratio": 2 * (score - null_score)}]


def training_and_test(rows):
    training = defaultdict(list)
    test = defaultdict(list)
    for row in rows:
        group = training if row["dteday"].startswith("2011-") else test
        group[int(row["mnth"])].append(int(row["cnt"]))
    return training, test


def overall_crps(ensemble, observations):
    count = len(ensemble)
    spread = sum((2 * i + 1 - count) * value for i, value in enumerate(sorted(ensemble)))
    deviation = sum(abs(value - observation) for observation in observations for value in ensemble)
    return deviation / (count * len(observations)) - spread / count**2


def empirical_skill(rows):
    training, test = training_and_test(rows)
    pooled = [count for month in training.values() for count in month]
    result = []
    for month, observations in sorted(test.items()):
        monthly = overall_crps(training[month], observations)
        annual = overall_crps(pooled, observations)
        result.append({"month": month, "evaluated_days": len(observations),
                       "monthly_crps": monthly, "annual_crps": annual,
                       "skill": 1 - monthly / annual})
    return result


def composition(rows):
    groups = defaultdict(list)
    for row in rows:
        groups[int(row["workingday"]), int(row["weathersit"])].append(
            (int(row["casual"]), int(row["registered"]))
        )
    result = []
    for (work, weather), counts in sorted(groups.items()):
        logs = [math.log(a / b) for a, b in counts if a > 0 and b > 0]
        center = math.fsum(logs) / len(logs)
        result.append({"workingday": work, "weathersit": weather,
                       "eligible_days": len(logs), "excluded_days": len(counts) - len(logs),
                       "center_casual_share": 1 / (1 + math.exp(-center)),
                       "ilr_variance": variance(logs) / 2})
    return result


def reference(method, rows):
    return {
        "first_order_temperature_accumulated_local_effect": temperature_ale,
        "daily_count_box_cox_profile_likelihood": box_cox_profile,
        "matched_day_conditional_poisson_changepoint": conditional_changepoint,
        "empirical_distribution_forecast_crps_skill": empirical_skill,
        "working_weather_rental_composition_aitchison": composition,
    }[method](rows)


def _ale_oracle(rows):
    import numpy as np

    t, h, w, d, y = np.array(
        [[float(row[k]) for k in ("temp", "hum", "windspeed", "workingday", "cnt")] for row in rows]
    ).T

    def design(temp):
        return np.array([np.ones(len(t)), temp, temp**2, h, w, d,
                         temp * h, temp * d, temp**2 * w]).T

    coef = np.linalg.lstsq(design(t), y, rcond=None)[0]
    indices = np.minimum(np.digitize(t, TEMP_EDGES) - 1, len(TEMP_EDGES) - 2)
    limits = np.array(TEMP_EDGES)
    predictions = (design(limits[indices + 1]) - design(limits[indices])) @ coef
    counts = np.bincount(indices)
    effects = np.cumsum(np.bincount(indices, weights=predictions) / counts)
    effects -= np.dot(counts, effects) / len(t)
    return [
        {"lower_temp": TEMP_EDGES[i], "upper_temp": TEMP_EDGES[i + 1],
         "days": int(n), "centered_effect": float(effect)}
        for i, (n, effect) in enumerate(zip(counts, effects, strict=True))
    ]


def _conditional_oracle(rows):
    import numpy as np
    from scipy.stats import binom

    original = {
        row["dteday"][5:]: int(row["cnt"]) for row in rows if row["dteday"][:4] == "2011"
    }
    paired = sorted(
        (date, original[date], int(row["cnt"]))
        for row in rows if row["dteday"].startswith("2012-")
        for date in [row["dteday"][5:]] if date in original and date != "02-29"
    )
    first, successes = np.array([(a, b) for _, a, b in paired]).T
    totals = first + successes
    null = binom.logpmf(successes, totals, successes.sum() / totals.sum()).sum()
    candidates = np.arange(56, len(paired) - 56 + 1)
    before = np.arange(len(paired))[None, :] < candidates[:, None]
    numerator = before @ successes
    denominator = before @ totals
    pre = numerator / denominator
    post = (successes.sum() - numerator) / (totals.sum() - denominator)
    probabilities = np.where(before, pre[:, None], post[:, None])
    scores = binom.logpmf(successes[None, :], totals[None, :], probabilities).sum(axis=1)
    best = int(np.argmax(scores))
    return [{"first_after": paired[candidates[best]][0], "paired_days": len(paired),
             "before_share_2012": float(pre[best]), "after_share_2012": float(post[best]),
             "likelihood_ratio": float(2 * (scores[best] - null))}]


def oracle(method, rows):
    import numpy as np
    from scipy.stats import boxcox_llf, energy_distance

    if method == "first_order_temperature_accumulated_local_effect":
        return _ale_oracle(rows)
    if method == "daily_count_box_cox_profile_likelihood":
        counts = np.array([int(row["cnt"]) for row in rows])
        grid = np.arange(-20, 41) / 20
        score = np.array([boxcox_llf(lam, counts) for lam in grid])
        best = int(np.argmax(score))
        interval = grid[score[best] - score <= PROFILE_DROP]
        return [{"days": len(counts), "best_lambda": float(grid[best]),
                 "profile_low": float(interval[0]), "profile_high": float(interval[-1])}]
    if method == "matched_day_conditional_poisson_changepoint":
        return _conditional_oracle(rows)
    if method == "empirical_distribution_forecast_crps_skill":
        training, test = training_and_test(rows)
        pooled = [count for group in training.values() for count in group]
        results = []
        for month, values in sorted(test.items()):
            local, annual = (
                float(np.mean([energy_distance(ensemble, [y])**2 / 2 for y in values]))
                for ensemble in (training[month], pooled)
            )
            results.append({"month": month, "evaluated_days": len(values),
                            "monthly_crps": local, "annual_crps": annual,
                            "skill": 1 - local / annual})
        return results
    if method == "working_weather_rental_composition_aitchison":
        fields = ("workingday", "weathersit", "casual", "registered")
        matrix = np.array([[int(row[k]) for k in fields] for row in rows])
        results = []
        for work, weather in sorted(set(map(tuple, matrix[:, :2]))):
            raw = matrix[(matrix[:, 0] == work) & (matrix[:, 1] == weather), 2:]
            counts = raw[np.all(raw > 0, axis=1)]
            fractions = counts / counts.sum(axis=1, keepdims=True)
            logged = np.log(fractions)
            clr = logged - logged.mean(axis=1, keepdims=True)
            geometric = np.exp(clr.mean(axis=0))
            results.append({"workingday": int(work), "weathersit": int(weather),
                            "eligible_days": len(counts), "excluded_days": len(raw) - len(counts),
                            "center_casual_share": float(geometric[0] / geometric.sum()),
                            "ilr_variance": float(np.trace(np.cov(clr, rowvar=False)))})
        return results
    raise KeyError(method)
