"""Independent oracle for pack p04_testing, written from spec.json instructions only."""

import itertools
import math
from collections import Counter

import numpy as np
from scipy import optimize, special, stats

ORIGINS = (1, 2, 3)


def _col(rows, name, **where):
    out = []
    for r in rows:
        if all(int(float(r[k])) == v for k, v in where.items()):
            out.append(float(r[name]))
    return np.array(out)


def _groups(rows, name):
    return [_col(rows, name, origin=o) for o in ORIGINS]


def _f(**kw):
    return {k: float(v) for k, v in kw.items()}


def _brunner(rows):
    x, y = _col(rows, "accel", origin=2), _col(rows, "accel", origin=3)
    n, m = len(x), len(y)
    # Placement form: R - I equals the mid-count of the other sample below each value.
    px = np.array([np.sum(y < a) + 0.5 * np.sum(y == a) for a in x])
    py = np.array([np.sum(x < b) + 0.5 * np.sum(x == b) for b in y])
    sx, sy = np.var(px, ddof=1), np.var(py, ddof=1)
    rel = py.mean() / n
    r = stats.rankdata(np.r_[x, y])
    diff = r[n:].mean() - r[:n].mean()
    stat = n * m * diff / ((n + m) * math.sqrt(n * sx + m * sy))
    df = (n * sx + m * sy) ** 2 / ((n * sx) ** 2 / (n - 1) + (m * sy) ** 2 / (m - 1))
    half = stats.t.ppf(0.975, df) * math.sqrt(sx / (n * m**2) + sy / (m * n**2))
    return [_f(relative_effect=rel, statistic=stat, df=df, ci_low=rel - half, ci_high=rel + half)]


def _u(a, b):
    d = b[None, :] - a[:, None]
    return float(np.sum(d > 0) + 0.5 * np.sum(d == 0))


def _jonckheere(rows):
    g = _groups(rows, "accel")
    j = sum(_u(g[a], g[b]) for a, b in itertools.combinations(range(3), 2))
    n = [len(v) for v in g]
    big = sum(n)
    t = list(Counter(np.concatenate(g).tolist()).values())

    def f(a):
        return a * (a - 1) * (2 * a + 5)

    def h(a):
        return a * (a - 1) * (a - 2)

    def d(a):
        return a * (a - 1)

    mean = (big**2 - sum(v * v for v in n)) / 4
    var = ((f(big) - sum(map(f, n)) - sum(map(f, t))) / 72
           + sum(map(h, n)) * sum(map(h, t)) / (36 * h(big))
           + sum(map(d, n)) * sum(map(d, t)) / (8 * d(big)))
    return [_f(j_statistic=j, null_mean=mean, null_variance=var, z=(j - mean) / math.sqrt(var))]


def _mack_wolfe(rows):
    years = list(range(70, 83))
    g = {y: _col(rows, "mpg", yr=y) for y in years}
    ap = 0.0
    for i, j in itertools.combinations(years, 2):
        if j <= 80:
            ap += _u(g[i], g[j])
        if i >= 80:
            ap += _u(g[j], g[i])
    n = [len(g[y]) for y in years]
    n1 = sum(len(g[y]) for y in years if y <= 80)
    n2 = sum(len(g[y]) for y in years if y >= 80)
    p = len(g[80])
    big = sum(n)
    mean = (n1**2 + n2**2 - sum(v * v for v in n) - p**2) / 4
    var = (2 * (n1**3 + n2**3) + 3 * (n1**2 + n2**2) - sum(v * v * (2 * v + 3) for v in n)
           - p * p * (2 * p + 3) + 12 * p * n1 * n2 - 12 * p * p * big) / 72
    return [_f(a_p=ap, null_mean=mean, null_variance=var, z=(ap - mean) / math.sqrt(var))]


def _position_scores(values, score):
    """Average of positional scores over tied values; returns scores in input order."""
    values = np.asarray(values)
    order = np.argsort(values, kind="stable")
    n = len(values)
    raw = np.array([score(r, n) for r in range(1, n + 1)], dtype=float)
    sv = values[order]
    out = np.empty(n)
    for v in np.unique(sv):
        mask = sv == v
        out[order[mask]] = raw[mask].mean()
    return out


def _ab_score(r, n):
    return min(r, n + 1 - r)


def _linear(scores, n):
    big = len(scores)
    stat = scores[:n].sum()
    mean = n * scores.mean()
    var = n * (big - n) / (big * (big - 1)) * np.sum((scores - scores.mean()) ** 2)
    return stat, mean, var, (stat - mean) / math.sqrt(var)


def _ansari(rows):
    x, y = _col(rows, "accel", origin=2), _col(rows, "accel", origin=3)
    d = np.r_[np.round(x - np.median(x), 6), np.round(y - np.median(y), 6)]
    stat, mean, var, z = _linear(_position_scores(d, _ab_score), len(x))
    return [_f(ab_statistic=stat, null_mean=mean, null_variance=var, z=z)]


def _fligner(rows):
    g = _groups(rows, "accel")
    z = np.concatenate([np.round(np.abs(v - np.median(v)), 6) for v in g])
    big = len(z)
    a = special.ndtri(0.5 + stats.rankdata(z) / (2 * (big + 1)))
    parts = np.split(a, np.cumsum([len(v) for v in g])[:-1])
    chi = sum(len(p) * (p.mean() - a.mean()) ** 2 for p in parts) / a.var(ddof=1)
    pv = stats.chi2.sf(chi, 2)
    return [{"origin": o, **_f(mean_score=p.mean(), chi_square=chi, p_value=pv)}
            for o, p in zip(ORIGINS, parts)]


def _conover(rows):
    g = _groups(rows, "mpg")
    u = np.concatenate([np.round(np.abs(v - v.mean()), 6) for v in g])
    r = stats.rankdata(u)
    big = len(u)
    parts = np.split(r**2, np.cumsum([len(v) for v in g])[:-1])
    sbar = np.mean(r**2)
    d2 = (np.sum(r**4) - big * sbar**2) / (big - 1)
    t = (sum(p.sum() ** 2 / len(p) for p in parts) - big * sbar**2) / d2
    return [{"origin": o, **_f(squared_rank_sum=p.sum(), t_statistic=t)}
            for o, p in zip(ORIGINS, parts)]


def _lepage(rows):
    x, y = _col(rows, "weight", origin=2), _col(rows, "weight", origin=3)
    pooled = np.r_[x, y]
    zw = _linear(stats.rankdata(pooled), len(x))[3]
    za = _linear(_position_scores(pooled, _ab_score), len(x))[3]
    d = zw**2 + za**2
    return [_f(z_wilcoxon=zw, z_ansari=za, lepage_d=d, p_value=stats.chi2.sf(d, 2))]


def _bws(rows):
    x, y = _col(rows, "hp", origin=2), _col(rows, "hp", origin=3)
    n, m = len(x), len(y)
    r = stats.rankdata(np.r_[x, y])

    def b(ranks, a, other):
        i = np.arange(1, a + 1)
        q = i / (a + 1)
        return np.mean((np.sort(ranks) - (a + other) / a * i) ** 2
                       / (q * (1 - q) * other * (a + other) / a))

    bx, by = b(r[:n], n, m), b(r[n:], m, n)
    return [_f(b_europe=bx, b_japan=by, bws_statistic=(bx + by) / 2)]


def _anderson(rows):
    g = _groups(rows, "accel")
    pooled = np.concatenate(g)
    big = len(pooled)
    z, mult = np.unique(pooled, return_counts=True)
    bj = np.cumsum(mult) - mult / 2
    comps = []
    for v in g:
        s = np.sort(v)
        m = (np.searchsorted(s, z, "left") + np.searchsorted(s, z, "right")) / 2
        term = mult / big * (big * m - len(v) * bj) ** 2 / (bj * (big - bj) - big * mult / 4)
        comps.append(term.sum() / len(v))
    a2 = (big - 1) / big * sum(comps)
    return [{"origin": o, **_f(group_component=c, a2_akn=a2)} for o, c in zip(ORIGINS, comps)]


def _cliff(rows):
    x, y = _col(rows, "accel", origin=2), _col(rows, "accel", origin=1)
    n, m = len(x), len(y)
    d = np.sign(x[:, None] - y[None, :])
    delta = d.mean()
    v = (m**2 * np.sum((d.mean(1) - delta) ** 2) + n**2 * np.sum((d.mean(0) - delta) ** 2)
         - np.sum((d - delta) ** 2)) / (n * m * (n - 1) * (m - 1))
    z = special.ndtri(0.975)
    centre = delta - delta**3
    half = z * math.sqrt(v) * math.sqrt((1 - delta**2) ** 2 + z**2 * v)
    den = 1 - delta**2 + z**2 * v
    return [_f(delta=delta, variance=v, ci_low=(centre - half) / den, ci_high=(centre + half) / den)]


def _ncf(rows):
    g = _groups(rows, "accel")
    pooled = np.concatenate(g)
    big = len(pooled)
    f = stats.f_oneway(*g).statistic
    ssb = sum(len(v) * (v.mean() - pooled.mean()) ** 2 for v in g)
    eta = ssb / np.sum((pooled - pooled.mean()) ** 2)

    def solve(target):
        if stats.f.cdf(f, 2, big - 3) <= target:
            return 0.0
        hi = 10.0
        while special.ncfdtr(2, big - 3, hi, f) > target:
            hi *= 2
        return optimize.brentq(lambda lam: special.ncfdtr(2, big - 3, lam, f) - target,
                               0.0, hi, xtol=1e-13, rtol=1e-15)

    lo, hi = solve(0.975), solve(0.025)
    return [_f(f_statistic=f, eta_squared=eta, lambda_low=lo, lambda_high=hi,
               eta_low=lo / (lo + big), eta_high=hi / (hi + big))]


def _yuen(rows):
    parts = []
    for o in (2, 3):
        s = np.sort(_col(rows, "accel", origin=o))
        n = len(s)
        g = int(math.floor(0.2 * n))
        h = n - 2 * g
        w = np.clip(s, s[g], s[n - g - 1])
        parts.append((s[g:n - g].mean(), np.sum((w - w.mean()) ** 2) / (h * (h - 1)), h))
    (m1, d1, h1), (m2, d2, h2) = parts
    diff = m1 - m2
    se = math.sqrt(d1 + d2)
    df = (d1 + d2) ** 2 / (d1**2 / (h1 - 1) + d2**2 / (h2 - 1))
    q = stats.t.ppf(0.975, df)
    return [_f(trimmed_difference=diff, t_statistic=diff / se, df=df,
               ci_low=diff - q * se, ci_high=diff + q * se)]


def _alexander(rows):
    g = _groups(rows, "accel")
    mean = np.array([v.mean() for v in g])
    se = np.array([stats.sem(v) for v in g])
    mu = np.average(mean, weights=1 / se**2)
    t = (mean - mu) / se
    zs = []
    for tj, v in zip(t, [len(x) - 1 for x in g]):
        a = v - 0.5
        b = 48 * a * a
        c = math.sqrt(a * math.log1p(tj * tj / v))
        z = (c + (c**3 + 3 * c) / b
             - (4 * c**7 + 33 * c**5 + 240 * c**3 + 855 * c) / (10 * b * b + 8 * b * c**4 + 1000 * b))
        zs.append(math.copysign(z, tj))
    stat = sum(z * z for z in zs)
    return [{"origin": o, **_f(t=tj, z=z, statistic=stat)} for o, tj, z in zip(ORIGINS, t, zs)]


def _dunn(rows):
    g = _groups(rows, "accel")
    pooled = np.concatenate(g)
    big = len(pooled)
    r = np.split(stats.rankdata(pooled), np.cumsum([len(v) for v in g])[:-1])
    ties = sum(t**3 - t for t in Counter(pooled.tolist()).values())
    base = big * (big + 1) / 12 - ties / (12 * (big - 1))
    out = []
    for a, b in itertools.combinations(range(3), 2):
        z = (r[a].mean() - r[b].mean()) / math.sqrt(base * (1 / len(r[a]) + 1 / len(r[b])))
        out.append({"origin_a": a + 1, "origin_b": b + 1,
                    **_f(z=z, p_raw=2 * stats.norm.sf(abs(z)))})
    running = 0.0
    for k, i in enumerate(sorted(range(3), key=lambda i: out[i]["p_raw"])):
        running = max(running, min(1.0, (3 - k) * out[i]["p_raw"]))
        out[i]["p_holm"] = float(running)
    return out


def _quade(rows):
    cells = np.array([[round(float(np.median(_col(rows, "accel", yr=y, origin=o))), 6)
                       for o in ORIGINS] for y in range(70, 83)])
    b = len(cells)
    q = stats.rankdata(np.round(np.ptp(cells, axis=1), 6))
    r = np.array([stats.rankdata(row) for row in cells])
    s = q[:, None] * (r - 2)
    sj = s.sum(0)
    a = np.sum(s**2)
    bb = np.sum(sj**2) / b
    f = (b - 1) * bb / (a - bb)
    p = stats.f.sf(f, 2, 2 * (b - 1))
    return [{"origin": o, **_f(weighted_rank_sum=v, f_statistic=f, p_value=p)}
            for o, v in zip(ORIGINS, sj)]


def _hommel(rows):
    raw = []
    for y in range(70, 82):
        x, w = _col(rows, "accel", yr=y), _col(rows, "accel", yr=y + 1)
        z = _linear(stats.rankdata(np.r_[x, w]), len(x))[3]
        raw.append(float(2 * stats.norm.sf(abs(z))))
    k = len(raw)
    adj = [0.0] * k
    # Literal closed testing: max Simes p-value over all intersections containing i.
    order = sorted(range(k), key=raw.__getitem__)
    for mask in range(1, 1 << k):
        members = [i for i in order if mask >> i & 1]
        size = len(members)
        simes = min(1.0, min(size * raw[i] / (j + 1) for j, i in enumerate(members)))
        for i in members:
            adj[i] = max(adj[i], simes)
    return [{"year_from": y, "p_raw": raw[i], "p_hommel": float(adj[i])}
            for i, y in enumerate(range(70, 82))]


def _pitman(rows):
    x = [round(10 * v) for v in _col(rows, "mpg", cyl=3)]
    y = [round(10 * v) for v in _col(rows, "mpg", cyl=5)]
    pooled = x + y
    n, m, total = len(x), len(y), sum(pooled)

    def key(s):
        return abs(s * m - (total - s) * n)

    obs = key(sum(x))
    count = extreme = 0
    for c in itertools.combinations(range(n + m), n):
        count += 1
        extreme += key(sum(pooled[i] for i in c)) >= obs
    return [{"mean_difference": (sum(x) / n - sum(y) / m) / 10, "n_assignments": count,
             "n_extreme": int(extreme), "p_value": extreme / count}]


def _francia(rows):
    out = []
    for o, v in zip(ORIGINS, _groups(rows, "accel")):
        n = len(v)
        m = special.ndtri((np.arange(1, n + 1) - 0.375) / (n + 0.25))
        w = np.corrcoef(np.sort(v), m)[0, 1] ** 2
        u = math.log(n)
        lv = math.log(u)
        mu = -1.2725 + 1.0521 * (lv - u)
        sigma = 1.0308 - 0.26758 * (lv + 2 / u)
        z = (math.log(1 - w) - mu) / sigma
        out.append({"origin": o, **_f(w_prime=w, z=z, p_value=stats.norm.sf(z))})
    return out


def _dagostino(rows):
    x = _col(rows, "accel")
    zs = stats.skewtest(x).statistic
    zk = stats.kurtosistest(x).statistic
    k2 = zs**2 + zk**2
    return [_f(skewness=stats.skew(x), kurtosis=stats.kurtosis(x, fisher=False), z_skew=zs,
               z_kurtosis=zk, k_squared=k2, p_value=stats.chi2.sf(k2, 2))]


def _gev(rows):
    x = np.sort(_col(rows, "accel"))
    n = len(x)
    b = [sum(math.comb(i, r) / math.comb(n - 1, r) * x[i] for i in range(n)) / n for r in range(3)]
    l1, l2, l3 = b[0], 2 * b[1] - b[0], 6 * b[2] - 6 * b[1] + b[0]
    t3 = l3 / l2

    def eq(k):
        if abs(k) < 1e-12:
            return 2 * math.log(3) / math.log(2) - 3 - t3
        return 2 * math.expm1(-k * math.log(3)) / math.expm1(-k * math.log(2)) - 3 - t3

    k = optimize.brentq(eq, -0.99, 20, xtol=1e-15, rtol=1e-15)
    alpha = l2 * k / ((1 - 2**-k) * math.gamma(1 + k))
    xi = l1 - alpha * (1 - math.gamma(1 + k)) / k
    q = xi + alpha / k * (1 - (-math.log(0.99)) ** k)
    return [_f(l1=l1, l2=l2, t3=t3, shape_k=k, scale=alpha, location=xi, quantile_99=q)]


def _tl(rows):
    x = [int(v) if v == int(v) else v for v in np.sort(_col(rows, "hp")).tolist()]
    n = len(x)

    def e(j, r):
        return sum(math.comb(i, j - 1) * math.comb(n - 1 - i, r - j) * x[i]
                   for i in range(n)) / math.comb(n, r)

    l1 = e(2, 3)
    l2 = (e(3, 4) - e(2, 4)) / 2
    l3 = (e(4, 5) - 2 * e(3, 5) + e(2, 5)) / 3
    l4 = (e(5, 6) - 3 * e(4, 6) + 3 * e(3, 6) - e(2, 6)) / 4
    return [_f(tl1=l1, tl2=l2, tl_skewness=l3 / l2, tl_kurtosis=l4 / l2)]


def _paule(rows):
    g = [_col(rows, "accel", yr=y) for y in range(70, 83)]
    y = np.array([v.mean() for v in g])
    v = np.array([a.var(ddof=1) / len(a) for a in g])

    def q(t):
        w = 1 / (v + t)
        mu = np.average(y, weights=w)
        return np.sum(w * (y - mu) ** 2) - (len(y) - 1)

    tau = 0.0
    if q(0.0) > 0:
        hi = 1.0
        while q(hi) > 0:
            hi *= 2
        tau = optimize.brentq(q, 0.0, hi, xtol=1e-15, rtol=1e-15)
    w = 1 / (v + tau)
    return [_f(tau_squared=tau, pooled_mean=np.average(y, weights=w),
               standard_error=1 / math.sqrt(w.sum()))]


def _james_stein(rows):
    by = {}
    for r in rows:
        by.setdefault(r["name"].split()[0], []).append(float(r["mpg"]))
    makes = sorted(m for m, v in by.items() if len(v) >= 15)
    n = np.array([len(by[m]) for m in makes])
    mean = np.array([np.mean(by[m]) for m in makes])
    k = len(makes)
    s2 = sum(np.sum((np.array(by[m]) - np.mean(by[m])) ** 2) for m in makes) / (n.sum() - k)
    mu = np.sum(n * mean) / n.sum()
    s = np.sum(n * (mean - mu) ** 2) / s2
    c = max(0.0, 1 - (k - 3) / s)
    return [{"make": m, **_f(raw_mean=a, shrunk_mean=mu + c * (a - mu), shrinkage_factor=c)}
            for m, a in zip(makes, mean)]


def _harrell(rows):
    x = np.sort(_col(rows, "weight", origin=3))
    n = len(x)
    out = []
    for p in (0.1, 0.5, 0.9):
        w = np.diff(stats.beta.cdf(np.arange(n + 1) / n, (n + 1) * p, (n + 1) * (1 - p)))
        out.append(_f(probability=p, estimate=np.dot(w, x)))
    return out


def _hs(rows):
    out = []
    for o, v in zip(ORIGINS, _groups(rows, "mpg")):
        x = np.sort(v)
        n = len(x)

        def cover(d, n=n):
            return 1 - 2 * stats.binom.cdf(d - 1, n, 0.5)

        d = max(k for k in range(1, n // 2 + 1) if cover(k) >= 0.95)
        i = (cover(d) - 0.95) / (cover(d) - cover(d + 1))
        lam = (n - d) * i / (d + (n - 2 * d) * i)
        lo = (1 - lam) * x[d - 1] + lam * x[d]
        hi = (1 - lam) * x[n - d] + lam * x[n - d - 1]
        out.append({"origin": o, "depth": int(d), **_f(**{"lambda": lam}, ci_low=lo, ci_high=hi)})
    return out


METHODS = {
    "brunner_munzel_relative_effect": _brunner,
    "jonckheere_terpstra_ordered_alternative": _jonckheere,
    "mack_wolfe_known_peak_umbrella": _mack_wolfe,
    "ansari_bradley_dispersion": _ansari,
    "fligner_killeen_median_normal_scores": _fligner,
    "conover_squared_ranks_variance": _conover,
    "lepage_location_scale": _lepage,
    "baumgartner_weiss_schindler": _bws,
    "anderson_darling_k_sample_midrank": _anderson,
    "cliff_delta_asymmetric_interval": _cliff,
    "noncentral_f_eta_squared_interval": _ncf,
    "yuen_trimmed_mean_welch": _yuen,
    "alexander_govern_heteroscedastic_anova": _alexander,
    "dunn_rank_pairwise_holm": _dunn,
    "quade_weighted_block_ranks": _quade,
    "hommel_closed_testing_adjustment": _hommel,
    "fisher_pitman_exact_permutation": _pitman,
    "shapiro_francia_royston_normality": _francia,
    "dagostino_pearson_omnibus_normality": _dagostino,
    "gev_l_moment_fit": _gev,
    "trimmed_l_moments_tl11": _tl,
    "paule_mandel_between_year_variance": _paule,
    "james_stein_make_mean_shrinkage": _james_stein,
    "harrell_davis_quantiles": _harrell,
    "hettmansperger_sheather_median_interval": _hs,
}


def oracle(method, rows):
    return METHODS[method](rows)
