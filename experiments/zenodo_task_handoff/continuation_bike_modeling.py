"""Model interpretation and dependent-series estimators on published UCI rentals."""

import math
from itertools import pairwise
from statistics import covariance, mean, pvariance

INPUT_SOURCE = "uci_bike"
MEMBER = "benchmark/datasets/day.csv"
ANCHOR = "task_zenodo_6317_uci_bike_sharing"

CASES = {
    "fitted_partial_dependence_interaction_strength": (
        ANCHOR,
        MEMBER,
        "Fit OLS to daily cnt with columns intercept, T=temp, H=hum, W=workingday and T*H. "
        "On every original pair (T_i,H_i), evaluate the fitted joint partial dependence "
        "by averaging predictions over the observed W values. Evaluate each one-feature "
        "partial dependence at T_i or H_i by averaging predictions over all observed rows' "
        "other features. Center each of these three sequences by its own mean. Return "
        "observations, joint_variance (population variance of the centered joint sequence), "
        "and h_squared, the mean squared difference between the centered joint and the sum "
        "of centered marginal sequences divided by joint_variance.",
        "NumPy QR least squares and explicit marginal prediction grids.",
    ),
    "circular_block_bootstrap_exact_mean_uncertainty": (
        ANCHOR,
        MEMBER,
        "Order daily total rentals cnt by date and retain the first 728 days. A circular "
        "length-seven block is the seven observations starting at one of these 728 indices, "
        "wrapping around. A bootstrap draw selects 104 block starts independently and "
        "uniformly. Without Monte Carlo, compute the mean and standard deviation of the "
        "bootstrap replicate mean. Return observations, blocks_per_replicate, bootstrap_mean, "
        "bootstrap_standard_error and iid_standard_error for independently drawing 728 "
        "single days, using exact empirical population moments.",
        "NumPy convolution for circular block averages and exact variance of independent draws.",
    ),
    "prais_winsten_serial_error_regression": (
        ANCHOR,
        MEMBER,
        "Sort rows by date. Regress log(cnt) on an intercept, temp and workingday using "
        "iterated Prais–Winsten. Start with OLS. At each step use the residuals in original "
        "coordinates to estimate rho=sum(e_t*e_(t-1))/sum(e_(t-1)^2) for t>=1. Transform "
        "the first design and response row by sqrt(1-rho²), and each later row by subtracting "
        "rho times its predecessor, including the intercept column. Refit and repeat until "
        "max absolute coefficient change is below 1e-11. Return one row with intercept, "
        "temp, workingday and rho (calculated from the final original residuals).",
        "NumPy least-squares fixed-point solve of the serial-error estimating equations.",
    ),
    "minimum_trace_coherent_forecast_reconciliation": (
        ANCHOR,
        MEMBER,
        "Sort by date. Forecast beginning at zero-based index 14. For each day use the "
        "preceding 14-day average for total cnt, the value seven days earlier for casual, "
        "and the preceding seven-day average for registered. Using forecast errors at "
        "indices 14 through 499, estimate their unbiased three-by-three covariance W in "
        "the order total, casual, registered. Project each forecast after index 499 onto "
        "total=casual+registered by minimizing the squared correction weighted by W inverse. "
        "Return series, test_days, base_mae and reconciled_mae in order total, casual, registered.",
        "SciPy general weighted least squares of the two bottom-level forecasts.",
    ),
}
DIVERSITY = {
    "fitted_partial_dependence_interaction_strength": (
        "Decomposes fitted feature effects by marginalization."
    ),
    "circular_block_bootstrap_exact_mean_uncertainty": (
        "Uses block resampling of dependent observations."
    ),
    "prais_winsten_serial_error_regression": (
        "Fits a regression by iterated serial-error whitening."
    ),
    "minimum_trace_coherent_forecast_reconciliation": "Reconciles an additive forecast hierarchy.",
}


def design(rows):
    x, y = [], []
    for row in rows:
        t, h, w = (float(row[k]) for k in ("temp", "hum", "workingday"))
        x.append([1, t, h, w, t * h])
        y.append(float(row["cnt"]))
    return x, y


def dot(a, b):
    return math.fsum(x * y for x, y in zip(a, b, strict=True))


def solve(matrix, target):
    a = [list(row) + [value] for row, value in zip(matrix, target, strict=True)]
    for i in range(len(a)):
        imax = max(range(i, len(a)), key=lambda k: abs(a[k][i]))
        a[i], a[imax] = a[imax], a[i]
        diagonal = a[i][i]
        a[i] = [v / diagonal for v in a[i]]
        for j in range(len(a)):
            if j != i:
                v = a[j][i]
                a[j] = [x - v * y for x, y in zip(a[j], a[i], strict=True)]
    return [row[-1] for row in a]


def least_squares(matrix, y):
    cols = list(zip(*matrix, strict=True))
    return solve([[dot(a, b) for b in cols] for a in cols], [dot(a, y) for a in cols])


def fit_h(rows):
    x, y = design(rows)
    b = least_squares(x, y)
    tbar, hbar, wbar = [mean(col) for col in list(zip(*x, strict=True))[1:4]]
    joint, marginal_t, marginal_h = [], [], []
    for _, t, h, _, _ in x:
        joint.append(dot(b, [1, t, h, wbar, t * h]))
        marginal_t.append(dot(b, [1, t, hbar, wbar, t * hbar]))
        marginal_h.append(dot(b, [1, tbar, h, wbar, tbar * h]))
    v = pvariance(joint)
    interaction = [a - b - c for a, b, c in zip(joint, marginal_t, marginal_h, strict=True)]
    return [
        {"observations": len(rows), "joint_variance": v, "h_squared": pvariance(interaction) / v}
    ]


def series(rows):
    return [float(row["cnt"]) for row in sorted(rows, key=lambda row: row["dteday"])]


def circular(rows):
    y = series(rows)[:728]
    blocks = [mean((y + y[:6])[i : i + 7]) for i in range(len(y))]
    return [
        {
            "observations": len(y),
            "blocks_per_replicate": 104,
            "bootstrap_mean": mean(blocks),
            "bootstrap_standard_error": math.sqrt(pvariance(blocks) / 104),
            "iid_standard_error": math.sqrt(pvariance(y) / len(y)),
        }
    ]


def pw_data(rows):
    records = sorted(rows, key=lambda row: row["dteday"])
    return (
        [[1.0, float(row["temp"]), float(row["workingday"])] for row in records],
        [math.log(float(row["cnt"])) for row in records],
    )


def pw_rho(x, y, beta):
    e = [actual - dot(row, beta) for row, actual in zip(x, y, strict=True)]
    return dot(e[:-1], e[1:]) / dot(e[:-1], e[:-1])


def prais_winsten(rows):
    x, y = pw_data(rows)
    beta = least_squares(x, y)
    for _ in range(400):
        rho = pw_rho(x, y, beta)
        weight = math.sqrt(1 - rho * rho)
        xw = [[weight * v for v in x[0]]] + [
            [b - rho * a for a, b in zip(left, right, strict=True)] for left, right in pairwise(x)
        ]
        yw = [weight * y[0]] + [b - rho * a for a, b in pairwise(y)]
        next_beta = least_squares(xw, yw)
        error = max(abs(b - a) for a, b in zip(beta, next_beta, strict=True))
        beta = next_beta
        if error < 1e-11:
            return [
                dict(
                    zip(
                        ("intercept", "temp", "workingday", "rho"),
                        [*beta, pw_rho(x, y, beta)],
                        strict=True,
                    )
                )
            ]
    raise ValueError("Prais–Winsten did not converge")


def previous_forecasts(rows):
    records = sorted(rows, key=lambda row: row["dteday"])
    items = [(float(r["cnt"]), float(r["casual"]), float(r["registered"])) for r in records]
    forecasts = [
        (
            mean(r[0] for r in items[i - 14 : i]),
            items[i - 7][1],
            mean(r[2] for r in items[i - 7 : i]),
        )
        for i in range(14, len(items))
    ]
    return forecasts, items[14:]


def mint_rows(base, projected, observed):
    return [
        {
            "series": name,
            "test_days": len(observed),
            "base_mae": float(
                mean(abs(p[i] - truth[i]) for p, truth in zip(base, observed, strict=True))
            ),
            "reconciled_mae": float(
                mean(abs(p[i] - truth[i]) for p, truth in zip(projected, observed, strict=True))
            ),
        }
        for i, name in enumerate(("total", "casual", "registered"))
    ]


def mint(rows):
    forecasts, observed = previous_forecasts(rows)
    errors = [
        [a - b for a, b in zip(forecast, target, strict=True)]
        for forecast, target in zip(forecasts[:486], observed[:486], strict=True)
    ]
    cols = list(zip(*errors, strict=True))
    sigma = [[covariance(a, b) for b in cols] for a in cols]
    c = [1, -1, -1]
    sc = [dot(row, c) for row in sigma]
    factor = dot(c, sc)
    corrected = [
        [a - b * dot(row, c) / factor for a, b in zip(row, sc, strict=True)]
        for row in forecasts[486:]
    ]
    return mint_rows(forecasts[486:], corrected, observed[486:])


def reference(method, rows):
    return {
        "fitted_partial_dependence_interaction_strength": fit_h,
        "circular_block_bootstrap_exact_mean_uncertainty": circular,
        "prais_winsten_serial_error_regression": prais_winsten,
        "minimum_trace_coherent_forecast_reconciliation": mint,
    }[method](rows)


def oracle(method, rows):
    import numpy as np
    from scipy.optimize import root

    if method == "fitted_partial_dependence_interaction_strength":
        x, y = design(rows)
        x = np.array(x)
        q, r = np.linalg.qr(x)
        b0, bt, bh, bw, bth = np.linalg.solve(r, q.T @ y)
        t, h, w = x[:, 1:4].T
        joint = (b0 + bt * t[:, None] + bh * h[:, None] + bw * w + bth * (t * h)[:, None]).mean(
            axis=1
        )
        marginal_t = (b0 + bt * t[:, None] + bh * h + bw * w + bth * t[:, None] * h).mean(axis=1)
        marginal_h = (b0 + bt * t + bh * h[:, None] + bw * w + bth * h[:, None] * t).mean(axis=1)
        v = np.var(joint)
        return [
            {
                "observations": len(rows),
                "joint_variance": float(v),
                "h_squared": float(np.var(joint - marginal_t - marginal_h) / v),
            }
        ]
    if method == "circular_block_bootstrap_exact_mean_uncertainty":
        y = np.array(series(rows)[:728])
        a = np.convolve(np.pad(y, (0, 6), mode="wrap"), np.ones(7) / 7, mode="valid")
        return [
            {
                "observations": len(y),
                "blocks_per_replicate": 104,
                "bootstrap_mean": float(a.mean()),
                "bootstrap_standard_error": float(a.std() / math.sqrt(104)),
                "iid_standard_error": float(y.std() / math.sqrt(len(y))),
            }
        ]
    if method == "prais_winsten_serial_error_regression":
        x, y = (np.array(data) for data in pw_data(rows))

        def step(parameters):
            beta, rho = parameters[:3], parameters[3]
            residuals = y - x @ beta
            scale = math.sqrt(1 - rho * rho)
            xw = np.vstack([x[0] * scale, x[1:] - rho * x[:-1]])
            ew = np.r_[residuals[0] * scale, residuals[1:] - rho * residuals[:-1]]
            return np.r_[xw.T @ ew, residuals[:-1] @ (residuals[1:] - rho * residuals[:-1])]

        beta = np.linalg.lstsq(x, y, rcond=None)[0]
        fitted = root(step, np.r_[beta, 0.4], tol=1e-11)
        if np.linalg.norm(fitted.fun) > 1e-8:
            raise ValueError("Prais–Winsten estimating equations did not converge")
        return [
            dict(zip(("intercept", "temp", "workingday", "rho"), map(float, fitted.x), strict=True))
        ]
    f, y = (np.array(items) for items in previous_forecasts(rows))
    sigma = np.cov((f[:486] - y[:486]).T)
    aggregation = np.array([[1, 1], [1, 0], [0, 1]])
    left = np.linalg.solve(sigma, aggregation).T
    projected = (aggregation @ np.linalg.solve(left @ aggregation, left)) @ f[486:].T
    return mint_rows(f[486:], projected.T, y[486:])
