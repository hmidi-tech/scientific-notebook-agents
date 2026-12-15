"""Microstructure, spectral and nonlinear time-series methods on published daily prices."""

from collections import defaultdict
from math import atan2, ceil, cos, exp, fsum, log, sin, sqrt

_ANCHOR = "task_zenodo_999_parkinson_range_variance"
_DATA = "benchmark/datasets/series.csv"
_FOUR = ("AAPL", "GOOG", "IBM", "MSFT")
_PER = "Process each ticker separately in increasing date order and sort output by ticker. "
_RETURNS = "Returns are differences of consecutive natural logs of adjusted_close. "

CASES = {
    "corwin_schultz_high_low_spread": (
        _ANCHOR,
        _DATA,
        _PER + "Estimate the Corwin-Schultz bid-ask spread from every pair of consecutive "
        "sessions using columns high and low, without overnight adjustment. Let beta be the sum "
        "of the two squared log(high/low) values, gamma the squared log of the two-day maximum "
        "high over minimum low, k=3-2*sqrt(2), alpha=(sqrt(2*beta)-sqrt(beta))/k-sqrt(gamma/k) "
        "and S=2*(exp(alpha)-1)/(1+exp(alpha)), with negative S set to zero. Return ticker, "
        "pairs, mean_spread and zero_fraction.",
        "NumPy vectorized two-day windows.",
    ),
    "marchenko_pastur_eigenvalue_clipping": (
        _ANCHOR,
        _DATA,
        "Use dates shared by AAPL, GOOG, IBM and MSFT in increasing order. " + _RETURNS +
        "Take the 4 by 4 return correlation matrix with T return observations. Replace all "
        "eigenvalues not above (1+sqrt(4/T))^2 by their average, rebuild the matrix, and "
        "rescale it to a unit diagonal. Return one row per unordered pair in alphabetical order "
        "with first, second, raw_correlation, cleaned_correlation and retained_factors (number "
        "of eigenvalues above the bound, repeated).",
        "NumPy symmetric eigendecomposition.",
    ),
    "recurrence_quantification_determinism": (
        _ANCHOR,
        _DATA,
        _PER + _RETURNS + "Use the last 500 returns. Embed them in dimension 3 with delay 1. "
        "Two states recur when their maximum-norm distance is at most the population standard "
        "deviation of those 500 returns. Exclude the main diagonal and count ordered pairs. "
        "Return ticker, recurrence_rate (share of ordered pairs that recur), determinism (share "
        "of recurrent points lying on diagonal lines of at least 2 points) and longest_line.",
        "NumPy recurrence matrix with per-diagonal run lengths.",
    ),
    "matrix_profile_motif_and_discord": (
        _ANCHOR,
        _DATA,
        _PER + "Take the last 300 values of log adjusted_close. Z-normalize every window of 20 "
        "consecutive values with its own mean and population standard deviation. For each "
        "window find the smallest Euclidean distance to windows whose start differs by at "
        "least 10, rounding distances to 9 decimals before comparisons. The motif is the "
        "window with the smallest such distance and the discord the one with the largest, ties "
        "by earlier start. Starts are numbered from 1. Return ticker, motif_start, "
        "motif_neighbor (earliest nearest window), motif_distance, discord_start and "
        "discord_distance, with the distances rounded to 6 decimals.",
        "NumPy z-normalized window matrix.",
    ),
    "singular_spectrum_rank_two_reconstruction": (
        _ANCHOR,
        _DATA,
        _PER + "Take the last 250 values of log adjusted_close and subtract their mean. Perform "
        "singular spectrum analysis with window length 30: build the Hankel trajectory matrix, "
        "keep its two leading singular components, average along antidiagonals, then add the "
        "mean back. Return ticker, first_share and second_share (squared singular values over "
        "the total of all squared singular values), rmse (reconstruction against the 250 "
        "values) and last_value (final reconstructed log price).",
        "NumPy SVD of the trajectory matrix.",
    ),
    "natural_visibility_graph_degrees": (
        _ANCHOR,
        _DATA,
        _PER + "Take the last 300 adjusted_close values, round each to 4 decimals, and build "
        "their natural visibility graph: times i<j are linked when every intermediate value "
        "lies strictly below the straight line from point i to point j. Evaluate that "
        "comparison exactly, for example in integer units of 0.0001. "
        "Return ticker, edges, mean_degree, max_degree "
        "and hub_position (1-based position of the earliest node with maximum degree).",
        "NumPy running-maximum slope scan.",
    ),
    "runs_declustered_extremal_index": (
        _ANCHOR,
        _DATA,
        _PER + _RETURNS + "Define losses as negated returns and the threshold as the loss at "
        "1-based position ceil(0.95*n) of the ascending losses. Exceedances are losses strictly "
        "above it. Using runs declustering, start a new cluster when the positions of "
        "successive exceedances differ by more than 5. Return ticker, threshold, exceedances, "
        "clusters and extremal_index (clusters divided by exceedances).",
        "NumPy index differences of exceedance positions.",
    ),
}
DIVERSITY = {
    "corwin_schultz_high_low_spread": "Infers a liquidity cost from two-day price ranges.",
    "marchenko_pastur_eigenvalue_clipping": "Random-matrix noise filtering of correlations.",
    "recurrence_quantification_determinism": "Phase-space recurrence structure.",
    "matrix_profile_motif_and_discord": "Shape-based motif and anomaly discovery.",
    "singular_spectrum_rank_two_reconstruction": "Data-adaptive trend decomposition.",
    "natural_visibility_graph_degrees": "Maps a series to a geometric visibility network.",
    "runs_declustered_extremal_index": "Measures temporal clustering of extremes.",
}


def _history(rows):
    groups = defaultdict(dict)
    for row in rows:
        groups[row["ticker"]][row["date"]] = row
    return {t: [days[d] for d in sorted(days)] for t, days in sorted(groups.items())}


def _closes(history):
    return [float(r["adjusted_close"]) for r in history]


def _log_returns(history):
    p = _closes(history)
    return [log(b / a) for a, b in zip(p, p[1:], strict=False)]


def _spread_row(ticker, values):
    return {
        "ticker": ticker,
        "pairs": len(values),
        "mean_spread": fsum(values) / len(values),
        "zero_fraction": sum(v == 0 for v in values) / len(values),
    }


def _spread(rows):
    out = []
    k = 3 - 2 * sqrt(2)
    for ticker, history in _history(rows).items():
        hl = [(float(r["high"]), float(r["low"])) for r in history]
        values = []
        for (h1, l1), (h2, l2) in zip(hl, hl[1:], strict=False):
            beta = log(h1 / l1) ** 2 + log(h2 / l2) ** 2
            gamma = log(max(h1, h2) / min(l1, l2)) ** 2
            alpha = (sqrt(2 * beta) - sqrt(beta)) / k - sqrt(gamma / k)
            values.append(max(0.0, 2 * (exp(alpha) - 1) / (1 + exp(alpha))))
        out.append(_spread_row(ticker, values))
    return out


def _jacobi(matrix):
    a = [list(row) for row in matrix]
    n = len(a)
    v = [[float(i == j) for j in range(n)] for i in range(n)]
    scale = max(abs(a[i][i]) for i in range(n))
    for _ in range(60):
        if max(abs(a[p][q]) for p in range(n) for q in range(n) if p != q) < 1e-15 * scale:
            break
        for p in range(n):
            for q in range(p + 1, n):
                if abs(a[p][q]) < 1e-18 * scale:
                    continue
                angle = 0.5 * atan2(2 * a[p][q], a[q][q] - a[p][p])
                c, s = cos(angle), sin(angle)
                for k in range(n):
                    a[k][p], a[k][q] = c * a[k][p] - s * a[k][q], s * a[k][p] + c * a[k][q]
                    v[k][p], v[k][q] = c * v[k][p] - s * v[k][q], s * v[k][p] + c * v[k][q]
                for k in range(n):
                    a[p][k], a[q][k] = c * a[p][k] - s * a[q][k], s * a[p][k] + c * a[q][k]
    return sorted(((a[i][i], [v[k][i] for k in range(n)]) for i in range(n)), reverse=True)


def _aligned(rows):
    history = _history(rows)
    by_date = {t: {r["date"]: float(r["adjusted_close"]) for r in history[t]} for t in _FOUR}
    dates = sorted(set.intersection(*(set(by_date[t]) for t in _FOUR)))
    return [
        [log(by_date[t][b] / by_date[t][a]) for a, b in zip(dates, dates[1:], strict=False)]
        for t in _FOUR
    ]


def _pair_rows(raw, cleaned, retained):
    return [
        {
            "first": _FOUR[i],
            "second": _FOUR[j],
            "raw_correlation": float(raw[i][j]),
            "cleaned_correlation": float(cleaned[i][j]),
            "retained_factors": int(retained),
        }
        for i in range(4)
        for j in range(i + 1, 4)
    ]


def _clipping(rows):
    series = _aligned(rows)
    t = len(series[0])
    z = []
    for column in series:
        center = fsum(column) / t
        scale = sqrt(fsum((v - center) ** 2 for v in column))
        z.append([(v - center) / scale for v in column])
    raw = [[fsum(p * q for p, q in zip(a, b, strict=True)) for b in z] for a in z]
    pairs = _jacobi(raw)
    bound = (1 + sqrt(4 / t)) ** 2
    retained = sum(value > bound for value, _ in pairs)
    rest = [value for value, _ in pairs if value <= bound]
    average = fsum(rest) / len(rest)
    values = [value if value > bound else average for value, _ in pairs]
    rebuilt = [
        [fsum(values[k] * pairs[k][1][i] * pairs[k][1][j] for k in range(4)) for j in range(4)]
        for i in range(4)
    ]
    cleaned = [
        [rebuilt[i][j] / sqrt(rebuilt[i][i] * rebuilt[j][j]) for j in range(4)] for i in range(4)
    ]
    return _pair_rows(raw, cleaned, retained)


def _std(values):
    center = fsum(values) / len(values)
    return center, sqrt(fsum((v - center) ** 2 for v in values) / len(values))


def _recurrence(rows):
    out = []
    for ticker, history in _history(rows).items():
        r = _log_returns(history)[-500:]
        radius = _std(r)[1]
        states = [r[i : i + 3] for i in range(len(r) - 2)]
        m = len(states)
        total = on_lines = longest = 0
        for offset in range(1, m):
            run = 0
            for i in range(m - offset + 1):
                hit = i < m - offset and (
                    max(abs(a - b) for a, b in zip(states[i], states[i + offset], strict=True))
                    <= radius
                )
                if hit:
                    run += 1
                    continue
                total += 2 * run
                if run >= 2:
                    on_lines += 2 * run
                longest = max(longest, run)
                run = 0
        out.append(
            {
                "ticker": ticker,
                "recurrence_rate": total / (m * (m - 1)),
                "determinism": on_lines / total,
                "longest_line": longest,
            }
        )
    return out


def _profile_row(ticker, profile, neighbors):
    motif = min(range(len(profile)), key=lambda i: (profile[i], i))
    discord = min(range(len(profile)), key=lambda i: (-profile[i], i))
    return {
        "ticker": ticker,
        "motif_start": motif + 1,
        "motif_neighbor": int(neighbors[motif]) + 1,
        "motif_distance": round(float(profile[motif]), 6),
        "discord_start": discord + 1,
        "discord_distance": round(float(profile[discord]), 6),
    }


def _matrix_profile(rows):
    out = []
    for ticker, history in _history(rows).items():
        y = [log(v) for v in _closes(history)[-300:]]
        windows = []
        for i in range(len(y) - 19):
            center, scale = _std(y[i : i + 20])
            windows.append([(v - center) / scale for v in y[i : i + 20]])
        profile, neighbors = [], []
        for i, a in enumerate(windows):
            best = min(
                (round(sqrt(fsum((p - q) ** 2 for p, q in zip(a, b, strict=True))), 9), j)
                for j, b in enumerate(windows)
                if abs(i - j) >= 10
            )
            profile.append(best[0])
            neighbors.append(best[1])
        out.append(_profile_row(ticker, profile, neighbors))
    return out


def _singular(rows):
    out = []
    for ticker, history in _history(rows).items():
        y = [log(v) for v in _closes(history)[-250:]]
        center = fsum(y) / len(y)
        c = [v - center for v in y]
        columns = [c[j : j + 30] for j in range(len(c) - 29)]
        gram = [[fsum(col[a] * col[b] for col in columns) for b in range(30)] for a in range(30)]
        pairs = _jacobi(gram)
        sums = [0.0] * len(c)
        counts = [0] * len(c)
        for j, col in enumerate(columns):
            loads = [fsum(u * v for u, v in zip(vec, col, strict=True)) for _, vec in pairs[:2]]
            for a in range(30):
                sums[a + j] += loads[0] * pairs[0][1][a] + loads[1] * pairs[1][1][a]
                counts[a + j] += 1
        fit = [s / n + center for s, n in zip(sums, counts, strict=True)]
        total = fsum(gram[i][i] for i in range(30))
        out.append(
            {
                "ticker": ticker,
                "first_share": pairs[0][0] / total,
                "second_share": pairs[1][0] / total,
                "rmse": sqrt(fsum((a - b) ** 2 for a, b in zip(y, fit, strict=True)) / len(y)),
                "last_value": fit[-1],
            }
        )
    return out


def _degree_row(ticker, degree):
    top = max(degree)
    return {
        "ticker": ticker,
        "edges": sum(degree) // 2,
        "mean_degree": sum(degree) / len(degree),
        "max_degree": top,
        "hub_position": degree.index(top) + 1,
    }


def _visibility(rows):
    out = []
    for ticker, history in _history(rows).items():
        y = [round(v * 10000) for v in _closes(history)[-300:]]
        degree = [0] * len(y)
        for i in range(len(y)):
            for j in range(i + 1, len(y)):
                if all(
                    (y[k] - y[j]) * (j - i) < (y[i] - y[j]) * (j - k) for k in range(i + 1, j)
                ):
                    degree[i] += 1
                    degree[j] += 1
        out.append(_degree_row(ticker, degree))
    return out


def _extremal_row(ticker, threshold, count, clusters):
    return {
        "ticker": ticker,
        "threshold": float(threshold),
        "exceedances": int(count),
        "clusters": int(clusters),
        "extremal_index": int(clusters) / int(count),
    }


def _extremal(rows):
    out = []
    for ticker, history in _history(rows).items():
        losses = [-v for v in _log_returns(history)]
        threshold = sorted(losses)[ceil(0.95 * len(losses)) - 1]
        hits = [i for i, v in enumerate(losses) if v > threshold]
        clusters = 1 + sum(b - a > 5 for a, b in zip(hits, hits[1:], strict=False))
        out.append(_extremal_row(ticker, threshold, len(hits), clusters))
    return out


def reference(method, rows):
    """Calculate the result using only the Python standard library."""
    return {
        "corwin_schultz_high_low_spread": _spread,
        "marchenko_pastur_eigenvalue_clipping": _clipping,
        "recurrence_quantification_determinism": _recurrence,
        "matrix_profile_motif_and_discord": _matrix_profile,
        "singular_spectrum_rank_two_reconstruction": _singular,
        "natural_visibility_graph_degrees": _visibility,
        "runs_declustered_extremal_index": _extremal,
    }[method](rows)


def _spread_oracle(rows):
    import numpy as np

    out = []
    k = 3 - 2 * np.sqrt(2)
    for ticker, history in _history(rows).items():
        h = np.array([float(r["high"]) for r in history])
        low = np.array([float(r["low"]) for r in history])
        ranges = np.log(h / low) ** 2
        beta = ranges[1:] + ranges[:-1]
        gamma = np.log(np.maximum(h[1:], h[:-1]) / np.minimum(low[1:], low[:-1])) ** 2
        alpha = (np.sqrt(2 * beta) - np.sqrt(beta)) / k - np.sqrt(gamma / k)
        values = np.maximum(0, 2 * np.tanh(alpha / 2))
        out.append(_spread_row(ticker, [float(v) for v in values]))
    return out


def _clipping_oracle(rows):
    import numpy as np

    series = np.array(_aligned(rows))
    raw = np.corrcoef(series)
    values, vectors = np.linalg.eigh(raw)
    above = values > (1 + np.sqrt(4 / series.shape[1])) ** 2
    values = np.where(above, values, values[~above].mean())
    rebuilt = (vectors * values) @ vectors.T
    scale = np.sqrt(np.diag(rebuilt))
    return _pair_rows(raw, rebuilt / np.outer(scale, scale), above.sum())


def _recurrence_oracle(rows):
    import numpy as np

    out = []
    for ticker, history in _history(rows).items():
        r = np.array(_log_returns(history)[-500:])
        states = np.column_stack([r[:-2], r[1:-1], r[2:]])
        hits = np.abs(states[:, None] - states[None]).max(axis=2) <= r.std()
        np.fill_diagonal(hits, False)
        m = len(states)
        lengths = []
        for offset in range(1 - m, m):
            if offset:
                line = np.r_[0, np.diagonal(hits, offset).astype(int), 0]
                change = np.diff(line)
                lengths.extend(np.flatnonzero(change == -1) - np.flatnonzero(change == 1))
        lengths = np.array(lengths)
        out.append(
            {
                "ticker": ticker,
                "recurrence_rate": float(hits.sum() / (m * (m - 1))),
                "determinism": float(lengths[lengths >= 2].sum() / lengths.sum()),
                "longest_line": int(lengths.max()),
            }
        )
    return out


def _matrix_profile_oracle(rows):
    import numpy as np
    from numpy.lib.stride_tricks import sliding_window_view

    out = []
    for ticker, history in _history(rows).items():
        w = sliding_window_view(np.log(_closes(history)[-300:]), 20)
        z = (w - w.mean(1, keepdims=True)) / w.std(1, keepdims=True)
        d = np.round(np.linalg.norm(z[:, None] - z[None], axis=2), 9)
        index = np.arange(len(z))
        d[np.abs(index[:, None] - index[None]) < 10] = np.inf
        out.append(_profile_row(ticker, list(d.min(1)), d.argmin(1)))
    return out


def _singular_oracle(rows):
    import numpy as np

    out = []
    for ticker, history in _history(rows).items():
        y = np.log(_closes(history)[-250:])
        c = y - y.mean()
        trajectory = np.array([c[j : j + 30] for j in range(len(c) - 29)]).T
        u, s, vt = np.linalg.svd(trajectory, full_matrices=False)
        low = (u[:, :2] * s[:2]) @ vt[:2]
        flipped = low[::-1]
        fit = np.array([flipped.diagonal(k).mean() for k in range(-29, low.shape[1])]) + y.mean()
        out.append(
            {
                "ticker": ticker,
                "first_share": float(s[0] ** 2 / (s**2).sum()),
                "second_share": float(s[1] ** 2 / (s**2).sum()),
                "rmse": float(np.sqrt(np.mean((y - fit) ** 2))),
                "last_value": float(fit[-1]),
            }
        )
    return out


def _visibility_oracle(rows):
    import numpy as np

    out = []
    for ticker, history in _history(rows).items():
        y = np.array([round(v * 10000) for v in _closes(history)[-300:]], dtype=np.int64)
        degree = np.zeros(len(y), int)
        for i in range(len(y) - 1):
            slopes = (y[i + 1 :] - y[i]) / np.arange(1, len(y) - i)
            highest = np.r_[-np.inf, np.maximum.accumulate(slopes)[:-1]]
            visible = np.flatnonzero(slopes > highest) + i + 1
            degree[i] += len(visible)
            degree[visible] += 1
        out.append(_degree_row(ticker, [int(v) for v in degree]))
    return out


def _extremal_oracle(rows):
    import numpy as np

    out = []
    for ticker, history in _history(rows).items():
        losses = -np.diff(np.log(_closes(history)))
        threshold = np.quantile(losses, 0.95, method="inverted_cdf")
        hits = np.flatnonzero(losses > threshold)
        out.append(_extremal_row(ticker, threshold, len(hits), 1 + (np.diff(hits) > 5).sum()))
    return out


def oracle(method, rows):
    """Run the second calculation written by the same curator with other algorithms."""
    return {
        "corwin_schultz_high_low_spread": _spread_oracle,
        "marchenko_pastur_eigenvalue_clipping": _clipping_oracle,
        "recurrence_quantification_determinism": _recurrence_oracle,
        "matrix_profile_motif_and_discord": _matrix_profile_oracle,
        "singular_spectrum_rank_two_reconstruction": _singular_oracle,
        "natural_visibility_graph_degrees": _visibility_oracle,
        "runs_declustered_extremal_index": _extremal_oracle,
    }[method](rows)
