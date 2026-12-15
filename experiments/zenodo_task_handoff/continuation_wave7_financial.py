"""Historical return distribution and time-series diagnostics."""

from collections import defaultdict
from itertools import combinations, groupby
from math import ceil, fsum, gamma, log, pi, sqrt
from statistics import linear_regression

_TAIL = ("task_zenodo_998_realized_lower_tail_mean", "series.csv")
_RANGE = ("task_zenodo_999_parkinson_range_variance", "series.csv")
_SERIAL = ("task_zenodo_1000_ljung_box_autocorrelation_omnibus", "temporal_models.csv")
_OUTPUT = " Write a JSON array with exactly the specified keys to pred_results/result.json."
_FOUR = ("AAPL", "GOOG", "IBM", "MSFT")
_THREE = ("AAPL", "IBM", "MSFT")
_SCALES = (8, 16, 32, 64)
_WINDOWS = 250
_INITIAL = 25
_PROBABILITY = 0.05
_LAMBDA = 0.94


def _case(anchor, question, evidence):
    task, filename = anchor
    return (
        task,
        f"benchmark/datasets/{filename}",
        f"Read {filename}. {question}" + _OUTPUT,
        evidence,
    )


CASES = {
    "empirical_two_sided_tail_copula": _case(
        _TAIL,
        "For AAPL, GOOG, IBM, and MSFT, retain dates present for all four in ascending order "
        "and compute successive adjusted-close log returns. Within each ticker replace each "
        "return by its average ascending rank divided by n+1, with n the common return count. "
        "For each unordered ticker pair, estimate lower-tail co-exceedance as the fraction "
        "of dates when both scaled ranks are at most 0.05 divided by 0.05. Estimate the "
        "upper-tail counterpart as the fraction of dates when both are above 0.95 divided "
        "by 0.05. Return first, second, observations, lower_tail, and upper_tail in "
        "lexicographic pair order.",
        "SciPy rankdata with NumPy joint-threshold counts.",
    ),
    "ewma_filtered_historical_quantile_forecasts": _case(
        _TAIL,
        "For each ticker compute successive adjusted-close log returns in date order. "
        "Use the mean of the first 25 squared returns as the variance forecast for return 26. "
        "After observing return r_t, update the variance forecast by v_(t+1)=0.94*v_t+0.06*r_t². "
        "From return 26 onward compute z_t=r_t/sqrt(v_t). Once 250 earlier standardized "
        "returns exist, forecast the lower 5% return quantile using sqrt(v_t) times the "
        "13th smallest of those immediately preceding 250 values. Also forecast the lower "
        "tail mean using sqrt(v_t) times the mean of their 13 smallest values. For each "
        "ticker with forecast dates return ticker, forecasts, breaches (actual return strictly "
        "below the quantile forecast q), quantile_loss (mean of (r-q)*(0.05-I(r<q))), "
        "and average_tail_forecast (mean forecast lower-tail return), in ticker order.",
        "SciPy linear filtering for EWMA variances and NumPy rolling partial selections.",
    ),
    "monthly_bipower_tripower_jump_diagnostic": _case(
        _RANGE,
        "Within each ticker compute successive adjusted-close log returns in date order and "
        "assign each return to its ending calendar month. Use months with at least 15 returns. "
        "For a month of n returns let RV=sum r², BV=(pi/2)*n/(n-1)*sum |r_i*r_(i-1)|, and "
        "TQ=n*n/(n-2)*mu^(-3)*sum |r_i*r_(i-1)*r_(i-2)|^(4/3), where "
        "mu=2^(2/3)*Gamma(7/6)/sqrt(pi). Compute the standardized jump contrast as "
        "(RV-BV)/RV divided by sqrt((((pi/2)^2)+pi-5)/n * max(1,TQ/BV²)). "
        "Return ticker, month (YYYY-MM), returns, realized_variation, bipower_variation, "
        "and jump_contrast, sorted by ticker and month. Treat the contrast descriptively "
        "without making a significance claim from daily data.",
        "NumPy lag products and SciPy gamma evaluate independent variation calculations.",
    ),
    "multivariate_gaussian_covariance_break_profile": _case(
        _SERIAL,
        "For AAPL, IBM and MSFT retain dates present for all three in ascending order. "
        "Compute successive adjusted-close log returns and retain the last 400 aligned "
        "return vectors. For each split with 80 through 320 observations in the first "
        "segment, compare separate multivariate Gaussian means and covariance matrices "
        "in the two segments to one shared mean and covariance matrix over all 400. "
        "Let S be the maximum-likelihood covariance with denominator n within each segment "
        "or full sample. The likelihood ratio is n*log(det(S_full)) minus the corresponding "
        "sum of n_segment*log(det(S_segment)) across segments. Take the largest ratio "
        "(ties by earliest split), and return one row with break_after (ending date "
        "of the last return in the first segment, YYYY-MM-DD), first_size, second_size, "
        "and likelihood_ratio.",
        "NumPy recomputes segment covariance matrices directly and uses signed log determinants.",
    ),
    "absolute_return_detrended_fluctuation_exponent": _case(
        _RANGE,
        "For each ticker compute the successive absolute adjusted-close log returns in date "
        "order, subtract their sample mean, and take cumulative sums to form a profile. "
        "At each scale s from 8, 16, 32, and 64, split the profile into consecutive "
        "nonoverlapping blocks of length s starting at the first profile value, discarding "
        "the trailing incomplete block. Fit a separate least-squares line with intercept "
        "to each block against its local time index. Define F(s) as the square root of "
        "the mean squared residual across all retained values at that scale. Regress "
        "log F(s) on log s by least squares with intercept. Return ticker, returns, "
        "dfa_exponent (the slope), and fluctuation_64 (F(64)), sorted by ticker.",
        "SciPy linear detrending over a block matrix and independent NumPy least squares.",
    ),
}
DIVERSITY = {
    "empirical_two_sided_tail_copula": "Measures marginal-rank cross-asset tail co-exceedance.",
    "ewma_filtered_historical_quantile_forecasts": (
        "Forecasts using a sequential volatility filter."
    ),
    "monthly_bipower_tripower_jump_diagnostic": "Uses power variation to isolate return jumps.",
    "multivariate_gaussian_covariance_break_profile": "Profiles a joint Gaussian covariance break.",
    "absolute_return_detrended_fluctuation_exponent": "Estimates scaling after local detrending.",
}


def _prices(rows):
    groups = defaultdict(dict)
    for row in rows:
        groups[row["ticker"]][row["date"]] = float(row["adjusted_close"])
    return groups


def _returns(prices, dates):
    dates = list(dates)
    return [log(prices[b] / prices[a]) for a, b in zip(dates, dates[1:], strict=False)]


def _common(prices, tickers):
    return sorted(set.intersection(*(set(prices[ticker]) for ticker in tickers)))


def _twice_ranks(values):
    positions = sorted(range(len(values)), key=values.__getitem__)
    ranks = [0] * len(values)
    offset = 0
    for _, equal in groupby(positions, key=values.__getitem__):
        group = list(equal)
        rank = 2 * offset + len(group) + 1
        for i in group:
            ranks[i] = rank
        offset += len(group)
    return ranks


def _tail_row(first, second, n, lower, upper):
    return {
        "first": first,
        "second": second,
        "observations": n,
        "lower_tail": lower / (_PROBABILITY * n),
        "upper_tail": upper / (_PROBABILITY * n),
    }


def _tail_copula(prices):
    dates = _common(prices, _FOUR)
    n = len(dates) - 1
    ranks = {ticker: _twice_ranks(_returns(prices[ticker], dates)) for ticker in _FOUR}
    result = []
    for first, second in combinations(_FOUR, 2):
        pairs = list(zip(ranks[first], ranks[second], strict=True))
        lower = sum(10 * max(a, b) <= n + 1 for a, b in pairs)
        upper = sum(10 * min(a, b) > 19 * (n + 1) for a, b in pairs)
        result.append(_tail_row(first, second, n, lower, upper))
    return result


def _forecast_row(ticker, count, breaches, quantile_losses, tails):
    return {
        "ticker": ticker,
        "forecasts": count,
        "breaches": breaches,
        "quantile_loss": fsum(quantile_losses) / count,
        "average_tail_forecast": fsum(tails) / count,
    }


def _filtered_forecasts(prices):
    result = []
    tail_n = ceil(_PROBABILITY * _WINDOWS)
    for ticker, history in sorted(prices.items()):
        values = _returns(history, sorted(history))
        if len(values) <= _INITIAL + _WINDOWS:
            continue
        variance = fsum(x * x for x in values[:_INITIAL]) / _INITIAL
        standardized = []
        loss, tails = [], []
        breaches = 0
        for x in values[_INITIAL:]:
            scale = sqrt(variance)
            if len(standardized) >= _WINDOWS:
                tail = sorted(standardized[-_WINDOWS:])[:tail_n]
                residual = x - scale * tail[-1]
                breaches += residual < 0
                loss.append(residual * (_PROBABILITY - (residual < 0)))
                tails.append(scale * fsum(tail) / tail_n)
            standardized.append(x / scale)
            variance = _LAMBDA * variance + (1 - _LAMBDA) * x * x
        result.append(_forecast_row(ticker, len(loss), breaches, loss, tails))
    return result


def _months(prices):
    groups = defaultdict(list)
    for ticker, history in sorted(prices.items()):
        dates = sorted(history)
        for day, value in zip(dates[1:], _returns(history, dates), strict=True):
            groups[ticker, day[:7]].append(value)
    return {key: val for key, val in sorted(groups.items()) if len(val) >= 15}


def _variation_row(ticker, month, n, rv, bv, tq):
    correction = ((pi / 2) ** 2 + pi - 5) / n
    contrast = (rv - bv) / rv / sqrt(correction * max(1.0, tq / bv**2))
    return {
        "ticker": ticker,
        "month": month,
        "returns": n,
        "realized_variation": float(rv),
        "bipower_variation": float(bv),
        "jump_contrast": float(contrast),
    }


def _jumps(prices):
    mu = 2 ** (2 / 3) * gamma(7 / 6) / sqrt(pi)
    result = []
    for (ticker, month), values in _months(prices).items():
        n = len(values)
        rv = fsum(x * x for x in values)
        bv = (
            pi
            / 2
            * n
            / (n - 1)
            * fsum(abs(a * b) for a, b in zip(values, values[1:], strict=False))
        )
        tq = (
            n
            * n
            / (n - 2)
            / mu**3
            * fsum(
                abs(a * b * c) ** (4 / 3)
                for a, b, c in zip(values, values[1:], values[2:], strict=False)
            )
        )
        result.append(_variation_row(ticker, month, n, rv, bv, tq))
    return result


def _aligned_segment(prices):
    dates = _common(prices, _THREE)
    arrays = [_returns(prices[ticker], dates)[-400:] for ticker in _THREE]
    return dates[-400:], list(zip(*arrays, strict=True))


def _det3(matrix):
    (a, b, c), (d, e, f), (g, h, i) = matrix
    return a * (e * i - f * h) - b * (d * i - f * g) + c * (d * h - e * g)


def _profile_row(dates, split, ratio):
    return {
        "break_after": dates[split - 1],
        "first_size": split,
        "second_size": len(dates) - split,
        "likelihood_ratio": float(ratio),
    }


def _covariance_profile(prices):
    dates, vectors = _aligned_segment(prices)
    sums = [[0.0] * 3]
    cross = [[[0.0] * 3 for _ in range(3)]]
    for vector in vectors:
        sums.append([s + v for s, v in zip(sums[-1], vector, strict=True)])
        cross.append(
            [[cross[-1][i][j] + vector[i] * vector[j] for j in range(3)] for i in range(3)]
        )

    def term(first, last):
        n = last - first
        means = [(sums[last][i] - sums[first][i]) / n for i in range(3)]
        cov = [
            [(cross[last][i][j] - cross[first][i][j]) / n - means[i] * means[j] for j in range(3)]
            for i in range(3)
        ]
        return n * log(_det3(cov))

    n = len(vectors)
    full = term(0, n)
    split, score = max(
        ((i, full - term(0, i) - term(i, n)) for i in range(80, n - 79)),
        key=lambda item: (item[1], -item[0]),
    )
    return [_profile_row(dates, split, score)]


def _dfa_row(ticker, n, fluctuation, slope):
    return {
        "ticker": ticker,
        "returns": n,
        "dfa_exponent": float(slope),
        "fluctuation_64": float(fluctuation[-1]),
    }


def _dfa(prices):
    result = []
    for ticker, history in sorted(prices.items()):
        values = list(map(abs, _returns(history, sorted(history))))
        center = fsum(values) / len(values)
        profile = []
        total = 0.0
        for value in values:
            total += value - center
            profile.append(total)
        fluctuations = []
        for s in _SCALES:
            positions = list(range(s))
            total_sq = 0.0
            blocks = len(profile) // s
            for k in range(blocks):
                block = profile[k * s : (k + 1) * s]
                slope, intercept = linear_regression(positions, block)
                total_sq += fsum((y - intercept - slope * i) ** 2 for i, y in enumerate(block))
            fluctuations.append(sqrt(total_sq / (blocks * s)))
        slope = linear_regression(list(map(log, _SCALES)), list(map(log, fluctuations))).slope
        result.append(_dfa_row(ticker, len(values), fluctuations, slope))
    return result


_METHODS = {
    "empirical_two_sided_tail_copula": _tail_copula,
    "ewma_filtered_historical_quantile_forecasts": _filtered_forecasts,
    "monthly_bipower_tripower_jump_diagnostic": _jumps,
    "multivariate_gaussian_covariance_break_profile": _covariance_profile,
    "absolute_return_detrended_fluctuation_exponent": _dfa,
}


def reference(method, rows):
    """Run the Python-standard-library calculations."""
    return _METHODS[method](_prices(rows))


def _tail_oracle(prices):
    import numpy as np
    from scipy.stats import rankdata

    dates = _common(prices, _FOUR)
    n = len(dates) - 1
    scaled = {ticker: rankdata(_returns(prices[ticker], dates)) / (n + 1) for ticker in _FOUR}
    return [
        _tail_row(
            a,
            b,
            n,
            int(np.count_nonzero(np.maximum(scaled[a], scaled[b]) <= 0.05)),
            int(np.count_nonzero(np.minimum(scaled[a], scaled[b]) > 0.95)),
        )
        for a, b in combinations(_FOUR, 2)
    ]


def _forecast_oracle(prices):
    import numpy as np
    from numpy.lib.stride_tricks import sliding_window_view
    from scipy.signal import lfilter

    result = []
    tail_n = ceil(_PROBABILITY * _WINDOWS)
    for ticker, history in sorted(prices.items()):
        values = np.array(_returns(history, sorted(history)))
        if len(values) <= _INITIAL + _WINDOWS:
            continue
        initial = np.mean(values[:_INITIAL] ** 2)
        x = values[_INITIAL:]
        after, _ = lfilter([1 - _LAMBDA], [1, -_LAMBDA], x * x, zi=[_LAMBDA * initial])
        scales = np.sqrt(np.concatenate(([initial], after[:-1])))
        windows = sliding_window_view(x / scales, _WINDOWS)[:-1]
        tails = np.partition(windows, tail_n - 1, axis=1)[:, :tail_n]
        errors = x[_WINDOWS:] - scales[_WINDOWS:] * tails.max(axis=1)
        below = errors < 0
        result.append(
            _forecast_row(
                ticker,
                len(errors),
                int(below.sum()),
                errors * (_PROBABILITY - below),
                scales[_WINDOWS:] * tails.mean(axis=1),
            )
        )
    return result


def _jumps_oracle(prices):
    import numpy as np
    from scipy.special import gamma as gamma_function

    mu = 2 ** (2 / 3) * gamma_function(7 / 6) / sqrt(pi)
    result = []
    for (ticker, month), values in _months(prices).items():
        squared = np.array(values) ** 2
        magnitudes = np.sqrt(squared)
        n = len(values)
        p = magnitudes ** (4 / 3)
        result.append(
            _variation_row(
                ticker,
                month,
                n,
                squared.sum(),
                pi / 2 * n / (n - 1) * np.dot(magnitudes[1:], magnitudes[:-1]),
                n * n / (n - 2) / mu**3 * np.sum(p[2:] * p[1:-1] * p[:-2]),
            )
        )
    return result


def _covariance_oracle(prices):
    import numpy as np

    dates, vectors = _aligned_segment(prices)
    vectors = np.array(vectors)

    def term(part):
        sign, logdet = np.linalg.slogdet(np.cov(part, rowvar=False, bias=True))
        if sign <= 0:
            raise ValueError("Nonpositive segment covariance determinant")
        return len(part) * logdet

    n = len(vectors)
    full = term(vectors)
    scores = [full - term(vectors[:i]) - term(vectors[i:]) for i in range(80, n - 79)]
    best = int(np.argmax(scores))
    return [_profile_row(dates, best + 80, scores[best])]


def _dfa_oracle(prices):
    import numpy as np
    from scipy.signal import detrend

    result = []
    for ticker, history in sorted(prices.items()):
        values = np.abs(_returns(history, sorted(history)))
        profile = np.cumsum(values - values.mean())
        fluctuations = []
        for s in _SCALES:
            matrix = profile[: len(profile) // s * s].reshape(-1, s)
            residuals = detrend(matrix, axis=1, type="linear")
            fluctuations.append(np.sqrt(np.mean(residuals**2)))
        slope = np.polyfit(np.log(_SCALES), np.log(fluctuations), 1)[0]
        result.append(_dfa_row(ticker, len(values), fluctuations, slope))
    return result


def oracle(method, rows):
    """Run the independent curator calculations."""
    methods = {
        "empirical_two_sided_tail_copula": _tail_oracle,
        "ewma_filtered_historical_quantile_forecasts": _forecast_oracle,
        "monthly_bipower_tripower_jump_diagnostic": _jumps_oracle,
        "multivariate_gaussian_covariance_break_profile": _covariance_oracle,
        "absolute_return_detrended_fluctuation_exponent": _dfa_oracle,
    }
    return methods[method](_prices(rows))
