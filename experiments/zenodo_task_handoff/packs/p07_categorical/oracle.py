"""Independent oracle for the p07_categorical pack."""

import math

import numpy as np
from scipy import special, stats

SPECIES = ["Adelie", "Chinstrap", "Gentoo"]


def _ok(rows, *cols):
    return [r for r in rows if all(r[c] not in ("NA", "") for c in cols)]


def _table(rows, a, b):
    ra = sorted({r[a] for r in rows})
    cb = sorted({r[b] for r in rows})
    t = np.zeros((len(ra), len(cb)))
    for r in rows:
        t[ra.index(r[a]), cb.index(r[b])] += 1
    return ra, cb, t


def _groups(rows, *keys):
    out = {}
    for r in rows:
        out.setdefault(tuple(r[k] for k in keys), []).append(r)
    return out


def _col(rows, c):
    return np.array([float(r[c]) for r in rows])


def _lambda(rows):
    _, _, t = _table(rows, "island", "species")
    n = t.sum()
    e1a, e2a = n - t.sum(0).max(), (t.sum(1) - t.max(1)).sum()
    e1b, e2b = n - t.sum(1).max(), (t.sum(0) - t.max(0)).sum()
    return [dict(lambda_species_given_island=float((e1a - e2a) / e1a),
                 lambda_island_given_species=float((e1b - e2b) / e1b),
                 lambda_symmetric=float((e1a - e2a + e1b - e2b) / (e1a + e1b)))]


def _tau(rows):
    _, _, t = _table(rows, "island", "species")
    n = t.sum()
    p = t / n
    v = 1 - (p.sum(0) ** 2).sum()
    w = 1 - (p ** 2 / p.sum(1, keepdims=True)).sum()
    tau = (v - w) / v
    i, j = t.shape
    return [dict(marginal_gini_variation=float(v), conditional_gini_variation=float(w),
                 tau=float(tau), catanova_statistic=float((n - 1) * (j - 1) * tau),
                 degrees_of_freedom=int((i - 1) * (j - 1)))]


def _theil(rows):
    _, _, t = _table(rows, "species", "island")
    p = t / t.sum()
    hs = float(stats.entropy(p.sum(1)))
    hi = float(stats.entropy(p.sum(0)))
    hj = float(stats.entropy(p.ravel()))
    mi = hs + hi - hj
    return [dict(mutual_information_nats=mi, u_species_given_island=mi / hs,
                 u_island_given_species=mi / hi, u_symmetric=2 * mi / (hs + hi))]


def _trend(rows):
    k = _ok(rows, "sex", "body_mass_g")
    s = np.searchsorted([3600, 4200, 4800], _col(k, "body_mass_g"), side="right") + 1.0
    y = np.array([r["sex"] == "male" for r in k], float)
    n = len(k)
    p = y.mean()
    t = float((s * (y - p)).sum())
    var = float(p * (1 - p) * ((s - s.mean()) ** 2).sum())
    return [dict(n=n, pooled_male_proportion=float(p), trend_statistic=t,
                 variance=var, z=t / math.sqrt(var))]


def _kappa(rows):
    k = _ok(rows, "sex", "body_mass_g")
    med = {key: np.median(_col(g, "body_mass_g")) for key, g in _groups(k, "species").items()}
    a = np.array([r["sex"] == "male" for r in k])
    b = np.array([float(r["body_mass_g"]) > med[(r["species"],)] for r in k])
    n = len(k)
    po = float((a == b).mean())
    pe = float(a.mean() * b.mean() + (1 - a.mean()) * (1 - b.mean()))
    return [dict(n=n, observed_agreement=po, expected_agreement=pe,
                 kappa=(po - pe) / (1 - pe),
                 standard_error=math.sqrt(po * (1 - po) / (n * (1 - pe) ** 2)))]


def _kripp(rows):
    cols = ["bill_length_mm", "bill_depth_mm", "body_mass_g"]
    k = _ok(rows, "species", *cols)
    med = {(key[0], c): np.median(_col(g, c))
           for key, g in _groups(k, "species").items() for c in cols}
    o = np.zeros((2, 2))
    for r in k:
        v = [int(float(r[c]) > med[(r["species"], c)]) for c in cols]
        for i in range(3):
            for j in range(3):
                if i != j:
                    o[v[i], v[j]] += 0.5
    nc = o.sum(1)
    n = nc.sum()
    do = float((o[0, 1] + o[1, 0]) / n)
    de = float(2 * nc[0] * nc[1] / (n * (n - 1)))
    return [dict(n_units=len(k), observed_disagreement=do,
                 expected_disagreement=de, alpha=1 - do / de)]


def _icc(rows):
    k = _ok(rows, "bill_depth_mm")
    gs = [_col(g, "bill_depth_mm") for g in _groups(k, "species", "island", "year").values()]
    n, m = len(k), len(gs)
    grand = _col(k, "bill_depth_mm").mean()
    msb = float(sum(len(g) * (g.mean() - grand) ** 2 for g in gs) / (m - 1))
    msw = float(sum(((g - g.mean()) ** 2).sum() for g in gs) / (n - m))
    n0 = (n - sum(len(g) ** 2 for g in gs) / n) / (m - 1)
    return [dict(n_groups=m, n=n, ms_between=msb, ms_within=msw,
                 effective_group_size=float(n0),
                 icc=(msb - msw) / (msb + (n0 - 1) * msw))]


def _woolf(rows):
    k = _ok(rows, "sex", "flipper_length_mm")
    ls, ws = [], []
    for sp in SPECIES:
        g = [r for r in k if r["species"] == sp]
        x = _col(g, "flipper_length_mm")
        long = x > np.median(x)
        male = np.array([r["sex"] == "male" for r in g])
        a, b, c, d = (float((u & v).sum()) + 0.5 for u, v in
                      ((male, long), (male, ~long), (~male, long), (~male, ~long)))
        ls.append(math.log(a * d / (b * c)))
        ws.append(1 / (1 / a + 1 / b + 1 / c + 1 / d))
    pooled = sum(w * v for w, v in zip(ws, ls)) / sum(ws)
    x2 = sum(w * (v - pooled) ** 2 for w, v in zip(ws, ls))
    return [dict(species=s, log_odds_ratio=v, weight=w, pooled_log_odds_ratio=pooled,
                 homogeneity_statistic=x2, p_value=float(stats.chi2.sf(x2, 2)))
            for s, v, w in zip(SPECIES, ls, ws)]


def _haberman(rows):
    ri, cy, t = _table(rows, "island", "year")
    n = t.sum()
    out = []
    for i, isl in enumerate(ri):
        for j, yr in enumerate(cy):
            r, c = t[i].sum(), t[:, j].sum()
            e = r * c / n
            out.append(dict(island=isl, year=yr, observed=int(t[i, j]), expected=float(e),
                            adjusted_residual=float((t[i, j] - e) / math.sqrt(
                                e * (1 - r / n) * (1 - c / n)))))
    return out


def _bf(rows):
    _, _, t = _table(_ok(rows, "sex"), "island", "sex")
    n = t.sum()
    g = special.gammaln
    sat = float(g(6) - g(n + 6) + g(t + 1).sum())
    ind = float(g(3) - g(n + 3) + g(t.sum(1) + 1).sum()
                + g(2) - g(n + 2) + g(t.sum(0) + 1).sum())
    return [dict(log_ml_independence=ind, log_ml_saturated=sat,
                 log_bayes_factor_01=ind - sat,
                 posterior_probability_independence=float(special.expit(ind - sat)))]


def _superiority(rows):
    k = [r for r in _ok(rows, "sex") if r["island"] == "Dream"]
    res = []
    for sp in ("Chinstrap", "Adelie"):
        g = [r for r in k if r["species"] == sp]
        res.append((sum(r["sex"] == "male" for r in g), len(g)))
    (ma, na), (mb, nb) = res
    aa, ba, ab, bb = ma + 1, na - ma + 1, mb + 1, nb - mb + 1
    # Finite sum for integer parameters: P(pA > pB).
    prob = sum(math.exp(special.betaln(ab + i, bb + ba) - math.log(ba + i)
                        - special.betaln(1 + i, ba) - special.betaln(ab, bb))
               for i in range(aa))
    return [dict(male_a=ma, total_a=na, male_b=mb, total_b=nb,
                 posterior_mean_a=aa / (aa + ba), posterior_mean_b=ab / (ab + bb),
                 probability_a_exceeds_b=float(prob))]


def _credible(rows):
    out = []
    for yr in ("2007", "2008", "2009"):
        g = [r for r in _ok(rows, "sex") if r["island"] == "Torgersen" and r["year"] == yr]
        x, m = sum(r["sex"] == "female" for r in g), len(g)
        lo, hi = (float(special.betaincinv(x + 1, m - x + 1, q)) for q in (0.025, 0.975))
        out.append(dict(year=yr, female=x, known_sex=m, lower=lo, upper=hi))
    return out


def _nig(rows):
    out = []
    for sp in SPECIES:
        x = _col([r for r in _ok(rows, "flipper_length_mm") if r["species"] == sp],
                 "flipper_length_mm")
        n, xb = len(x), float(x.mean())
        kn = 1 + n
        mn = (200 + n * xb) / kn
        an = 2 + n / 2
        bn = 50 + 0.5 * float(((x - xb) ** 2).sum()) + n * (xb - 200) ** 2 / (2 * kn)
        out.append(dict(species=sp, n=n, posterior_mean=mn, posterior_shape=an,
                        posterior_scale=bn,
                        predictive_scale=math.sqrt(bn * (kn + 1) / (an * kn))))
    return out


def _bic(rows):
    k = [r for r in _ok(rows, "flipper_length_mm", "sex") if r["species"] == "Adelie"]
    y = _col(k, "flipper_length_mm")
    n = len(y)
    out = []
    for name, key in (("null", None), ("sex", "sex"), ("island", "island"), ("year", "year")):
        labs = [r[key] if key else "" for r in k]
        levels = sorted(set(labs))
        X = np.array([[float(v == lv) for lv in levels] for v in labs])
        res = y - X @ np.linalg.lstsq(X, y, rcond=None)[0]
        ll = -n / 2 * (math.log(2 * math.pi * float(res @ res) / n) + 1)
        p = len(levels) + 1
        out.append(dict(model=name, parameters=p, bic=-2 * ll + p * math.log(n)))
    best = min(o["bic"] for o in out)
    tot = sum(math.exp(-(o["bic"] - best) / 2) for o in out)
    for o in out:
        o["delta_bic"] = o["bic"] - best
        o["weight"] = math.exp(-o["delta_bic"] / 2) / tot
    return out


def _waic(rows):
    k = _ok(rows, "sex")
    out = []
    tri = lambda v: float(special.polygamma(1, v))
    for name, groups in (("pooled", [k]),
                         ("by_island_species", list(_groups(k, "island", "species").values()))):
        lppd = pen = 0.0
        for g in groups:
            m = sum(r["sex"] == "male" for r in g)
            f = len(g) - m
            a, b = m + 1, f + 1
            lppd += m * math.log(a / (a + b)) + f * math.log(b / (a + b))
            pen += m * (tri(a) - tri(a + b)) + f * (tri(b) - tri(a + b))
        out.append(dict(model=name, lppd=lppd, p_waic=pen, waic=-2 * (lppd - pen)))
    return out


def _manski(rows):
    out, d = [], {}
    for sp in SPECIES:
        g = [r for r in rows if r["species"] == sp]
        n = len(g)
        males = sum(r["sex"] == "male" for r in g)
        miss = n - len(_ok(g, "sex"))
        d[sp] = (males / n, (males + miss) / n, males / (n - miss))
        out.append(dict(quantity=sp, lower=d[sp][0], upper=d[sp][1], complete_case=d[sp][2]))
    g, a = d["Gentoo"], d["Adelie"]
    out.append(dict(quantity="Gentoo_minus_Adelie", lower=g[0] - a[1], upper=g[1] - a[0],
                    complete_case=g[2] - a[2]))
    return out


def _propensity(rows):
    k = _ok(rows, "body_mass_g")
    ys, ws = [], []
    for g in _groups(k, "species", "island").values():
        resp = _ok(g, "sex")
        for r in resp:
            ys.append(float(r["body_mass_g"]))
            ws.append(len(g) / len(resp))
    y, w = np.array(ys), np.array(ws)
    return [dict(n_all=len(k), n_respondents=len(y),
                 ipw_mean=float(np.average(y, weights=w)), respondent_mean=float(y.mean()),
                 full_mean=float(_col(k, "body_mass_g").mean()),
                 effective_sample_size=float(w.sum() ** 2 / (w ** 2).sum()))]


def _hotdeck(rows):
    k = _ok(rows, "body_mass_g")
    recs = {"female": [], "male": []}
    for g in _groups(k, "species", "island").values():
        known = _ok(g, "sex")
        for r in g:
            y = float(r["body_mass_g"])
            if r["sex"] in recs:
                recs[r["sex"]].append((y, 1.0))
            else:
                q = sum(s["sex"] == "male" for s in known) / len(known)
                recs["male"].append((y, q))
                recs["female"].append((y, 1 - q))
    out = []
    for s in ("female", "male"):
        a = np.array(recs[s])
        out.append(dict(sex=s, total_weight=float(a[:, 1].sum()),
                        weighted_mean_body_mass=float(np.average(a[:, 0], weights=a[:, 1])),
                        complete_case_mean_body_mass=float(
                            _col([r for r in k if r["sex"] == s], "body_mass_g").mean())))
    return out


def _tipping(rows):
    k = _ok(rows, "sex")
    n, m = len(rows), len(rows) - len(k)
    males = sum(r["sex"] == "male" for r in k)
    p = males / len(k)
    out = []
    for d in (-2, -1, 0, 1, 2):
        pm = float(special.expit(special.logit(p) + d))
        out.append(dict(delta=d, missing_male_probability=pm,
                        overall_male_proportion=(males + m * pm) / n))
    return out


def _hartley(rows):
    k = _ok(rows, "body_mass_g", "flipper_length_mm")
    N = len(k)
    x, y = _col(k, "flipper_length_mm"), _col(k, "body_mass_g")
    xs, ys = x[::7], y[::7]
    n = len(xs)
    X = x.mean()
    rb = (ys / xs).mean()
    hr = rb * X + n * (N - 1) / (N * (n - 1)) * (ys.mean() - rb * xs.mean())
    return [dict(population_size=N, sample_size=n, hartley_ross_mean=float(hr),
                 classical_ratio_mean=float(X * ys.mean() / xs.mean()),
                 mean_of_ratios_estimate=float(rb * X))]


def _neyman(rows):
    k = _ok(rows, "body_mass_g")
    y = _col(k, "body_mass_g")
    N, n = len(y), 60
    st = [_col([r for r in k if r["species"] == s], "body_mass_g") for s in SPECIES]
    Nh = np.array([len(v) for v in st], float)
    Sh = np.array([v.std(ddof=1) for v in st])
    W = Nh / N
    ney = n * Nh * Sh / (Nh * Sh).sum()
    prop = n * W
    var = lambda a: float((W ** 2 * Sh ** 2 / a * (1 - a / Nh)).sum())
    srs = float(y.var(ddof=1) / n * (1 - n / N))
    return [dict(species=s, neyman_n=float(ney[i]), proportional_n=float(prop[i]),
                 variance_neyman=var(ney), variance_proportional=var(prop), variance_srs=srs)
            for i, s in enumerate(SPECIES)]


def _pps(rows):
    k = _ok(rows, "body_mass_g", "flipper_length_mm")
    x, y = _col(k, "flipper_length_mm"), _col(k, "body_mass_g")
    X, n = x.sum(), 25
    step = X / n
    pts = step / 2 + np.arange(n) * step
    idx = np.searchsorted(np.cumsum(x), pts, side="left")
    z = y[idx] / (x[idx] / X)
    return [dict(estimated_total=float(z.mean()),
                 standard_error=float(stats.sem(z)), true_total=float(y.sum()),
                 sum_of_selected_positions=int((idx + 1).sum()))]


def _cluster(rows):
    k = _ok(rows, "body_mass_g")
    gs = [_col(g, "body_mass_g") for g in _groups(k, "species", "island", "year").values()]
    y = _col(k, "body_mass_g")
    N, m = len(y), len(gs)
    mean = float(y.mean())
    vc = float(m / (m - 1) * sum((g.sum() - mean * len(g)) ** 2 for g in gs) / N ** 2)
    vs = float(y.var(ddof=1) / N)
    return [dict(clusters=m, elements=N, mean=mean, cluster_variance=vc, srs_variance=vs,
                 design_effect=vc / vs, effective_sample_size=N / (vc / vs))]


def _succdiff(rows):
    y = _col(_ok(rows, "bill_length_mm"), "bill_length_mm")
    N = len(y)
    s = y[2::6]
    n = len(s)
    f = 1 - n / N
    return [dict(sample_size=n, sample_mean=float(s.mean()),
                 successive_difference_variance=float(
                     f / n * (np.diff(s) ** 2).sum() / (2 * (n - 1))),
                 srs_formula_variance=float(f * s.var(ddof=1) / n))]


_METHODS = {
    "goodman_kruskal_lambda_island_species": _lambda,
    "goodman_kruskal_tau_concentration": _tau,
    "theil_uncertainty_coefficient": _theil,
    "cochran_armitage_trend_male_by_mass": _trend,
    "cohen_kappa_mass_rule_sex": _kappa,
    "krippendorff_alpha_three_measurement_raters": _kripp,
    "one_way_intraclass_correlation_bill_depth": _icc,
    "woolf_homogeneity_of_odds_ratios": _woolf,
    "haberman_adjusted_residuals_island_year": _haberman,
    "dirichlet_multinomial_independence_bayes_factor": _bf,
    "beta_posterior_superiority_probability": _superiority,
    "beta_equal_tailed_credible_interval": _credible,
    "normal_inverse_gamma_conjugate_update": _nig,
    "schwarz_bic_model_weights_adelie_flipper": _bic,
    "waic_beta_bernoulli_sex_ratio": _waic,
    "manski_worst_case_bounds_male_share": _manski,
    "response_propensity_cell_weighting": _propensity,
    "fractional_hot_deck_sex_imputation": _hotdeck,
    "delta_adjusted_tipping_point_male_share": _tipping,
    "hartley_ross_unbiased_ratio_estimator": _hartley,
    "neyman_optimal_allocation_variance": _neyman,
    "hansen_hurwitz_pps_systematic": _pps,
    "cluster_ratio_estimator_design_effect": _cluster,
    "successive_difference_systematic_variance": _succdiff,
}


def oracle(method, rows):
    return _METHODS[method](rows)
