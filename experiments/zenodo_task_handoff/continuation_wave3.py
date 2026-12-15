"""Distinct third-wave reference methods with independent scientific oracles."""

import math
from collections import defaultdict
from itertools import combinations, pairwise
from statistics import mean

STOCK = "task_zenodo_20475_scalar_kalman_conditioning"
MPG = "task_zenodo_938_ridge_fuel_economy_calibration"
IRIS = "task_zenodo_956_full_covariance_quadratic_discriminant"
TIME_FILE = "benchmark/datasets/temporal_models.csv"
TABLE = "benchmark/datasets/multivariate.csv"
CASES = {
    "bivariate_conditional_granger_f_test": (
        STOCK,
        TIME_FILE,
        "Keep dates common to all tickers, in ascending order. Compute adjusted-close log "
        "returns across consecutive retained dates. Compare AAPL and MSFT. For each ordered "
        "direction, predict the target return by OLS with intercept and its own first and "
        "second lags. Compare with a full regression that also uses the source's first and "
        "second lags. Both regressions drop exactly the first two returns. Return source, "
        "target, observations, and granger_f = ((RSS_restricted-RSS_full)/2)/(RSS_full/(n-5)). "
        "Sort by source.",
        "Pivoted-scale NumPy least squares solves the restricted and unrestricted designs.",
    ),
    "rauch_tung_striebel_fixed_interval_smoothing": (
        STOCK,
        TIME_FILE,
        "For each ticker take the last 80 adjusted-close log returns in date order. Let x0 "
        "have mean zero and variance 0.0001. Model x_i=x_(i-1)+w_i for i>0 with independent "
        "w variance 0.000002, and y_i=x_i+v_i with independent v variance 0.0001. The first "
        "return observes x0 directly. Compute the fixed-interval posterior conditional on "
        "all 80 observations. Return ticker, index, mean and variance at indices 0, 39 and 79, "
        "sorted by ticker then index.",
        "Solve the joint Gaussian banded precision system, and obtain its marginal variances.",
    ),
    "gpd_excess_method_of_moments": (
        "task_zenodo_998_hill_extreme_loss_tail_index",
        TIME_FILE,
        "For each ticker in date order take losses as minus the log ratios of successive "
        "adjusted_close prices. Use the empirical 95th percentile by linear interpolation "
        "between zero-based positions floor(0.95*(n-1)) and ceil(0.95*(n-1)) in the sorted "
        "losses. Fit a generalized Pareto tail to positive threshold excesses by matching "
        "the mean m and population variance v of excesses, using shape (1-m²/v)/2 and "
        "scale m*(1-shape). Return ticker, excess_n, shape, scale and conditional_q95 "
        "(95th percentile of excess conditional on exceeding the threshold). Sort by ticker.",
        "NumPy quantile and SciPy generalized-Pareto distribution inverse CDF.",
    ),
    "right_censored_drawdown_survival": (
        "task_zenodo_20446_adjusted_price_drawdown",
        "benchmark/datasets/series.csv",
        "For each ticker, sort adjusted_close by date. A drawdown episode starts on the "
        "first session below the running high after being at a high. Time zero is that "
        "first below-high session. The episode ends with an event on the first subsequent "
        "session reaching or exceeding the prior high. Count duration in observed-session "
        "index differences. A still-open episode is right-censored at the last observed "
        "session. Estimate survival by the Kaplan–Meier product-limit estimator, with "
        "censors still at risk for events at tied durations. Return ticker, duration, "
        "and survival immediately after durations 1, 5 and 20, ordered by ticker and duration.",
        "SciPy empirical survival distribution for a right-censored sample.",
    ),
    "one_component_partial_least_squares": (
        MPG,
        TABLE,
        "Use complete cases for MPG, displ, hp, weight and accel. Keep predictors in that "
        "specified order. Center all columns, scale each predictor by its sample standard "
        "deviation, and leave the centered MPG in original units. Fit one-component PLS1 "
        "by projecting onto the unit-normalized cross-covariance vector with MPG and "
        "regressing centered MPG on the single score. Return term and coefficient on "
        "the original predictor scales, in order intercept, displ, hp, weight, accel.",
        "Singular value decomposition of cross-covariance followed by independent OLS.",
    ),
    "gamma_log_link_mean_regression": (
        MPG,
        TABLE,
        "Fit a Gamma mean regression for positive MPG with log link and intercept. Use "
        "weight in thousands of pounds, displ in hundreds, and accel in tens, with all "
        "rows. Minimize the sum of y*exp(-eta)+eta where eta is the linear predictor; "
        "this objective suffices for a common Gamma shape. Return term and coefficient "
        "in order intercept, weight, displ, accel.",
        "SciPy nonlinear score solving checks the independent Newton implementation.",
    ),
    "gaussian_kernel_principal_variances": (
        IRIS,
        TABLE,
        "Pool the flowers. Form the n-by-n Gaussian kernel matrix using all four "
        "measurements in centimeters and K_ij=exp(-0.5*||x_i-x_j||²). Center K by "
        "subtracting each row and column mean and adding the grand mean. Divide by n. "
        "Return component (one through three) and variance (the three largest "
        "eigenvalues in descending order).",
        "SciPy symmetric dense eigenvalue decomposition of the centered distance kernel.",
    ),
    "labor_force_weighted_wasserstein": (
        "task_zenodo_20474_theil_between_within_decomposition",
        "benchmark/datasets/geographic.csv",
        "For each state, represent county unemployment as the probability distribution "
        "of unemployed/civilian_labor_force when sampling counties in proportion to the "
        "civilian labor force. Use only positive labor force rows. For each pair of "
        "different states, compute the first Wasserstein distance between the two "
        "distributions on the unemployment fraction scale. Return first, second and "
        "earth_mover_distance in lexicographic order of the state codes.",
        "SciPy weighted one-dimensional Wasserstein distance using cumulative CDF areas.",
    ),
}
DIVERSITY = {
    "bivariate_conditional_granger_f_test": "Tests incremental predictability from cross-lags.",
    "rauch_tung_striebel_fixed_interval_smoothing": "Conditions on past and future observations.",
    "gpd_excess_method_of_moments": "Fits a generalized Pareto excess distribution by moments.",
    "right_censored_drawdown_survival": "Uses product-limit survival with censoring.",
    "one_component_partial_least_squares": "Fits a regression on a supervised covariance score.",
    "gamma_log_link_mean_regression": "Fits the Gamma log-link mean by likelihood.",
    "gaussian_kernel_principal_variances": "Uses a centered nonlinear kernel eigenspectrum.",
    "labor_force_weighted_wasserstein": "Minimizes transport cost between weighted distributions.",
}
TIMES = (1, 5, 20)
PREDICTORS = ("displ", "hp", "weight", "accel")


def prices(rows):
    series = defaultdict(dict)
    for row in rows:
        series[row["ticker"]][row["date"]] = float(row["adjusted_close"])
    return dict(sorted(series.items()))


def returns(series, dates):
    return [math.log(series[b] / series[a]) for a, b in pairwise(dates)]


def dot(x, y):
    return math.fsum(a * b for a, b in zip(x, y, strict=True))


def solve(a, b):
    augmented = [list(row) + [value] for row, value in zip(a, b, strict=True)]
    for col in range(len(a)):
        pivot = max(range(col, len(a)), key=lambda idx: abs(augmented[idx][col]))
        augmented[col], augmented[pivot] = augmented[pivot], augmented[col]
        divisor = augmented[col][col]
        augmented[col] = [value / divisor for value in augmented[col]]
        for row, values in enumerate(augmented):
            if row != col:
                alpha = values[col]
                augmented[row] = [
                    x - alpha * y for x, y in zip(values, augmented[col], strict=True)
                ]
    return [row[-1] for row in augmented]


def granger_inputs(rows):
    series = prices(rows)
    dates = sorted(set.intersection(*(set(group) for group in series.values())))
    values = {ticker: returns(series[ticker], dates) for ticker in ("AAPL", "MSFT")}
    for a, b in (("AAPL", "MSFT"), ("MSFT", "AAPL")):
        x, y = values[a], values[b]
        matrix = [[1, y[i - 1], y[i - 2], x[i - 1], x[i - 2]] for i in range(2, len(y))]
        yield a, b, matrix, y[2:]


def residual_sum(matrix, y, width):
    design = [row[:width] for row in matrix]
    cols = list(zip(*design, strict=True))
    beta = solve([[dot(a, b) for b in cols] for a in cols], [dot(a, y) for a in cols])
    return math.fsum((actual - dot(row, beta)) ** 2 for row, actual in zip(design, y, strict=True))


def granger_row(a, b, y, small, full):
    return {
        "source": a,
        "target": b,
        "observations": len(y),
        "granger_f": ((small - full) / 2) / (full / (len(y) - 5)),
    }


def smooth(y):
    q, r = 0.000002, 0.0001
    mu, var = 0.0, 0.0001
    centers, variances = [], []
    for obs in y:
        gain = var / (var + r)
        mu += gain * (obs - mu)
        var *= 1 - gain
        centers.append(mu)
        variances.append(var)
        var += q
    for i in range(len(y) - 2, -1, -1):
        updated = variances[i] + q
        gain = variances[i] / updated
        centers[i] += gain * (centers[i + 1] - centers[i])
        variances[i] += gain**2 * (variances[i + 1] - updated)
    return centers, variances


def smooth_rows(name, centers, variances):
    return [
        {
            "ticker": name,
            "index": index,
            "mean": float(centers[index]),
            "variance": float(variances[index]),
        }
        for index in (0, 39, 79)
    ]


def gpd_moments(excess):
    center = mean(excess)
    variance = mean((value - center) ** 2 for value in excess)
    shape = (1 - center**2 / variance) / 2
    return shape, center * (1 - shape)


def gpd_row(name, values):
    ordered = sorted(values)
    index = 0.95 * (len(values) - 1)
    lower, fraction = math.floor(index), index % 1
    threshold = ordered[lower] + fraction * (ordered[lower + 1] - ordered[lower])
    excess = [value - threshold for value in ordered if value > threshold]
    shape, scale = gpd_moments(excess)
    tau = -math.log(0.05)
    quantile = scale * (math.expm1(shape * tau) / shape if shape else tau)
    return {
        "ticker": name,
        "excess_n": len(excess),
        "shape": shape,
        "scale": scale,
        "conditional_q95": quantile,
    }


def episodes(series):
    high = -math.inf
    start = None
    values = [price for _, price in sorted(series.items())]
    observed, censored = [], []
    for index, price in enumerate(values):
        if price >= high:
            if start is not None:
                observed.append(index - start)
                start = None
            high = price
        elif start is None:
            start = index
    if start is not None:
        censored.append(len(values) - 1 - start)
    return observed, censored


def km(name, series):
    events, censored = episodes(series)
    survival, result = 1.0, []
    for t in range(max(TIMES) + 1):
        at_risk = sum(value >= t for value in events + censored)
        if at_risk:
            survival *= 1 - events.count(t) / at_risk
        if t in TIMES:
            result.append({"ticker": name, "duration": t, "survival": survival})
    return result


def design_response(rows):
    selected = [r for r in rows if all(r[key] not in {"", "?", "NA"} for key in PREDICTORS)]
    return [[float(r[k]) for k in PREDICTORS] for r in selected], [
        float(r["mpg"]) for r in selected
    ]


def pls(rows):
    x, y = design_response(rows)
    means = [mean(values) for values in zip(*x, strict=True)]
    scales = [
        math.sqrt(sum((u - m) ** 2 for u in col) / (len(y) - 1))
        for col, m in zip(zip(*x, strict=True), means, strict=True)
    ]
    standardized = [[(a - b) / s for a, b, s in zip(row, means, scales, strict=True)] for row in x]
    center = mean(y)
    dy = [value - center for value in y]
    weights = [dot(col, dy) for col in zip(*standardized, strict=True)]
    norm = math.sqrt(dot(weights, weights))
    unit = [w / norm for w in weights]
    scores = [dot(row, unit) for row in standardized]
    slope = dot(scores, dy) / dot(scores, scores)
    coefficients = [slope * u / s for u, s in zip(unit, scales, strict=True)]
    return coefficients_rows(
        ("intercept", *PREDICTORS), [center - dot(coefficients, means), *coefficients]
    )


def coefficients_rows(keys, beta):
    return [
        {"term": term, "coefficient": float(value)} for term, value in zip(keys, beta, strict=True)
    ]


def gamma_inputs(rows):
    x = [
        [1, float(row["weight"]) / 1000, float(row["displ"]) / 100, float(row["accel"]) / 10]
        for row in rows
    ]
    return x, [float(row["mpg"]) for row in rows]


def gamma(rows):
    x, y = gamma_inputs(rows)
    beta = [math.log(mean(y)), 0.0, 0.0, 0.0]
    cols = list(zip(*x, strict=True))
    for _ in range(30):
        ratio = [actual * math.exp(-dot(row, beta)) for row, actual in zip(x, y, strict=True)]
        gradient = [dot(col, [1 - value for value in ratio]) for col in cols]
        hessian = [
            [math.fsum(a * b * w for a, b, w in zip(u, v, ratio, strict=True)) for v in cols]
            for u in cols
        ]
        step = solve(hessian, gradient)
        beta = [value - delta for value, delta in zip(beta, step, strict=True)]
        if max(map(abs, step)) < 1e-12:
            break
    return coefficients_rows(("intercept", "weight", "displ", "accel"), beta)


def flowers(rows):
    columns = ("sepal_length", "sepal_width", "petal_length", "petal_width")
    return [[float(row[col]) for col in columns] for row in rows]


def kernel_pca(rows):
    x = flowers(rows)
    n = len(x)
    raw = [[math.exp(-0.5 * math.dist(a, b) ** 2) for b in x] for a in x]
    averages = [mean(row) for row in raw]
    grand = mean(averages)
    centered = [
        [(value - averages[i] - averages[j] + grand) / n for j, value in enumerate(row)]
        for i, row in enumerate(raw)
    ]
    vectors, output = [], []
    for i in range(1, 4):
        vector = [math.sin(math.sqrt(2) * (j + i)) for j in range(n)]
        for _ in range(550):
            update = [dot(row, vector) for row in centered]
            for older in vectors:
                projection = dot(older, update)
                update = [a - projection * b for a, b in zip(update, older, strict=True)]
            eigenvalue = math.sqrt(dot(update, update))
            next_vector = [v / eigenvalue for v in update]
            if max(abs(a - b) for a, b in zip(next_vector, vector, strict=True)) < 2e-11:
                break
            vector = next_vector
        vectors.append(next_vector)
        output.append({"component": i, "variance": eigenvalue})
    return output


def state_samples(rows):
    groups = defaultdict(list)
    for row in rows:
        n = int(row["civilian_labor_force"])
        if n > 0:
            groups[row["state"]].append((int(row["unemployed"]) / n, n))
    return dict(sorted(groups.items()))


def transport(left, right):
    a, b = sorted(left), sorted(right)
    n, m = sum(w for _, w in a), sum(w for _, w in b)
    i = j = 0
    u, v = a[0][1] * m, b[0][1] * n
    cost = []
    while i < len(a) and j < len(b):
        common = min(u, v)
        cost.append(common * abs(a[i][0] - b[j][0]))
        u, v = u - common, v - common
        if not u:
            i += 1
            if i < len(a):
                u = a[i][1] * m
        if not v:
            j += 1
            if j < len(b):
                v = b[j][1] * n
    return math.fsum(cost) / (m * n)


def reference(method, rows):
    if method == "bivariate_conditional_granger_f_test":
        return [
            granger_row(a, b, y, residual_sum(x, y, 3), residual_sum(x, y, 5))
            for a, b, x, y in granger_inputs(rows)
        ]
    if method == "rauch_tung_striebel_fixed_interval_smoothing":
        return [
            r
            for name, series in prices(rows).items()
            for r in smooth_rows(name, *smooth(returns(series, sorted(series))[-80:]))
        ]
    if method == "gpd_excess_method_of_moments":
        return [
            gpd_row(name, [-x for x in returns(series, sorted(series))])
            for name, series in prices(rows).items()
        ]
    if method == "right_censored_drawdown_survival":
        return [row for name, series in prices(rows).items() for row in km(name, series)]
    if method == "labor_force_weighted_wasserstein":
        groups = state_samples(rows)
        return [
            {"first": a, "second": b, "earth_mover_distance": transport(groups[a], groups[b])}
            for a, b in combinations(groups, 2)
        ]
    return {
        "one_component_partial_least_squares": pls,
        "gamma_log_link_mean_regression": gamma,
        "gaussian_kernel_principal_variances": kernel_pca,
    }[method](rows)


def oracle(method, rows):
    import numpy as np
    from scipy.linalg import cho_factor, cho_solve, eigvalsh, svd
    from scipy.optimize import root
    from scipy.spatial.distance import cdist
    from scipy.stats import CensoredData, ecdf, genpareto, wasserstein_distance

    if method == "bivariate_conditional_granger_f_test":
        return [
            granger_row(
                a,
                b,
                y,
                *[
                    float(np.linalg.lstsq(np.array(x)[:, :width], y, rcond=None)[1][0])
                    for width in (3, 5)
                ],
            )
            for a, b, x, y in granger_inputs(rows)
        ]
    if method == "rauch_tung_striebel_fixed_interval_smoothing":
        outputs = []
        for name, series in prices(rows).items():
            values = np.diff(np.log([series[d] for d in sorted(series)[-81:]]))
            derivative = np.diff(np.eye(80), axis=0)
            precision = (np.eye(80) / 0.0001) + (derivative.T @ derivative / 0.000002)
            precision[0, 0] += 1 / 0.0001
            factor = cho_factor(precision)
            outputs.extend(
                smooth_rows(
                    name, cho_solve(factor, values / 0.0001), np.diag(cho_solve(factor, np.eye(80)))
                )
            )
        return outputs
    if method == "gpd_excess_method_of_moments":
        output = []
        for name, series in prices(rows).items():
            values = -np.diff(np.log([series[d] for d in sorted(series)]))
            threshold = np.quantile(values, 0.95, method="linear")
            excess = values[values > threshold] - threshold
            shape = (1 - np.mean(excess) ** 2 / np.var(excess)) / 2
            scale = np.mean(excess) * (1 - shape)
            output.append(
                {
                    "ticker": name,
                    "excess_n": len(excess),
                    "shape": float(shape),
                    "scale": float(scale),
                    "conditional_q95": float(genpareto.ppf(0.95, c=shape, scale=scale)),
                }
            )
        return output
    if method == "right_censored_drawdown_survival":
        output = []
        for ticker, series in prices(rows).items():
            events, censored = episodes(series)
            survival = ecdf(CensoredData(uncensored=events, right=censored)).sf.evaluate(TIMES)
            output.extend(
                {"ticker": ticker, "duration": duration, "survival": float(value)}
                for duration, value in zip(TIMES, survival, strict=True)
            )
        return output
    if method == "one_component_partial_least_squares":
        x, y = (np.array(values) for values in design_response(rows))
        centered = (x - x.mean(axis=0)) / x.std(axis=0, ddof=1)
        unit = svd(centered.T @ (y - y.mean())[:, None], full_matrices=False)[0][:, 0]
        score = centered @ unit
        slope = np.linalg.lstsq(np.column_stack([np.ones(len(y)), score]), y, rcond=None)[0][1]
        values = slope * unit / x.std(axis=0, ddof=1)
        return coefficients_rows(
            ("intercept", *PREDICTORS), [y.mean() - x.mean(axis=0) @ values, *values]
        )
    if method == "gamma_log_link_mean_regression":
        x, y = (np.array(values) for values in gamma_inputs(rows))
        fitted = root(
            lambda beta: x.T @ (1 - y * np.exp(-(x @ beta))),
            [math.log(float(y.mean())), 0, 0, 0],
            tol=1e-11,
        )
        if not fitted.success and np.linalg.norm(fitted.fun) > 1e-8:
            raise ValueError("Gamma score did not converge")
        return coefficients_rows(("intercept", "weight", "displ", "accel"), fitted.x)
    if method == "gaussian_kernel_principal_variances":
        x = flowers(rows)
        k = np.exp(-0.5 * cdist(x, x, "sqeuclidean"))
        h = np.eye(len(x)) - 1 / len(x)
        values = eigvalsh(h @ k @ h / len(x))[-3:][::-1]
        return [{"component": i, "variance": float(value)} for i, value in enumerate(values, 1)]
    groups = state_samples(rows)
    output = []
    for a, b in combinations(groups, 2):
        av, aw = zip(*groups[a], strict=True)
        bv, bw = zip(*groups[b], strict=True)
        output.append(
            {
                "first": a,
                "second": b,
                "earth_mover_distance": float(wasserstein_distance(av, bv, aw, bw)),
            }
        )
    return output
