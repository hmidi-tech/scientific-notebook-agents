"""Additional independently checked methods across the published sample datasets."""

import math
from collections import Counter, defaultdict
from decimal import Decimal
from itertools import combinations, pairwise
from statistics import covariance

STOCK = "task_zenodo_1000_ljung_box_autocorrelation_omnibus"
ANS = "task_zenodo_3373_deming_equal_error_calibration"
IRIS = "task_zenodo_956_full_covariance_quadratic_discriminant"
TIME = "benchmark/datasets/temporal_models.csv"
TABLE = "benchmark/datasets/multivariate.csv"
CASES = {
    "conditional_transfer_entropy_sign_states": (
        STOCK,
        TIME,
        "Align AAPL and MSFT on dates present for both in ascending order. Convert each "
        "successive adjusted-close move to a binary sign (1 for strict increase, 0 otherwise). "
        "For each ordered direction compute the conditional mutual information in bits between "
        "the current target sign and previous source sign given the previous target sign. "
        "Use the empirical joint frequencies over all aligned sign triples with no smoothing. "
        "Return source, target, triples and transfer_entropy_bits in source order.",
        "NumPy contingency tensor and three marginal entropy identities.",
    ),
    "hard_margin_flower_support_vector_classifier": (
        IRIS,
        TABLE,
        "Keep setosa (-1) and versicolor (+1). Use petal length and petal width in cm, "
        "without scaling. Solve the hard-margin SVM problem minimizing half the squared "
        "weight norm subject to y*(w_length*petal_length+w_width*petal_width+bias)>=1. "
        "Return one row with w_length, w_width, bias and margin (one divided by the weight norm).",
        "SciPy constrained minimization of the primal max-margin quadratic objective.",
    ),
    "gaussian_process_curve_posterior": (
        ANS,
        TABLE,
        "For each Anscombe series independently, use a zero-mean Gaussian process with "
        "kernel k(x,x')=exp(-0.5*((x-x')/3)²) and independent observation noise variance 0.25. "
        "Condition on all rows, including repeated x values. At x=6, 10 and 14 report "
        "series, x, mean and latent_variance (exclude new observation noise). "
        "Sort by series then x.",
        "SciPy Cholesky solution and kernel contraction using array operations.",
    ),
    "exact_minimum_covariance_determinant_subset": (
        ANS,
        TABLE,
        "For each Anscombe series choose eight observations whose unbiased two-variable "
        "sample covariance has the smallest strictly positive determinant. Treat input "
        "decimal coordinates as exact for equality and ties. Break a tie by the "
        "lexicographically smallest sorted tuple of one-based observation indices from the "
        "observation field. Return series, determinant and subset (comma-separated observation "
        "indices with no spaces) in series order.",
        "Vectorized centered covariance identity on every eligible subset with tie verification.",
    ),
    "positive_equal_risk_contribution_portfolio": (
        "task_zenodo_20446_adjusted_price_drawdown",
        "benchmark/datasets/series.csv",
        "Keep dates shared by all tickers, in ascending order. Form adjusted-close log "
        "returns across consecutive retained dates. Estimate their sample covariance S. "
        "Find strictly positive weights summing to one such that each contribution "
        "w_i*(S*w)_i is the same. Return ticker, weight and risk_share "
        "(contribution divided by portfolio variance), in ticker order.",
        "SciPy nonlinear solver in log exposure coordinates enforcing equal risk contributions.",
    ),
}
DIVERSITY = {
    "conditional_transfer_entropy_sign_states": "Uses lagged conditional mutual information.",
    "hard_margin_flower_support_vector_classifier": "Finds the maximum-margin hyperplane.",
    "gaussian_process_curve_posterior": "Computes a kernel posterior for a latent curve.",
    "exact_minimum_covariance_determinant_subset": "Finds a robust scatter subset by determinant.",
    "positive_equal_risk_contribution_portfolio": "Equalizes marginal risk contributions.",
}


def stock_series(rows):
    series = defaultdict(dict)
    for row in rows:
        series[row["ticker"]][row["date"]] = float(row["adjusted_close"])
    dates = sorted(set.intersection(*(set(series[key]) for key in series)))
    return {name: [table[d] for d in dates] for name, table in sorted(series.items())}


def entropy_counts(x, y):
    pairs = list(zip(x[1:], x, y, strict=False))
    joint = Counter(pairs)
    past = Counter(b for a, b, c in pairs)
    xt = Counter((a, b) for a, b, c in pairs)
    xty = Counter((b, c) for a, b, c in pairs)
    score = math.fsum(
        n * math.log2(n * past[b] / (xt[a, b] * xty[b, c])) for (a, b, c), n in joint.items()
    ) / len(pairs)
    return score


def vectors(rows):
    points = {key: [] for key in ("setosa", "versicolor")}
    for row in rows:
        group = row["species"]
        if group in points:
            points[group].append((float(row["petal_length"]), float(row["petal_width"])))
    return points


def closest(point, u, v):
    delta = [b - a for a, b in zip(u, v, strict=True)]
    norm2 = sum(a * a for a in delta)
    if not norm2:
        return u
    fraction = sum((p - a) * d for p, a, d in zip(point, u, delta, strict=True)) / norm2
    fraction = max(0, min(1, fraction))
    return tuple(a + fraction * d for a, d in zip(u, delta, strict=True))


def svm(rows):
    x, y = (sorted(set(group)) for group in vectors(rows).values())
    pairs = [(u, closest(u, a, b)) for u in x for a, b in combinations(y, 2)]
    pairs.extend((closest(v, a, b), v) for v in y for a, b in combinations(x, 2))
    a, b = min(pairs, key=lambda pair: math.dist(*pair))
    distance = math.dist(a, b)
    u, v = (2 * (right - left) / distance**2 for left, right in zip(a, b, strict=True))
    return [
        {
            "w_length": u,
            "w_width": v,
            "bias": -(u * (a[0] + b[0]) + v * (a[1] + b[1])) / 2,
            "margin": distance / 2,
        }
    ]


def anscombe(rows):
    samples = defaultdict(list)
    for row in rows:
        samples[row["dataset"]].append((int(row["observation"]), row["x"], row["y"]))
    return {label: sorted(points) for label, points in sorted(samples.items())}


def kernel(x, y):
    return math.exp(-0.5 * ((x - y) / 3) ** 2)


def lower_triangle(matrix):
    n = len(matrix)
    triangular = [[0.0] * n for _ in range(n)]
    for i in range(n):
        for j in range(i + 1):
            rest = matrix[i][j] - math.fsum(triangular[i][k] * triangular[j][k] for k in range(j))
            triangular[i][j] = math.sqrt(rest) if i == j else rest / triangular[j][j]
    return triangular


def forward_solve(triangular, rhs):
    result = []
    for i, row in enumerate(triangular):
        solved = math.fsum(a * b for a, b in zip(row[:i], result, strict=True))
        result.append((rhs[i] - solved) / row[i])
    return result


def gp(rows):
    output = []
    for key, records in anscombe(rows).items():
        x, y = ([float(p[col]) for p in records] for col in (1, 2))
        matrix = [
            [kernel(a, b) + (0.25 if i == j else 0) for j, b in enumerate(x)]
            for i, a in enumerate(x)
        ]
        tri = lower_triangle(matrix)
        z = forward_solve(tri, y)
        for q in (6, 10, 14):
            v = forward_solve(tri, [kernel(q, p) for p in x])
            output.append(
                {
                    "series": key,
                    "x": q,
                    "mean": math.fsum(a * b for a, b in zip(v, z, strict=True)),
                    "latent_variance": 1 - math.fsum(a * a for a in v),
                }
            )
    return output


def determinant_numerator(points):
    n = len(points)
    a, b = zip(*points, strict=True)
    aa = n * sum(x * x for x in a) - sum(a) ** 2
    bb = n * sum(y * y for y in b) - sum(b) ** 2
    ab = n * sum(x * y for x, y in points) - sum(a) * sum(b)
    return aa * bb - ab * ab


def mcd(rows):
    result = []
    for label, records in anscombe(rows).items():
        candidates = []
        for subset in combinations(records, 8):
            det = determinant_numerator(
                [(int(100 * Decimal(a)), int(100 * Decimal(b))) for i, a, b in subset]
            )
            if det > 0:
                candidates.append((det, tuple(i for i, a, b in subset)))
        det, digits = min(candidates)
        result.append(
            {
                "series": label,
                "determinant": det / (100**4 * (8 * 7) ** 2),
                "subset": ",".join(map(str, digits)),
            }
        )
    return result


def aligned_returns(rows):
    return {
        name: [math.log(b / a) for a, b in pairwise(values)]
        for name, values in stock_series(rows).items()
    }


def risk_rows(names, weights, marginals):
    contributions = [a * b for a, b in zip(weights, marginals, strict=True)]
    total = math.fsum(contributions)
    return [
        {"ticker": key, "weight": float(weight), "risk_share": float(contribution / total)}
        for key, weight, contribution in zip(names, weights, contributions, strict=True)
    ]


def risk_parity(rows):
    series = aligned_returns(rows)
    matrix = [[1000 * covariance(a, b) for b in series.values()] for a in series.values()]
    exposure = [1.0] * len(matrix)
    for _ in range(500):
        before = exposure.copy()
        for i, row in enumerate(matrix):
            cross = math.fsum(
                s * x for j, (s, x) in enumerate(zip(row, exposure, strict=True)) if i != j
            )
            exposure[i] = 2 / (cross + math.sqrt(cross**2 + 4 * row[i]))
        if max(abs(a - b) for a, b in zip(before, exposure, strict=True)) < 1e-13:
            break
    weights = [x / sum(exposure) for x in exposure]
    return risk_rows(
        series,
        weights,
        [math.fsum(s * x for s, x in zip(row, weights, strict=True)) for row in matrix],
    )


def reference(method, rows):
    if method == "conditional_transfer_entropy_sign_states":
        aligned = stock_series([row for row in rows if row["ticker"] in {"AAPL", "MSFT"}])
        sign = {name: [int(a < b) for a, b in pairwise(values)] for name, values in aligned.items()}
        return [
            {
                "source": a,
                "target": b,
                "triples": len(sign[a]) - 1,
                "transfer_entropy_bits": entropy_counts(sign[b], sign[a]),
            }
            for a, b in (("AAPL", "MSFT"), ("MSFT", "AAPL"))
        ]
    return {
        "hard_margin_flower_support_vector_classifier": svm,
        "gaussian_process_curve_posterior": gp,
        "exact_minimum_covariance_determinant_subset": mcd,
        "positive_equal_risk_contribution_portfolio": risk_parity,
    }[method](rows)


def oracle(method, rows):
    import numpy as np
    from scipy.linalg import cho_factor, cho_solve
    from scipy.optimize import LinearConstraint, minimize, root
    from scipy.stats import entropy

    if method == "conditional_transfer_entropy_sign_states":
        aligned = stock_series([row for row in rows if row["ticker"] in {"AAPL", "MSFT"}])
        signs = {name: (np.diff(values) > 0).astype(int) for name, values in aligned.items()}
        output = []
        for a, b in (("AAPL", "MSFT"), ("MSFT", "AAPL")):
            triples = np.zeros((2, 2, 2), dtype=int)
            np.add.at(triples, (signs[b][1:], signs[b][:-1], signs[a][:-1]), 1)
            score = (
                entropy(triples.sum(axis=2).ravel(), base=2)
                + entropy(triples.sum(axis=0).ravel(), base=2)
                - entropy(triples.sum(axis=(0, 2)), base=2)
                - entropy(triples.ravel(), base=2)
            )
            output.append(
                {
                    "source": a,
                    "target": b,
                    "triples": int(triples.sum()),
                    "transfer_entropy_bits": float(score),
                }
            )
        return output
    if method == "hard_margin_flower_support_vector_classifier":
        groups = vectors(rows)
        x = np.array(groups["setosa"] + groups["versicolor"])
        y = np.repeat([-1.0, 1.0], [len(groups["setosa"]), len(groups["versicolor"])])
        design = np.column_stack((x, np.ones(len(x)))) * y[:, None]
        result = minimize(
            lambda v: 0.5 * (v[:2] @ v[:2]),
            np.zeros(3),
            jac=lambda v: v * [1, 1, 0],
            method="SLSQP",
            constraints=LinearConstraint(design, 1, np.inf),
            options={"ftol": 1e-13},
        )
        if not result.success:
            raise ValueError(result.message)
        a, b, c = map(float, result.x)
        return [{"w_length": a, "w_width": b, "bias": c, "margin": 1 / math.hypot(a, b)}]
    if method == "gaussian_process_curve_posterior":
        result = []
        for label, records in anscombe(rows).items():
            x, y = np.array([(float(a), float(b)) for _, a, b in records]).T
            q = np.array([6, 10, 14])
            samples = np.exp(-(((x[:, None] - x) / 3) ** 2) / 2) + np.eye(len(x)) * 0.25
            cross = np.exp(-(((q[:, None] - x) / 3) ** 2) / 2)
            fit = cho_solve(cho_factor(samples), np.column_stack((y, cross.T)))
            center = cross @ fit[:, 0]
            var = 1 - np.sum(cross * fit[:, 1:].T, axis=1)
            result.extend(
                {"series": label, "x": int(a), "mean": float(b), "latent_variance": float(c)}
                for a, b, c in zip(q, center, var, strict=True)
            )
        return result
    if method == "exact_minimum_covariance_determinant_subset":
        result = []
        for label, records in anscombe(rows).items():
            values = np.array([(float(a), float(b)) for _, a, b in records])
            options = list(combinations(range(len(records)), 8))
            groups = values[np.array(options)]
            centered = groups - groups.mean(axis=1, keepdims=True)
            matrices = centered.transpose(0, 2, 1) @ centered / 7
            determinants = np.linalg.det(matrices)
            positive = np.where(determinants > 1e-12, determinants, np.inf)
            best = np.min(positive)
            index = int(np.flatnonzero(np.isclose(positive, best, atol=1e-10, rtol=0))[0])
            ids = [records[i][0] for i in options[index]]
            result.append(
                {
                    "series": label,
                    "determinant": float(positive[index]),
                    "subset": ",".join(map(str, ids)),
                }
            )
        return result
    series = aligned_returns(rows)
    cov = 1000 * np.cov(list(series.values()))
    fit = root(lambda log: np.exp(log) * (cov @ np.exp(log)) - 1, np.zeros(len(series)), tol=1e-11)
    if np.max(np.abs(fit.fun)) > 1e-9:
        raise ValueError("Equal-risk root did not converge")
    raw = np.exp(fit.x)
    weights = raw / raw.sum()
    return risk_rows(series, weights, cov @ weights)
