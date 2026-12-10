"""Reference calculations and independent oracles for the continuation batch."""

import math
from collections import Counter, defaultdict
from itertools import combinations, pairwise
from statistics import covariance, linear_regression, mean

STOCK = "task_zenodo_20518_bipower_jump_variation_decomposition"
IRIS = "task_zenodo_957_mardia_multivariate_kurtosis"
MPG = "task_zenodo_936_hc3_regression_sandwich"
CASES = {
    "ordinal_pattern_entropy": (
        STOCK,
        "benchmark/datasets/prices.csv",
        "Within each ticker, sort by ascending date and form one-session price ratios from "
        "adjusted_close. For every overlapping run of four ratios, form the permutation of its "
        "zero-based positions sorted from lowest to highest ratio, breaking ties by earlier "
        "position. Return ticker and normalized_entropy (Shannon entropy of the ordinal-pattern "
        "frequencies divided by log(24)), sorted by ticker.",
        "SciPy rankdata and entropy on a NumPy sliding window",
    ),
    "detrended_fluctuation_scaling": (
        STOCK,
        "benchmark/datasets/prices.csv",
        "For each ticker, sort by date and take one-session log ratios of adjusted_close. "
        "Subtract their mean and cumulatively sum the centered log ratios. For each window width "
        "in [8, 16, 32, 64], split this cumulative sequence into nonoverlapping blocks starting "
        "at the first observation, discarding its incomplete tail. Fit a line with intercept "
        "over each block using positions 0 to width-1. Take the square root of the mean squared "
        "residual across all retained entries for that width. Return ticker and exponent, the "
        "least-squares slope of log fluctuation versus log width with intercept, in ticker order.",
        "SciPy linear detrend over axis and NumPy least-squares log scaling",
    ),
    "garch_contract_conditional_variance": (
        STOCK,
        "benchmark/datasets/prices.csv",
        "For each ticker in date order, take log ratios between successive adjusted_close "
        "prices. Initialize h to the mean squared return of the first 60 returns. For each "
        "remaining r update h to 0.000001 + 0.07*r*r + 0.9*h, in order. Return ticker and "
        "next_variance, the final h, in ticker order. The innovation mean is fixed at zero.",
        "SciPy linear filter of the squared-innovation sequence with equivalent initial state",
    ),
    "gaussian_kernel_two_sample_mmd": (
        IRIS,
        "benchmark/datasets/multivariate.csv",
        "Use sepal_length, sepal_width, petal_length and petal_width in centimeters, without "
        "standardization. For each alphabetically ordered pair of different species compute the "
        "unbiased squared maximum mean discrepancy with k(x,y)=exp(-||x-y||²/2). The two within-"
        "species averages exclude identical row indices but include distinct rows with equal "
        "measurements. Use all cross-species pairs. Return first, second and mmd_squared, the "
        "sum of within-species averages minus twice the cross-species average, ordered by "
        "(first, second). Do not clip negative estimates.",
        "SciPy pairwise distance matrices and masked diagonal",
    ),
    "empirical_likelihood_mean_ratio": (
        MPG,
        "benchmark/datasets/multivariate.csv",
        "Compute the empirical likelihood ratio statistic for a population mean MPG of 24, "
        "using every row. For deviations d_i=mpg_i-24 find the root of sum(d_i/(1+lambda*d_i))=0 "
        "over lambda with every denominator positive. Return one row containing observations "
        "and neg_two_log_ratio = 2*sum(log(1+lambda*d_i)).",
        "SciPy Brent root of the derivative of the constrained profile log-likelihood",
    ),
    "canonical_correlation_measurement_blocks": (
        IRIS,
        "benchmark/datasets/multivariate.csv",
        "Pool all flowers and center each measurement by its sample mean. Treat sepal length "
        "and width as the first block and petal length and width as the second. Compute the "
        "two classical canonical correlations between the blocks, without regularization. "
        "Return component (1 then 2) and correlation, from largest to smallest.",
        "Singular values of the overlap matrix of orthonormal bases from thin QR factorizations",
    ),
    "long_only_global_minimum_variance": (
        "task_zenodo_20446_adjusted_price_drawdown",
        "benchmark/datasets/series.csv",
        "Keep only dates present for every ticker, sorted ascending. Across successive such dates, "
        "compute log returns of adjusted_close for every ticker. Compute the sample covariance "
        "matrix with denominator n-1. Minimize portfolio return variance with nonnegative weights "
        "summing to one. Return ticker and weight in ticker order, with excluded tickers given "
        "zero weight.",
        "SciPy SLSQP active-set identification and Cholesky refinement with a KKT check",
    ),
    "conditional_hypergeometric_exact_test": (
        MPG,
        "benchmark/datasets/multivariate.csv",
        "Keep cars with four or six cylinders. Compare origin code 1 versus every other origin "
        "and MPG of at least 24 versus below 24. Build the 2x2 table with origin-1 as the first "
        "row and at-least-24 as the first column. Holding both margins fixed, compute the "
        "two-sided Fisher exact p-value by summing probabilities of all tables with "
        "hypergeometric probability no greater than that of the observed table. Return one "
        "row with observations and p_value.",
        "SciPy Fisher exact two-sided conditional test using the observed contingency table",
    ),
}


def stocks(rows):
    by_ticker = defaultdict(list)
    for row in rows:
        by_ticker[row["ticker"]].append((row["date"], float(row["adjusted_close"])))
    for ticker, obs in sorted(by_ticker.items()):
        prices = [price for _, price in sorted(obs)]
        yield ticker, [right / left for left, right in pairwise(prices)]


def ordinal_entropy(values):
    patterns = Counter(
        tuple(sorted(range(4), key=window.__getitem__))
        for window in (values[index : index + 4] for index in range(len(values) - 3))
    )
    if len(patterns) == 1:
        return 0.0
    size = sum(patterns.values())
    return -sum(count / size * math.log(count / size) for count in patterns.values()) / math.log(24)


def detrended_exponent(returns):
    from itertools import accumulate

    center = mean(returns)
    profile = list(accumulate(value - center for value in returns))
    widths = [8, 16, 32, 64]
    fluctuations = []
    for width in widths:
        positions = range(width)
        squares = []
        for start in range(0, len(profile) - width + 1, width):
            values = profile[start : start + width]
            slope, intercept = linear_regression(positions, values)
            squares.extend(
                (value - (intercept + slope * index)) ** 2 for index, value in enumerate(values)
            )
        fluctuations.append(math.log(math.sqrt(mean(squares))))
    return linear_regression(list(map(math.log, widths)), fluctuations).slope


def garch_variance(returns):
    h = mean(value**2 for value in returns[:60])
    for value in returns[60:]:
        h = 0.000001 + 0.07 * value**2 + 0.9 * h
    return h


def species_measurements(rows):
    groups = defaultdict(list)
    columns = ("sepal_length", "sepal_width", "petal_length", "petal_width")
    for row in rows:
        groups[row["species"]].append(tuple(float(row[field]) for field in columns))
    return groups


def mean_kernel(pairs):
    return mean(math.exp(-0.5 * math.dist(left, right) ** 2) for left, right in pairs)


def mmd(rows):
    groups = species_measurements(rows)
    return [
        {
            "first": a,
            "second": b,
            "mmd_squared": mean_kernel(combinations(groups[a], 2))
            + mean_kernel(combinations(groups[b], 2))
            - 2 * mean_kernel((x, y) for x in groups[a] for y in groups[b]),
        }
        for a, b in combinations(sorted(groups), 2)
    ]


def likelihood_ratio(rows):
    deviations = [float(row["mpg"]) - 24 for row in rows]
    left, right = -1 / max(deviations), -1 / min(deviations)
    for _ in range(80):
        middle = (left + right) / 2
        gradient = math.fsum(d / (1 + middle * d) for d in deviations)
        if gradient > 0:
            left = middle
        else:
            right = middle
    value = 2 * math.fsum(math.log1p(middle * d) for d in deviations)
    return [{"observations": len(rows), "neg_two_log_ratio": value}]


FLOWERS = ("sepal_length", "sepal_width", "petal_length", "petal_width")


def solve(matrix, rhs):
    augmented = [list(row) + [value] for row, value in zip(matrix, rhs, strict=True)]
    for col in range(len(augmented)):
        pivot = max(range(col, len(augmented)), key=lambda row: abs(augmented[row][col]))
        augmented[col], augmented[pivot] = augmented[pivot], augmented[col]
        divisor = augmented[col][col]
        augmented[col] = [value / divisor for value in augmented[col]]
        for row, values in enumerate(augmented):
            if row != col:
                factor = values[col]
                augmented[row] = [
                    a - factor * b for a, b in zip(values, augmented[col], strict=True)
                ]
    return [row[-1] for row in augmented]


def canonical_correlations(rows):
    vectors = [[float(row[column]) for row in rows] for column in FLOWERS]
    matrix = [[covariance(a, b) for b in vectors] for a in vectors]
    sxx, syy = [row[:2] for row in matrix[:2]], [row[2:] for row in matrix[2:]]
    sxy, syx = [row[2:] for row in matrix[:2]], [row[:2] for row in matrix[2:]]
    first = list(zip(*(solve(sxx, col) for col in zip(*sxy, strict=True)), strict=True))
    second = [solve(syy, col) for col in zip(*syx, strict=True)]
    product = [
        [sum(a * b for a, b in zip(row, col, strict=True)) for col in second] for row in first
    ]
    (a, b), (c, d) = product
    discriminant = math.sqrt((a - d) ** 2 + 4 * b * c)
    return [
        {"component": i, "correlation": math.sqrt((a + d + sign * discriminant) / 2)}
        for i, sign in enumerate((1, -1), 1)
    ]


def minimum_variance(rows):
    series = defaultdict(dict)
    for row in rows:
        series[row["ticker"]][row["date"]] = float(row["adjusted_close"])
    names = sorted(series)
    dates = sorted(set.intersection(*(set(values) for values in series.values())))
    logs = [
        [math.log(series[name][b] / series[name][a]) for a, b in pairwise(dates)] for name in names
    ]
    cov = [[covariance(a, b) for b in logs] for a in logs]
    solutions = []
    for size in range(1, len(names) + 1):
        for active in combinations(range(len(names)), size):
            inverse_ones = solve([[cov[i][j] for j in active] for i in active], [1] * size)
            total = sum(inverse_ones)
            if min(inverse_ones) >= 0:
                solutions.append(
                    (1 / total, dict(zip(active, (w / total for w in inverse_ones), strict=True)))
                )
    _, weights = min(solutions, key=lambda item: item[0])
    return [{"ticker": name, "weight": weights.get(i, 0.0)} for i, name in enumerate(names)]


def exact_test(rows):
    cells = Counter(
        (row["origin"] == "1", float(row["mpg"]) >= 24) for row in rows if row["cyl"] in {"4", "6"}
    )
    n = cells.total()
    useful = cells[True, True]
    first = useful + cells[True, False]
    high = useful + cells[False, True]
    masses = {
        k: math.comb(high, k) * math.comb(n - high, first - k)
        for k in range(max(0, first + high - n), min(first, high) + 1)
    }
    mass = sum(value for value in masses.values() if value <= masses[useful])
    return [{"observations": n, "p_value": mass / math.comb(n, first)}]


def reference(method, rows):
    grouped = {
        "gaussian_kernel_two_sample_mmd": mmd,
        "empirical_likelihood_mean_ratio": likelihood_ratio,
        "canonical_correlation_measurement_blocks": canonical_correlations,
        "long_only_global_minimum_variance": minimum_variance,
        "conditional_hypergeometric_exact_test": exact_test,
    }
    if method in grouped:
        return grouped[method](rows)
    field, operation = {
        "ordinal_pattern_entropy": ("normalized_entropy", ordinal_entropy),
        "detrended_fluctuation_scaling": ("exponent", detrended_exponent),
        "garch_contract_conditional_variance": ("next_variance", garch_variance),
    }[method]
    return [
        {
            "ticker": ticker,
            field: operation(
                ratios if method == "ordinal_pattern_entropy" else list(map(math.log, ratios))
            ),
        }
        for ticker, ratios in stocks(rows)
    ]


def oracle(method, rows):
    import numpy as np
    from scipy.linalg import cho_factor, cho_solve
    from scipy.optimize import brentq, minimize
    from scipy.signal import detrend, lfilter
    from scipy.spatial.distance import cdist, pdist
    from scipy.stats import entropy, fisher_exact, rankdata

    if method == "canonical_correlation_measurement_blocks":
        table = np.array([[float(row[key]) for key in FLOWERS] for row in rows])
        centered = table - table.mean(axis=0)
        x = np.linalg.qr(centered[:, :2])[0]
        y = np.linalg.qr(centered[:, 2:])[0]
        return [
            {"component": i, "correlation": float(value)}
            for i, value in enumerate(np.linalg.svd(x.T @ y, compute_uv=False), 1)
        ]
    if method == "long_only_global_minimum_variance":
        import pandas as pd

        table = pd.DataFrame(rows).astype({"adjusted_close": float})
        aligned = table.pivot(index="date", columns="ticker", values="adjusted_close").dropna()
        log_returns = np.diff(np.log(aligned.sort_index().to_numpy()), axis=0)
        sigma = np.cov(log_returns, rowvar=False) * 1000
        size = len(sigma)
        result = minimize(
            lambda w: w @ sigma @ w,
            np.full(size, 1 / size),
            jac=lambda w: 2 * sigma @ w,
            method="SLSQP",
            bounds=[(0, 1)] * size,
            constraints={
                "type": "eq",
                "fun": lambda w: sum(w) - 1,
                "jac": lambda w: np.ones(len(w)),
            },
            options={"ftol": 1e-15},
        )
        if not result.success:
            raise RuntimeError(result.message)
        # Refine the identified support and certify optimality without relaxing the evaluator.
        active = result.x > 1e-9
        inverse = cho_solve(cho_factor(sigma[np.ix_(active, active)]), np.ones(active.sum()))
        weights = np.zeros(size)
        weights[active] = inverse / inverse.sum()
        gradient = sigma @ weights
        multiplier = 1 / inverse.sum()
        if min(weights) < 0 or np.min(gradient) < multiplier - 1e-10:
            raise ValueError("The refined oracle does not satisfy the KKT conditions")
        return [
            {"ticker": name, "weight": float(weight)}
            for name, weight in zip(aligned.columns, weights, strict=True)
        ]
    if method == "conditional_hypergeometric_exact_test":
        entries = [
            (int(row["origin"] != "1"), int(float(row["mpg"]) < 24))
            for row in rows
            if row["cyl"] in {"4", "6"}
        ]
        table = np.zeros((2, 2), dtype=int)
        np.add.at(table, tuple(np.array(entries).T), 1)
        return [{"observations": len(entries), "p_value": float(fisher_exact(table).pvalue)}]

    if method == "gaussian_kernel_two_sample_mmd":
        groups = species_measurements(rows)
        return [
            {
                "first": a,
                "second": b,
                "mmd_squared": float(
                    np.exp(-pdist(groups[a], "sqeuclidean") / 2).mean()
                    + np.exp(-pdist(groups[b], "sqeuclidean") / 2).mean()
                    - 2 * np.exp(-cdist(groups[a], groups[b], "sqeuclidean") / 2).mean()
                ),
            }
            for a, b in combinations(sorted(groups), 2)
        ]
    if method == "empirical_likelihood_mean_ratio":
        d = np.array([float(row["mpg"]) for row in rows]) - 24
        root = brentq(lambda x: np.sum(d / (1 + d * x)), -1 / d.max() + 1e-12, -1 / d.min() - 1e-12)
        return [{"observations": len(d), "neg_two_log_ratio": float(2 * np.log1p(root * d).sum())}]

    result = []
    for ticker in sorted({row["ticker"] for row in rows}):
        obs = sorted((row for row in rows if row["ticker"] == ticker), key=lambda row: row["date"])
        prices = np.array([float(row["adjusted_close"]) for row in obs])
        values = np.log(prices[1:] / prices[:-1])
        if method == "ordinal_pattern_entropy":
            windows = np.lib.stride_tricks.sliding_window_view(prices[1:] / prices[:-1], 4)
            ranks = rankdata(windows, axis=1, method="ordinal")
            _, counts = np.unique(ranks, axis=0, return_counts=True)
            key, value = "normalized_entropy", entropy(counts) / np.log(24)
        elif method == "detrended_fluctuation_scaling":
            profile = np.cumsum(values - np.mean(values))
            widths = [8, 16, 32, 64]
            scales = []
            for width in widths:
                blocks = profile[: len(profile) // width * width].reshape(-1, width)
                scales.append(np.sqrt(np.mean(detrend(blocks, axis=1) ** 2)))
            key, value = "exponent", np.polyfit(np.log(widths), np.log(scales), 1)[0]
        else:
            initial = np.mean(values[:60] ** 2)
            variances, _ = lfilter(
                [1], [1, -0.9], 1e-6 + 0.07 * values[60:] ** 2, zi=[0.9 * initial]
            )
            key, value = "next_variance", variances[-1]
        result.append({"ticker": ticker, key: float(value)})
    return result
