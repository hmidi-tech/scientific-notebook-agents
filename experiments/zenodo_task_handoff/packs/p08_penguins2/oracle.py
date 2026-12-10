"""Independent oracle for pack p08_penguins2, written from spec.json only."""

import itertools
import math

import numpy as np
from scipy import integrate, linalg, optimize, special, stats

VARS = ["bill_length_mm", "bill_depth_mm", "flipper_length_mm", "body_mass_g"]
SPECIES = ["Adelie", "Chinstrap", "Gentoo"]


def _used(rows):
    return [r for r in rows if all(r[v] != "NA" for v in VARS)]


def _mat(rows):
    return np.array([[float(r[v]) for v in VARS] for r in rows])


def _col(rows, v):
    return np.array([float(r[v]) for r in rows])


def _items(rows):
    x = _mat(_used(rows))
    m = x.mean(axis=0)
    b = (x > m).astype(int)
    b[:, 1] = (x[:, 1] < m[1]).astype(int)
    return b


def _kmo(rows):
    r = np.corrcoef(_mat(_used(rows)), rowvar=False)
    q = linalg.inv(r)
    d = np.sqrt(np.diag(q))
    p = -q / np.outer(d, d)
    r2, p2 = r**2, p**2
    np.fill_diagonal(r2, 0)
    np.fill_diagonal(p2, 0)
    out = [{"variable": v, "msa": float(r2[i].sum() / (r2[i].sum() + p2[i].sum()))}
           for i, v in enumerate(VARS)]
    out.append({"variable": "overall", "msa": float(r2.sum() / (r2.sum() + p2.sum()))})
    return out


def _mokken(rows):
    b = _items(rows)
    n = len(b)
    p = b.mean(axis=0)
    cov = b.T @ b / n - np.outer(p, p)
    mx = np.minimum.outer(p, p) - np.outer(p, p)
    np.fill_diagonal(cov, 0)
    np.fill_diagonal(mx, 0)
    out = [{"item": v, "h": float(cov[i].sum() / mx[i].sum())} for i, v in enumerate(VARS)]
    out.append({"item": "scale", "h": float(cov.sum() / mx.sum())})
    return out


def _rasch(rows):
    b = _items(rows)
    score = b.sum(axis=1)
    keep = b[(score >= 1) & (score <= 3)]
    solved = keep.sum(axis=0)
    counts = {r: int((keep.sum(axis=1) == r).sum()) for r in (1, 2, 3)}
    patterns = np.array(list(itertools.product([0, 1], repeat=4)))
    tot = patterns.sum(axis=1)

    def grad(free):
        diff = np.append(free, -free.sum())
        expected = np.zeros(4)
        for r, c in counts.items():
            pat = patterns[tot == r]
            w = special.softmax(-(pat @ diff))
            expected += c * (w @ pat)
        g = expected - solved  # d logL / d b_i
        return g[:3] - g[3]

    sol = optimize.root(grad, np.zeros(3), method="hybr", tol=1e-14)
    assert np.max(np.abs(grad(sol.x))) < 1e-7
    diff = np.append(sol.x, -sol.x.sum())
    return [{"item": v, "difficulty": float(diff[i]), "solved": int(solved[i])}
            for i, v in enumerate(VARS)]


def _paf(rows):
    x = _mat([r for r in _used(rows) if r["species"] == "Adelie"])
    r = np.corrcoef(x, rowvar=False)
    h = 1 - 1 / np.diag(linalg.inv(r))
    for _ in range(200000):
        m = r.copy()
        np.fill_diagonal(m, h)
        w, v = np.linalg.eigh(m)
        a = np.sqrt(w[-1]) * v[:, -1]
        new = a**2
        done = np.max(np.abs(new - h)) < 1e-13
        h = new
        if done:
            break
    else:
        raise RuntimeError("PAF did not converge")
    if a[2] < 0:
        a = -a
    return [{"variable": v, "loading": float(a[i]), "uniqueness": float(1 - a[i] ** 2)}
            for i, v in enumerate(VARS)]


def _t2(rows):
    x = _mat([r for r in _used(rows) if r["species"] == "Adelie"])
    n = len(x)
    d = np.diff(x, axis=0)
    s = d.T @ d / (2 * (n - 1))
    c = x - x.mean(axis=0)
    t2 = np.sum(c * linalg.solve(s, c.T).T, axis=1)
    return [{"n": n, "max_t2": float(t2.max()), "argmax_position": int(np.argmax(t2)) + 1,
             "mean_t2": float(t2.mean()), "signals": int((t2 > 14.86).sum())}]


def _mewma(rows):
    x = _mat(_used(rows))
    mu = x[:100].mean(axis=0)
    s = np.cov(x[:100], rowvar=False)
    z = np.zeros(4)
    q = []
    for t, row in enumerate(x, 1):
        z = 0.2 * (row - mu) + 0.8 * z
        c = 0.2 / 1.8 * (1 - 0.8 ** (2 * t)) * s
        q.append(float(z @ linalg.solve(c, z)))
    sig = [i + 1 for i, v in enumerate(q) if v > 14.0]
    return [{"first_signal": sig[0] if sig else 0, "signals": len(sig),
             "max_q": max(q), "final_q": q[-1]}]


def _western(rows):
    x = _col(_used(rows), "bill_depth_mm")
    z = (x - x.mean()) / (np.mean(np.abs(np.diff(x))) / 1.128)
    out = []
    for rule, width, need, lim in [(1, 1, 1, 3), (2, 3, 2, 2), (3, 5, 4, 1), (4, 8, 8, 0)]:
        hits = []
        for t in range(width - 1, len(z)):
            w = z[t - width + 1:t + 1]
            if (w > lim).sum() >= need or (w < -lim).sum() >= need:
                hits.append(t + 1)
        out.append({"rule": rule, "signals": len(hits), "first_position": hits[0] if hits else 0})
    return out


def _laney(rows):
    groups = {}
    for r in rows:
        if r["sex"] in ("male", "female"):
            key = (int(r["year"]), r["species"], r["island"])
            groups.setdefault(key, []).append(r["sex"] == "male")
    keys = sorted(groups)
    n = np.array([len(groups[k]) for k in keys], float)
    males = np.array([sum(groups[k]) for k in keys], float)
    pbar = males.sum() / n.sum()
    s = np.sqrt(pbar * (1 - pbar) / n)
    z = (males / n - pbar) / s
    sz = np.mean(np.abs(np.diff(z))) / 1.128
    return [{"year": k[0], "species": k[1], "island": k[2], "z_prime": float(z[i] / sz),
             "upper": float(pbar + 3 * s[i] * sz), "lower": float(pbar - 3 * s[i] * sz)}
            for i, k in enumerate(keys)]


def _foster(rows):
    used = _used(rows)
    out = []
    for sp in SPECIES:
        x = _col([r for r in used if r["species"] == sp], "body_mass_g")
        n = len(x)
        hi = np.maximum.accumulate(x)
        lo = np.minimum.accumulate(x)
        up = int((x[1:] > hi[:-1]).sum())
        low = int((x[1:] < lo[:-1]).sum())
        es = 2 * sum(1 / t for t in range(2, n + 1))
        vs = es - 4 * sum(1 / t**2 for t in range(2, n + 1))
        out.append({"species": sp, "upper": up, "lower": low,
                    "z_trend": float((up - low) / math.sqrt(es)),
                    "z_dispersion": float((up + low - es) / math.sqrt(vs))})
    return out


def _esd(rows):
    vals = [float(r["bill_length_mm"]) for r in _used(rows) if r["species"] == "Chinstrap"]
    n = len(vals)
    out = []
    largest = 0
    for i in range(1, 6):
        a = np.array(vals)
        dev = np.abs(a - a.mean())
        # earliest row among (numerically) tied deviations
        k = int(np.flatnonzero(dev >= dev.max() - 1e-9)[0])
        stat = float(dev[k] / a.std(ddof=1))
        t = stats.t.ppf(1 - 0.05 / (2 * (n - i + 1)), n - i - 1)
        lam = float((n - i) * t / math.sqrt((n - i - 1 + t * t) * (n - i + 1)))
        if stat > lam:
            largest = i
        out.append({"step": i, "removed": float(vals.pop(k)), "r_stat": stat, "critical": lam})
    for row in out:
        row["outliers"] = largest
    return out


def _rss(rows):
    used = _used(rows)
    m = len(used) // 9
    ranked = [[], [], []]
    for c in range(m):
        for h in range(3):
            s = used[9 * c + 3 * h: 9 * c + 3 * h + 3]
            s = sorted(s, key=lambda r: float(r["flipper_length_mm"]))
            ranked[h].append(float(s[h]["body_mass_g"]))
    a = np.array(ranked)
    est = float(a.mean(axis=1).mean())
    var = float(a.var(axis=1, ddof=1).sum() / (9 * m))
    srs = float(_col(used[:9 * m], "body_mass_g").var(ddof=1) / (3 * m))
    return [{"cycles": m, "estimate": est, "variance": var, "srs_variance": srs,
             "relative_precision": srs / var}]


def _wilks(rows):
    used = _used(rows)
    out = []
    for sp in SPECIES:
        x = np.sort(_col([r for r in used if r["species"] == sp], "flipper_length_mm"))
        n = len(x)
        # coverage of [x_(r), x_(s)] is Beta(s-r, n-s+r+1), here s-r = n+1-2r
        conf = {r: float(stats.beta.sf(0.9, n + 1 - 2 * r, 2 * r))
                for r in range(1, n // 2 + 1)}
        r = max(k for k, v in conf.items() if v >= 0.95)
        out.append({"species": sp, "n": n, "r": r, "lower": float(x[r - 1]),
                    "upper": float(x[n - r]), "confidence": conf[r]})
    return out


def _clayton(rows):
    used = _used(rows)
    n = len(used)
    u = stats.rankdata(_col(used, "flipper_length_mm")) / (n + 1)
    v = stats.rankdata(_col(used, "body_mass_g")) / (n + 1)
    lu, lv = np.log(u), np.log(v)

    def ll(t):
        return float(np.sum(np.log1p(t) - (1 + t) * (lu + lv)
                            - (2 + 1 / t) * np.log(np.expm1(-t * lu) + np.exp(-t * lv))))

    def score(t):
        a, b = np.exp(-t * lu), np.exp(-t * lv)
        s = a + b - 1
        return float(np.sum(1 / (1 + t) - lu - lv + np.log(s) / t**2
                            + (2 + 1 / t) * (a * lu + b * lv) / s))

    res = optimize.minimize_scalar(lambda t: -ll(t), bounds=(1e-6, 50), method="bounded",
                                   options={"xatol": 1e-10})
    t = optimize.brentq(score, res.x * 0.9, res.x * 1.1, xtol=1e-14)
    return [{"theta": float(t), "log_likelihood": ll(t),
             "lower_tail_dependence": float(2 ** (-1 / t))}]


def _frank(rows):
    used = _used(rows)
    x = _col(used, "bill_length_mm")
    y = _col(used, "flipper_length_mm")
    n = len(x)
    prod = np.sign(x[:, None] - x[None, :]) * np.sign(y[:, None] - y[None, :])
    tau = float(np.triu(prod, 1).sum() / (n * (n - 1) / 2))

    def f(t):
        d1 = integrate.quad(lambda s: s / math.expm1(s) if s > 0 else 1.0, 0, t,
                            epsabs=1e-14, epsrel=1e-14)[0] / t
        return 1 - 4 / t * (1 - d1) - tau

    theta = optimize.brentq(f, 1e-3, 200, xtol=1e-13)
    return [{"tau": tau, "theta": float(theta)}]


def _gr(rows):
    used = _used(rows)
    n = len(used)
    u = stats.rankdata(_col(used, "bill_depth_mm"), method="max") / n
    v = stats.rankdata(_col(used, "flipper_length_mm"), method="max") / n
    # closed form of n * int (C_n - uv)^2
    a = (1 - np.maximum.outer(u, u)) * (1 - np.maximum.outer(v, v))
    b = (1 - u**2) * (1 - v**2) / 4
    stat = a.sum() / n - 2 * b.sum() + n / 9
    return [{"n": n, "statistic": float(stat)}]


def _sw(rows):
    used = _used(rows)
    n = len(used)
    r = stats.rankdata(_col(used, "bill_depth_mm"), method="max").astype(int)
    s = stats.rankdata(_col(used, "body_mass_g"), method="max").astype(int)
    h = np.zeros((n, n))
    np.add.at(h, (r - 1, s - 1), 1)
    c = h.cumsum(axis=0).cumsum(axis=1) / n
    i = np.arange(1, n + 1)
    d = c - np.outer(i, i) / n**2
    k = 12 / (n**2 - 1)
    return [{"sigma": float(k * np.abs(d).sum()), "rho": float(k * d.sum())}]


def _lovell(rows):
    x = _mat(_used(rows))
    x[:, 3] = np.cbrt(x[:, 3])
    lg = np.log(x)
    clr = lg - lg.mean(axis=1, keepdims=True)
    names = ["bill_length", "bill_depth", "flipper", "mass_root"]
    return [{"first": names[i], "second": names[j],
             "phi": float(np.var(clr[:, i] - clr[:, j], ddof=1) / np.var(clr[:, i], ddof=1))}
            for i, j in itertools.combinations(range(4), 2)]


def _titterington(rows):
    v = np.unique(_col(_used(rows), "flipper_length_mm"))
    x = 2 * (v - v.min()) / (v.max() - v.min()) - 1
    f = np.vander(x, 3, increasing=True)
    w = np.full(len(x), 1 / len(x))

    def md(w):
        m = f.T @ (w[:, None] * f)
        return m, np.sum(f * linalg.solve(m, f.T).T, axis=1)

    for _ in range(200):
        _, d = md(w)
        w = w * d / 3
    m, d = md(w)
    return [{"candidates": len(x), "log_det": float(np.linalg.slogdet(m)[1]),
             "max_variance": float(d.max()), "weight_min_point": float(w[0]),
             "weight_max_point": float(w[-1])}]


def _ks(rows):
    x = _mat(_used(rows))
    z = (x - x.mean(axis=0)) / x.std(axis=0, ddof=1)
    d = np.sqrt(((z[:, None, :] - z[None, :, :]) ** 2).sum(axis=2))
    n = len(z)
    up = np.where(np.triu(np.ones((n, n), bool), 1), d, -1.0)
    i, j = np.argwhere(up >= up.max() - 1e-12)[0]
    sel = [int(i), int(j)]
    dist = [float(d[i, j])] * 2
    while len(sel) < 8:
        m = d[:, sel].min(axis=1)
        m[sel] = -1
        k = int(np.flatnonzero(m >= m.max() - 1e-12)[0])
        sel.append(k)
        dist.append(float(m[k]))
    return [{"order": o + 1, "position": p + 1, "distance": dist[o]} for o, p in enumerate(sel)]


def _canon(rows):
    used = _used(rows)
    x = _mat(used)
    lab = np.array([r["species"] for r in used])
    w = np.zeros((4, 4))
    b = np.zeros((4, 4))
    for sp in np.unique(lab):
        g = x[lab == sp]
        c = g - g.mean(axis=0)
        w += c.T @ c
        d = g.mean(axis=0) - x.mean(axis=0)
        b += len(g) * np.outer(d, d)
    ev = np.sort(linalg.eigh(b, w, eigvals_only=True))[::-1][:2]
    return [{"root": i + 1, "eigenvalue": float(l),
             "canonical_correlation": float(math.sqrt(l / (1 + l))),
             "proportion": float(l / ev.sum())} for i, l in enumerate(ev)]


def _ab(rows):
    used = _used(rows)
    x1 = _mat([r for r in used if r["species"] == "Adelie"])
    x2 = _mat([r for r in used if r["species"] == "Chinstrap"])
    m1, m2 = x1.mean(axis=0), x2.mean(axis=0)
    s1, s2 = np.cov(x1, rowvar=False), np.cov(x2, rowvar=False)

    def w_of(t):
        return linalg.solve(t * s1 + (1 - t) * s2, m2 - m1)

    def f(t):
        w = w_of(t)
        return t * math.sqrt(w @ s1 @ w) - (1 - t) * math.sqrt(w @ s2 @ w)

    t = optimize.brentq(f, 1e-10, 1 - 1e-10, xtol=1e-15)
    w = w_of(t)
    return [{"t": float(t), "z": float(t * math.sqrt(w @ s1 @ w)),
             "threshold": float(w @ m1 + t * (w @ s1 @ w)),
             "w_bill_length": float(w[0]), "w_bill_depth": float(w[1]),
             "w_flipper": float(w[2]), "w_mass": float(w[3])}]


def _tic(rows):
    used = _used(rows)
    y = _col(used, "body_mass_g")
    n = len(y)
    out = []
    models = [("A", ["flipper_length_mm"]),
              ("B", ["flipper_length_mm", "bill_length_mm"]),
              ("C", ["flipper_length_mm", "bill_length_mm", "bill_depth_mm"])]
    for name, preds in models:
        # centring/scaling is a linear reparametrisation; tr(J^-1 K) is invariant to it
        cols = [_col(used, p) for p in preds]
        xm = np.column_stack([np.ones(n)] + [(c - c.mean()) / c.std() for c in cols])
        beta = np.linalg.lstsq(xm, y, rcond=None)[0]
        e = y - xm @ beta
        v = float(e @ e / n)
        # scaled variance parameter tau = variance / v (also invariant)
        es = e / math.sqrt(v)
        k = xm.shape[1]
        scores = np.column_stack([xm * es[:, None], 0.5 * (es**2 - 1)])
        j = np.zeros((k + 1, k + 1))
        j[:k, :k] = xm.T @ xm
        j[:k, k] = j[k, :k] = xm.T @ es
        j[k, k] = np.sum(es**2) - n / 2
        trace = float(np.trace(linalg.solve(j, scores.T @ scores)))
        ll = float(stats.norm.logpdf(e, scale=math.sqrt(v)).sum())
        out.append({"model": name, "log_likelihood": ll, "penalty_trace": trace,
                    "tic": -2 * ll + 2 * trace})
    return out


def _complexity(n):
    # exact sum over all 3-category count vectors
    k = np.arange(n + 1)
    total = []
    for a in range(n + 1):
        b = k[: n - a + 1]
        c = n - a - b
        lg = (special.gammaln(n + 1) - special.gammaln(a + 1) - special.gammaln(b + 1)
              - special.gammaln(c + 1) + special.xlogy(a, a / n)
              + special.xlogy(b, b / n) + special.xlogy(c, c / n))
        total.append(special.logsumexp(lg))
    return float(special.logsumexp(total))


def _nml(rows):
    def nll(sub):
        counts = np.array([sum(r["species"] == s for r in sub) for s in SPECIES], float)
        return float(-special.xlogy(counts, counts / len(sub)).sum())

    out = []
    islands = sorted({r["island"] for r in rows})
    for name, parts in [("pooled", [rows]),
                        ("by_island", [[r for r in rows if r["island"] == i] for i in islands])]:
        a = sum(nll(p) for p in parts)
        b = sum(_complexity(len(p)) for p in parts)
        out.append({"model": name, "negative_log_likelihood": a, "log_complexity": b,
                    "stochastic_complexity": a + b})
    return out


def _taylor(rows):
    groups = {}
    for r in _used(rows):
        groups.setdefault((r["species"], r["island"], r["year"]), []).append(float(r["body_mass_g"]))
    lm = np.log([np.mean(g) for g in groups.values()])
    lv = np.log([np.var(g, ddof=1) for g in groups.values()])
    fit = stats.linregress(lm, lv)
    return [{"groups": len(groups), "exponent": float(fit.slope), "log_a": float(fit.intercept),
             "r_squared": float(fit.rvalue**2)}]


METHODS = {
    "kaiser_meyer_olkin_adequacy": _kmo,
    "mokken_loevinger_scalability": _mokken,
    "rasch_conditional_maximum_likelihood": _rasch,
    "principal_axis_one_factor_communalities": _paf,
    "sullivan_woodall_successive_difference_t2": _t2,
    "lowry_multivariate_ewma_chart": _mewma,
    "western_electric_zone_rules": _western,
    "laney_p_prime_overdispersion_chart": _laney,
    "foster_stuart_record_test": _foster,
    "rosner_generalized_esd": _esd,
    "mcintyre_ranked_set_sampling": _rss,
    "wilks_distribution_free_tolerance_interval": _wilks,
    "clayton_copula_pseudo_likelihood": _clayton,
    "frank_copula_kendall_inversion": _frank,
    "genest_remillard_independence_cvm": _gr,
    "schweizer_wolff_sigma_dependence": _sw,
    "lovell_proportionality_phi": _lovell,
    "titterington_multiplicative_d_optimal_design": _titterington,
    "kennard_stone_calibration_selection": _ks,
    "rao_canonical_discriminant_roots": _canon,
    "anderson_bahadur_minimax_discriminant": _ab,
    "takeuchi_information_criterion": _tic,
    "normalized_maximum_likelihood_stochastic_complexity": _nml,
    "taylor_power_law_variance_mean": _taylor,
}


def oracle(method, rows):
    return METHODS[method](rows)
