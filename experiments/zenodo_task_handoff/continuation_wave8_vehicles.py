"""Instrumental variables, decomposition and sparse estimators on the auto-mpg table."""

from itertools import accumulate
from math import fsum, sqrt

_ANCHOR = "task_zenodo_20445_least_absolute_deviations_line"
_DATA = "benchmark/datasets/multivariate.csv"
_PREDICTORS = ("cyl", "displ", "hp", "weight", "accel", "yr")

CASES = {
    "overidentified_two_stage_least_squares": (
        _ANCHOR,
        _DATA,
        "Estimate mpg = a + b*accel + c*weight by two-stage least squares, treating weight as "
        "endogenous with excluded instruments displ and cyl (an illustrative specification; "
        "instrument validity is not claimed). First regress weight on an intercept, accel, "
        "displ and cyl. Then regress mpg on an intercept, accel and the fitted weight. Return "
        "one row with intercept, accel, weight, first_stage_f (F statistic for dropping both "
        "excluded instruments from the first stage) and sargan (row count times the R-squared "
        "from regressing the structural residuals, computed with actual weight, on all "
        "instruments and the intercept).",
        "NumPy projection-matrix form of the estimator.",
    ),
    "threefold_oaxaca_blinder_mean_gap": (
        _ANCHOR,
        _DATA,
        "Split rows into group A (origin not equal to 1) and group B (origin equal to 1). In "
        "each group fit OLS of mpg on an intercept, weight, hp and yr. Decompose mean mpg of A "
        "minus B in the threefold form with group B as reference: endowments = (xbar_A - "
        "xbar_B) dot beta_B, coefficients = xbar_B dot (beta_A - beta_B), interaction = "
        "(xbar_A - xbar_B) dot (beta_A - beta_B). Return one row with count_a, count_b, gap, "
        "endowments, coefficients and interaction.",
        "NumPy least squares per group.",
    ),
    "exact_total_variation_denoising": (
        _ANCHOR,
        _DATA,
        "Order rows by weight and then mpg, both increasing, and let y be mpg in that order. "
        "Find the exact minimizer x of one half the sum of (y_i-x_i)^2 plus 20 times the sum "
        "of |x_(i+1)-x_i|. Return one row with pieces (maximal constant runs, treating "
        "neighbors within 1e-6 as equal), first_value, last_value, total_variation and "
        "objective.",
        "SciPy bounded-variable least squares on the dual problem.",
    ),
    "orthogonal_matching_pursuit_selection": (
        _ANCHOR,
        _DATA,
        "Center mpg, and center each of cyl, displ, hp, weight, accel and yr and scale it to "
        "unit Euclidean norm. Run three steps of orthogonal matching pursuit: pick the unused "
        "predictor with the largest absolute inner product with the current residual (ties by "
        "the listed order), refit least squares of centered mpg on all picked predictors, and "
        "update the residual. Return one row per step with step, predictor, correlation (that "
        "absolute inner product) and residual_sum_squares after refitting.",
        "NumPy least squares refits.",
    ),
}
DIVERSITY = {
    "overidentified_two_stage_least_squares": "Instrumental variables with overidentification.",
    "threefold_oaxaca_blinder_mean_gap": "Decomposes a group mean gap into model components.",
    "exact_total_variation_denoising": "Piecewise-constant fused signal estimation.",
    "orthogonal_matching_pursuit_selection": "Greedy sparse approximation with refitting.",
}


def _solve(matrix, target):
    a = [list(row) + [t] for row, t in zip(matrix, target, strict=True)]
    n = len(a)
    for i in range(n):
        pivot = max(range(i, n), key=lambda k: abs(a[k][i]))
        a[i], a[pivot] = a[pivot], a[i]
        for j in range(i + 1, n):
            factor = a[j][i] / a[i][i]
            a[j] = [p - factor * q for p, q in zip(a[j], a[i], strict=True)]
    x = [0.0] * n
    for i in reversed(range(n)):
        x[i] = (a[i][n] - fsum(a[i][k] * x[k] for k in range(i + 1, n))) / a[i][i]
    return x


def _dot(a, b):
    return fsum(p * q for p, q in zip(a, b, strict=True))


def _ols(design, y):
    centers = [0.0] + [fsum(c) / len(c) for c in list(zip(*design, strict=True))[1:]]
    shifted = [[v - m for v, m in zip(row, centers, strict=True)] for row in design]
    columns = list(zip(*shifted, strict=True))
    beta = _solve([[_dot(a, b) for b in columns] for a in columns], [_dot(a, y) for a in columns])
    beta[0] -= _dot(centers[1:], beta[1:])
    return beta


def _residuals(design, y, beta):
    return [t - _dot(row, beta) for row, t in zip(design, y, strict=True)]


def _column(rows, name):
    return [float(row[name]) for row in rows]


def _two_stage(rows):
    y, accel, weight, displ, cyl = (
        _column(rows, n) for n in ("mpg", "accel", "weight", "displ", "cyl")
    )
    n = len(y)
    z = [[1.0, a, d, c] for a, d, c in zip(accel, displ, cyl, strict=True)]
    restricted = [[1.0, a] for a in accel]
    first = _ols(z, weight)
    full_rss = fsum(e * e for e in _residuals(z, weight, first))
    small = _residuals(restricted, weight, _ols(restricted, weight))
    f_statistic = (fsum(e * e for e in small) - full_rss) / 2 / (full_rss / (n - 4))
    fitted = [[1.0, a, _dot(row, first)] for a, row in zip(accel, z, strict=True)]
    beta = _ols(fitted, y)
    errors = _residuals([[1.0, a, w] for a, w in zip(accel, weight, strict=True)], y, beta)
    auxiliary = _residuals(z, errors, _ols(z, errors))
    center = fsum(errors) / n
    total = fsum((e - center) ** 2 for e in errors)
    sargan = n * (1 - fsum(e * e for e in auxiliary) / total)
    return [
        {
            "intercept": beta[0],
            "accel": beta[1],
            "weight": beta[2],
            "first_stage_f": f_statistic,
            "sargan": sargan,
        }
    ]


def _oaxaca(rows):
    parts = {}
    for key in ("a", "b"):
        subset = [r for r in rows if (float(r["origin"]) == 1) == (key == "b")]
        design = [[1.0, float(r["weight"]), float(r["hp"]), float(r["yr"])] for r in subset]
        y = _column(subset, "mpg")
        means = [fsum(c) / len(c) for c in zip(*design, strict=True)]
        parts[key] = (len(subset), fsum(y) / len(y), means, _ols(design, y))
    na, ya, xa, ba = parts["a"]
    nb, yb, xb, bb = parts["b"]
    dx = [p - q for p, q in zip(xa, xb, strict=True)]
    db = [p - q for p, q in zip(ba, bb, strict=True)]
    return [
        {
            "count_a": na,
            "count_b": nb,
            "gap": ya - yb,
            "endowments": _dot(dx, bb),
            "coefficients": _dot(xb, db),
            "interaction": _dot(dx, db),
        }
    ]


def _signal(rows):
    return [m for _, m in sorted((float(r["weight"]), float(r["mpg"])) for r in rows)]


def _taut_string(y, penalty):
    n = len(y)
    total = [0.0, *accumulate(y)]
    lower = [t - penalty for t in total]
    upper = [t + penalty for t in total]
    lower[0] = upper[0] = total[0]
    lower[n] = upper[n] = total[n]
    x, start, height = [], 0, 0.0
    while start < n:
        low, high = float("-inf"), float("inf")
        low_at = high_at = start
        for k in range(start + 1, n + 1):
            a = (lower[k] - height) / (k - start)
            b = (upper[k] - height) / (k - start)
            if a > high:
                end, slope, height_end = high_at, high, upper[high_at]
                break
            if b < low:
                end, slope, height_end = low_at, low, lower[low_at]
                break
            if a >= low:
                low, low_at = a, k
            if b <= high:
                high, high_at = b, k
        else:
            end, slope, height_end = n, (total[n] - height) / (n - start), total[n]
        x.extend([slope] * (end - start))
        start, height = end, height_end
    return x


def _tv_row(y, x):
    steps = [abs(b - a) for a, b in zip(x, x[1:], strict=False)]
    variation = fsum(steps)
    return [
        {
            "pieces": 1 + sum(s > 1e-6 for s in steps),
            "first_value": float(x[0]),
            "last_value": float(x[-1]),
            "total_variation": variation,
            "objective": 0.5 * fsum((p - q) ** 2 for p, q in zip(y, x, strict=True))
            + 20 * variation,
        }
    ]


def _total_variation(rows):
    y = _signal(rows)
    return _tv_row(y, _taut_string(y, 20.0))


def _pursuit(rows):
    y = _column(rows, "mpg")
    center = fsum(y) / len(y)
    y = [v - center for v in y]
    columns = {}
    for name in _PREDICTORS:
        values = _column(rows, name)
        mean = fsum(values) / len(values)
        norm = sqrt(fsum((v - mean) ** 2 for v in values))
        columns[name] = [(v - mean) / norm for v in values]
    chosen, residual, result = [], y, []
    for step in (1, 2, 3):
        scores = {n: abs(_dot(columns[n], residual)) for n in _PREDICTORS if n not in chosen}
        name = max(scores, key=scores.get)
        chosen.append(name)
        gram = [[_dot(columns[a], columns[b]) for b in chosen] for a in chosen]
        beta = _solve(gram, [_dot(columns[a], y) for a in chosen])
        residual = [
            t - fsum(b * columns[a][i] for a, b in zip(chosen, beta, strict=True))
            for i, t in enumerate(y)
        ]
        result.append(
            {
                "step": step,
                "predictor": name,
                "correlation": scores[name],
                "residual_sum_squares": fsum(e * e for e in residual),
            }
        )
    return result


def reference(method, rows):
    """Calculate the result using only the Python standard library."""
    return {
        "overidentified_two_stage_least_squares": _two_stage,
        "threefold_oaxaca_blinder_mean_gap": _oaxaca,
        "exact_total_variation_denoising": _total_variation,
        "orthogonal_matching_pursuit_selection": _pursuit,
    }[method](rows)


def _two_stage_oracle(rows):
    import numpy as np

    y, accel, weight, displ, cyl = (
        np.array(_column(rows, n)) for n in ("mpg", "accel", "weight", "displ", "cyl")
    )
    one = np.ones_like(y)
    z = np.column_stack([one, accel, displ, cyl])
    x = np.column_stack([one, accel, weight])

    def fit(design, target):
        return target - design @ np.linalg.lstsq(design, target, rcond=None)[0]

    projected = np.column_stack([one, accel, weight - fit(z, weight)])
    beta = np.linalg.solve(projected.T @ x, projected.T @ y)
    full = np.sum(fit(z, weight) ** 2)
    small = np.sum(fit(z[:, :2], weight) ** 2)
    errors = y - x @ beta
    sargan = len(y) * (1 - np.sum(fit(z, errors) ** 2) / np.sum((errors - errors.mean()) ** 2))
    return [
        {
            "intercept": float(beta[0]),
            "accel": float(beta[1]),
            "weight": float(beta[2]),
            "first_stage_f": float((small - full) / 2 / (full / (len(y) - 4))),
            "sargan": float(sargan),
        }
    ]


def _oaxaca_oracle(rows):
    import numpy as np

    data = np.array([[float(r[n]) for n in ("mpg", "weight", "hp", "yr", "origin")] for r in rows])
    out = []
    for mask in (data[:, 4] != 1, data[:, 4] == 1):
        x = np.column_stack([np.ones(mask.sum()), data[mask, 1:4]])
        y = data[mask, 0]
        out.append((int(mask.sum()), y.mean(), x.mean(0), np.linalg.lstsq(x, y, rcond=None)[0]))
    (na, ya, xa, ba), (nb, yb, xb, bb) = out
    return [
        {
            "count_a": na,
            "count_b": nb,
            "gap": float(ya - yb),
            "endowments": float((xa - xb) @ bb),
            "coefficients": float(xb @ (ba - bb)),
            "interaction": float((xa - xb) @ (ba - bb)),
        }
    ]


def _total_variation_oracle(rows):
    import numpy as np
    from scipy.optimize import lsq_linear

    y = np.array(_signal(rows))
    difference = np.diff(np.eye(len(y)), axis=0)
    solution = lsq_linear(difference.T, y, bounds=(-20, 20), method="bvls", tol=1e-14,
                          max_iter=20000)
    x = y - difference.T @ solution.x
    return _tv_row(list(map(float, y)), list(map(float, x)))


def _pursuit_oracle(rows):
    import numpy as np

    y = np.array(_column(rows, "mpg"))
    y -= y.mean()
    x = np.array([_column(rows, n) for n in _PREDICTORS]).T
    x -= x.mean(0)
    x /= np.linalg.norm(x, axis=0)
    chosen, residual, out = [], y, []
    for step in (1, 2, 3):
        score = np.abs(x.T @ residual)
        score[chosen] = -1
        index = int(score.argmax())
        chosen.append(index)
        residual = y - x[:, chosen] @ np.linalg.lstsq(x[:, chosen], y, rcond=None)[0]
        out.append(
            {
                "step": step,
                "predictor": _PREDICTORS[index],
                "correlation": float(score[index]),
                "residual_sum_squares": float(residual @ residual),
            }
        )
    return out


def oracle(method, rows):
    """Run the second calculation written by the same curator with other algorithms."""
    return {
        "overidentified_two_stage_least_squares": _two_stage_oracle,
        "threefold_oaxaca_blinder_mean_gap": _oaxaca_oracle,
        "exact_total_variation_denoising": _total_variation_oracle,
        "orthogonal_matching_pursuit_selection": _pursuit_oracle,
    }[method](rows)
