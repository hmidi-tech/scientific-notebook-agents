"""Independent oracle for pack s04_lifesciences (SYNTHETIC inputs).

Written from the instruction text only.
"""

import math
from fractions import Fraction

import numpy as np
from scipy import optimize, signal, special, stats


def _col(rows, key):
    return np.array([float(r[key]) for r in rows])


def _trains(rows):
    return {k: sorted(float(r["time_ms"]) for r in rows if r["train"] == k) for k in "ab"}


def gamma_response_recharge_convolution(rows):
    rain = _col(rows, "recharge_mm")
    block = np.diff(0.8 * special.gammainc(2, np.arange(len(rain) + 1) / 3.0))
    head = signal.convolve(rain, block, method="direct")[: len(rain)]
    i = int(np.argmax(head))
    return [{"peak_head": float(head[i]), "peak_day": int(rows[i]["day"]),
             "final_head": float(head[-1]), "mean_head": float(head.mean())}]


def nash_cascade_moment_identification(rows):
    t = _col(rows, "interval") - 0.5

    def moments(key):
        v = _col(rows, key)
        m = np.average(t, weights=v)
        return m, np.average((t - m) ** 2, weights=v)

    mr, vr = moments("excess_rain")
    mq, vq = moments("direct_runoff")
    mean, var = mq - mr, vq - vr
    k = var / mean
    n = mean / k
    return [{"n": float(n), "K": float(k), "peak_time": float((n - 1) * k)}]


def theis_pumping_rate_superposition(rows):
    steps = sorted((float(r["value"]), float(r["rate_m3d"])) for r in rows if r["kind"] == "step")
    out = []
    for r in rows:
        if r["kind"] != "obs":
            continue
        t, rad = float(r["value"]), float(r["radius_m"])
        s, prev = 0.0, 0.0
        for start, q in steps:
            if start < t:
                u = rad**2 * 0.0002 / (4 * 250 * (t - start))
                s += (q - prev) / (4 * math.pi * 250) * float(special.exp1(u))
            prev = q
        out.append({"time_d": t, "radius_m": rad, "drawdown_m": s})
    return out


def lyne_hollick_baseflow_separation(rows):
    flow = _col(rows, "flow")
    y = flow.copy()
    for backward in (False, True, False):
        z = y[::-1] if backward else y
        drive = np.concatenate([[0.0], (1 + 0.925) / 2 * np.diff(z)])
        f = np.zeros(len(z))
        for i in range(1, len(z)):
            f[i] = max(0.0, 0.925 * f[i - 1] + drive[i])
        base = z - f
        y = base[::-1] if backward else base
    return [{"baseflow_index": float(y.sum() / flow.sum()),
             "total_baseflow": float(y.sum()), "min_baseflow": float(y.min())}]


def logistic_map_lyapunov_exponent(rows):
    out = []
    for row in rows:
        r, x = float(row["growth_rate"]), float(row["x0"])
        orbit = [x]
        for _ in range(24):
            orbit.append(r * orbit[-1] * (1 - orbit[-1]))
        lam = float(np.mean(np.log(np.abs(r * (1 - 2 * np.array(orbit[5:25]))))))
        out.append({"growth_rate": r, "lyapunov": lam, "chaotic": int(lam > 0)})
    return out


def ricker_stock_recruitment_regression(rows):
    s, rec = _col(rows, "spawners"), _col(rows, "recruits")
    y = np.log(rec / s)
    fit = stats.linregress(s, y)
    a, beta = fit.intercept, -fit.slope
    res = y - a - fit.slope * s
    s2 = float(res @ res) / (len(s) - 2)
    smsy = optimize.brentq(lambda v: (1 - beta * v) * math.exp(a - beta * v) - 1,
                           0.0, 1 / beta, xtol=1e-13, rtol=1e-15)
    return [{"alpha": float(math.exp(a)), "beta": float(beta),
             "alpha_corrected": float(math.exp(a + s2 / 2)), "s_msy": float(smsy)}]


def leslie_matrix_reproductive_value_elasticity(rows):
    f, p = _col(rows, "fecundity"), _col(rows, "survival")
    m = np.zeros((4, 4))
    m[0] = f
    for i in range(3):
        m[i + 1, i] = p[i]

    def dominant(mat):
        val, vec = np.linalg.eig(mat)
        k = int(np.argmax(val.real))
        return val[k].real, vec[:, k].real

    lam, w = dominant(m)
    _, v = dominant(m.T)
    w = w / w.sum()
    v = v / v[0]
    el = m / lam * np.outer(v, w) / (v @ w)
    return [{"age_class": int(rows[i]["age_class"]), "lambda": float(lam),
             "stable_fraction": float(w[i]), "reproductive_value": float(v[i]),
             "fecundity_elasticity": float(el[0, i]),
             "survival_elasticity": float(el[i + 1, i]) if i < 3 else 0.0}
            for i in range(4)]


def cori_instantaneous_reproduction_number(rows):
    inc = {int(r["index"]): float(r["value"]) for r in rows if r["kind"] == "case"}
    w = {int(r["index"]): float(r["value"]) for r in rows if r["kind"] == "si"}
    lam = {t: sum(inc[t - s] * w.get(s, 0.0) for s in range(1, t)) for t in inc}
    out = []
    for end in (8, 12, 16, 20, 24):
        window = range(end - 6, end + 1)
        shape = 1 + sum(inc[t] for t in window)
        rate = 0.2 + sum(lam[t] for t in window)
        out.append({"end_day": end, "r_mean": shape / rate, "r_sd": math.sqrt(shape) / rate})
    return out


def wallinga_teunis_cohort_reproduction(rows):
    cases = {int(r["day"]): float(r["cases"]) for r in rows}
    w = {int(r["day"]): float(r["weight"]) for r in rows if int(r["day"]) <= 5}
    den = {j: sum(cases[k] * w.get(j - k, 0.0) for k in cases if k < j) for j in cases}
    return [{"day": i, "cohort_r": float(sum(cases[j] * w.get(j - i, 0.0) / den[j]
                                             for j in cases if j > i and den[j] > 0))}
            for i in range(1, 11)]


def hardy_weinberg_exact_heterozygote_test(rows):
    out = []
    for r in rows:
        aa, het, bb = int(r["n_AA"]), int(r["n_Aa"]), int(r["n_aa"])
        n = aa + het + bb
        na, nb = 2 * aa + het, 2 * bb + het
        total = math.comb(2 * n, na)
        prob = {}
        for h in range(na % 2, min(na, nb) + 1, 2):
            x = (na - h) // 2
            ways = math.comb(n, x) * math.comb(n - x, h) * 2**h
            prob[h] = Fraction(ways, total)
        assert sum(prob.values()) == 1
        limit = prob[het] * (1 + Fraction(1, 10**9))
        out.append({"locus": r["locus"],
                    "expected_het": float(sum(h * q for h, q in prob.items())),
                    "p_value": float(sum(q for q in prob.values() if q <= limit))})
    return out


def two_locus_haplotype_em_linkage_disequilibrium(rows):
    c = {(int(r["copies_A"]), int(r["copies_B"])): float(r["count"]) for r in rows}
    # order AB, Ab, aB, ab
    fixed = np.zeros(4)
    for (i, j), n in c.items():
        if (i, j) == (1, 1):
            continue
        alleles_a = [1] * i + [0] * (2 - i)
        alleles_b = [1] * j + [0] * (2 - j)
        for a, b in zip(alleles_a, alleles_b):
            fixed[(1 - a) * 2 + (1 - b)] += n
    total = 2 * sum(c.values())
    p = np.full(4, 0.25)
    for _ in range(1_000_000):
        cis, trans = p[0] * p[3], p[1] * p[2]
        q = cis / (cis + trans)
        x = c[(1, 1)]
        new = (fixed + x * np.array([q, 1 - q, 1 - q, q])) / total
        done = np.max(np.abs(new - p)) < 1e-14
        p = new
        if done:
            break
    pa, pb = p[0] + p[1], p[0] + p[2]
    d = p[0] - pa * pb
    return [{"p_AB": float(p[0]), "p_Ab": float(p[1]), "p_aB": float(p[2]), "p_ab": float(p[3]),
             "D": float(d), "r_squared": float(d * d / (pa * (1 - pa) * pb * (1 - pb)))}]


def tajima_d_neutrality_statistic(rows):
    n = 20
    k = _col(rows, "derived_count")
    s = len(k)
    pi = float(np.sum(2 * k * (n - k)) / (n * (n - 1)))
    i = np.arange(1, n)
    a1, a2 = float(np.sum(1 / i)), float(np.sum(1 / i**2))
    b1 = (n + 1) / (3 * (n - 1))
    b2 = 2 * (n * n + n + 3) / (9 * n * (n - 1))
    c1 = b1 - 1 / a1
    c2 = b2 - (n + 2) / (a1 * n) + a2 / a1**2
    e1, e2 = c1 / a1, c2 / (a1**2 + a2)
    return [{"segregating_sites": s, "pi": pi, "watterson_theta": s / a1,
             "tajima_d": (pi - s / a1) / math.sqrt(e1 * s + e2 * s * (s - 1))}]


def victor_purpura_spike_train_distance(rows):
    tr = _trains(rows)
    a, b = tr["a"], tr["b"]
    out = []
    for q in (0.0, 0.05, 0.2, 1.0):
        # Maximum-saving order-preserving matching: matching saves 2 - q|dt|.
        best = np.zeros((len(a) + 1, len(b) + 1))
        for i, x in enumerate(a, 1):
            for j, y in enumerate(b, 1):
                best[i, j] = max(best[i - 1, j], best[i, j - 1],
                                 best[i - 1, j - 1] + 2 - q * abs(x - y))
        out.append({"q": q, "distance": float(len(a) + len(b) - best[-1, -1])})
    return out


def van_rossum_spike_train_distance(rows):
    tr = _trains(rows)
    out = []
    for tau in (2.0, 10.0, 50.0):
        # integrate piecewise between merged events
        events = sorted([(t, 1.0) for t in tr["a"]] + [(t, -1.0) for t in tr["b"]])
        level, last, total = 0.0, 0.0, 0.0
        for t, sign in events:
            decay = math.exp(-(t - last) / tau)
            total += level**2 * tau / 2 * (1 - decay**2)
            level = level * decay + sign
            last = t
        total += level**2 * tau / 2
        out.append({"tau_ms": tau, "distance": math.sqrt(total / tau)})
    return out


def spike_time_tiling_coefficient(rows):
    tr = _trains(rows)

    def tiled(x, dt):
        covered, right = 0.0, 0.0
        for t in x:
            lo, hi = max(0.0, t - dt, right), min(200.0, t + dt)
            if hi > lo:
                covered += hi - lo
                right = hi
        return covered / 200.0

    def prop(x, y, dt):
        return sum(any(abs(s - t) <= dt for t in y) for s in x) / len(x)

    out = []
    for dt in (2.0, 5.0, 10.0):
        a, b = tr["a"], tr["b"]
        ta, tb = tiled(a, dt), tiled(b, dt)
        pa, pb = prop(a, b, dt), prop(b, a, dt)
        out.append({"dt_ms": dt, "sttc": 0.5 * ((pa - tb) / (1 - pa * tb)
                                                + (pb - ta) / (1 - pb * ta))})
    return out


def interspike_local_variation_metrics(rows):
    tr = _trains(rows)
    out = []
    for name in "ab":
        isi = np.diff(tr[name])
        x, y = isi[:-1], isi[1:]
        s = x + y
        m = len(isi)
        out.append({"train": name,
                    "lv": float(3 / (m - 1) * np.sum(((x - y) / s) ** 2)),
                    "cv2": float(np.mean(2 * np.abs(y - x) / s)),
                    "lvr": float(3 / (m - 1) * np.sum((1 - 4 * x * y / s**2) * (1 + 8.0 / s)))})
    return out


def _surv(rows):
    return (_col(rows, "time"), _col(rows, "status").astype(int), _col(rows, "group").astype(int))


def kaplan_meier_restricted_mean_survival(rows):
    time, status, group = _surv(rows)
    out = []
    for g in (0, 1):
        t, e = time[group == g], status[group == g] > 0
        surv, area, last, steps = 1.0, 0.0, 0.0, []
        for u in np.unique(t[e]):
            if u > 15:
                break
            area += surv * (u - last)
            n = int(np.sum(t >= u))
            d = int(np.sum((t == u) & e))
            steps.append((area, n, d))
            surv *= 1 - d / n
            last = u
        area += surv * (15 - last)
        var = sum((area - before) ** 2 * d / (n * (n - d)) for before, n, d in steps if n > d)
        out.append({"group": g, "rmst": float(area), "std_error": float(math.sqrt(var))})
    return out


def aalen_johansen_competing_risks_incidence(rows):
    time, status, _ = _surv(rows)
    out = []
    for h in (5, 10, 15, 21):
        surv, c1, c2 = 1.0, 0.0, 0.0
        for u in np.unique(time[(status > 0) & (time <= h)]):
            n = np.sum(time >= u)
            d1 = np.sum((time == u) & (status == 1))
            d2 = np.sum((time == u) & (status == 2))
            c1 += surv * d1 / n
            c2 += surv * d2 / n
            surv *= 1 - (d1 + d2) / n
        out.append({"time": h, "cif_1": float(c1), "cif_2": float(c2), "event_free": float(surv)})
    return out


def logrank_two_group_test(rows):
    time, status, group = _surv(rows)
    obs = exp = var = 0.0
    for u in np.unique(time[status > 0]):
        risk = time >= u
        dead = (time == u) & (status > 0)
        n, n1 = int(risk.sum()), int((risk & (group == 1)).sum())
        d = int(dead.sum())
        obs += int((dead & (group == 1)).sum())
        exp += float(stats.hypergeom(n, n1, d).mean())
        if n > 1:
            var += float(stats.hypergeom(n, n1, d).var())
    return [{"observed_1": float(obs), "expected_1": float(exp), "variance": float(var),
             "chi_square": float((obs - exp) ** 2 / var)}]


def cox_partial_likelihood_efron_ties(rows):
    time, status, group = _surv(rows)

    def score_info(beta):
        score, info = 0.0, 0.0
        risk_w = np.exp(beta * group)
        for u in np.unique(time[status > 0]):
            risk = time >= u
            dead = (time == u) & (status > 0)
            d = int(dead.sum())
            s0, s1 = risk_w[risk].sum(), (risk_w * group)[risk].sum()
            t0, t1 = risk_w[dead].sum(), (risk_w * group)[dead].sum()
            score += group[dead].sum()
            for k in range(d):
                m = (s1 - k / d * t1) / (s0 - k / d * t0)
                score -= m
                info += m - m * m  # binary covariate: second moment equals first
        return float(score), float(info)

    beta = optimize.brentq(lambda b: score_info(b)[0], -20, 20, xtol=1e-14, rtol=1e-15)
    se = 1 / math.sqrt(score_info(beta)[1])
    return [{"log_hazard_ratio": float(beta), "std_error": se, "hazard_ratio": math.exp(beta)}]


def spearman_karber_median_effective_dose(rows):
    from sklearn.isotonic import isotonic_regression

    dose, n, y = _col(rows, "dose"), _col(rows, "subjects"), _col(rows, "responders")
    p = np.asarray(isotonic_regression(y / n, sample_weight=n), dtype=float)
    x = np.log10(dose)
    m = float(np.sum(np.diff(p) * (x[:-1] + x[1:]) / 2))
    var = np.sum(p[1:-1] * (1 - p[1:-1]) / (n[1:-1] - 1) * ((x[2:] - x[:-2]) / 2) ** 2)
    return [{"log10_ed50": m, "std_error": float(math.sqrt(var)), "ed50": float(10**m)}]


def probit_dose_response_maximum_likelihood(rows):
    dose, n, y = _col(rows, "dose"), _col(rows, "subjects"), _col(rows, "responders")
    x = np.column_stack([np.ones(len(dose)), np.log10(dose)])

    def score(b):
        eta = x @ b
        logpdf = stats.norm.logpdf(eta)
        up = np.exp(logpdf - stats.norm.logcdf(eta))
        down = np.exp(logpdf - stats.norm.logsf(eta))
        return x.T @ (y * up - (n - y) * down)

    sol = optimize.root(score, np.array([-1.5, 1.8]), tol=1e-14)
    b = sol.x
    assert np.max(np.abs(score(b))) < 1e-8
    p = stats.norm.cdf(x @ b)
    dev = 2 * np.sum(special.xlogy(y, y / (n * p)) + special.xlogy(n - y, (n - y) / (n * (1 - p))))
    return [{"intercept": float(b[0]), "slope": float(b[1]),
             "ed50": float(10 ** (-b[0] / b[1])), "deviance": float(dev)}]


def weibull_right_censored_maximum_likelihood(rows):
    t, e = _col(rows, "time"), _col(rows, "event").astype(bool)
    r = int(e.sum())
    lt = np.log(t)

    def profile(k):
        w = np.exp(k * (lt - lt.max()))
        return float(w @ lt / w.sum() - 1 / k - lt[e].mean())

    k = optimize.brentq(profile, 0.01, 100, xtol=1e-14, rtol=1e-15)
    lam = float((np.sum(t**k) / r) ** (1 / k))
    ll = float(np.sum(stats.weibull_min.logpdf(t[e], k, scale=lam))
               + np.sum(stats.weibull_min.logsf(t[~e], k, scale=lam)))
    return [{"shape": float(k), "scale": lam,
             "median_lifetime": float(lam * math.log(2) ** (1 / k)), "log_likelihood": ll}]


def eisenthal_cornish_bowden_direct_linear(rows):
    s, v = _col(rows, "s"), _col(rows, "v")
    vm, km = [], []
    for i in range(len(s)):
        for j in range(i + 1, len(s)):
            vm.append((s[i] - s[j]) / (s[i] / v[i] - s[j] / v[j]))
            km.append((v[j] - v[i]) / (v[i] / s[i] - v[j] / s[j]))
    return [{"pairs": len(vm), "vmax": float(np.median(vm)), "km": float(np.median(km))}]


def michaelis_menten_nonlinear_least_squares(rows):
    s, v = _col(rows, "s"), _col(rows, "v")

    def gradient(km):
        g = s / (km + s)
        vmax = (g @ v) / (g @ g)
        return float((v - vmax * g) @ (vmax * s / (km + s) ** 2))

    grid = np.linspace(0.1, 100, 2000)
    vals = [gradient(k) for k in grid]
    roots = [optimize.brentq(gradient, grid[i], grid[i + 1], xtol=1e-14, rtol=1e-15)
             for i in range(len(grid) - 1) if vals[i] * vals[i + 1] < 0]
    assert len(roots) == 1
    km = roots[0]
    g = s / (km + s)
    vmax = float((g @ v) / (g @ g))
    res = v - vmax * g
    rss = float(res @ res)
    jac = np.column_stack([g, -vmax * s / (km + s) ** 2])
    cov = rss / (len(s) - 2) * np.linalg.inv(jac.T @ jac)
    return [{"vmax": vmax, "km": float(km), "se_vmax": float(math.sqrt(cov[0, 0])),
             "se_km": float(math.sqrt(cov[1, 1])), "rss": rss}]


def york_correlated_axis_error_line_fit(rows):
    x, y, sx, sy = (_col(rows, k) for k in ("x", "y", "sx", "sy"))

    def parts(b):
        w = 1 / (sy**2 + b * b * sx**2)
        a = np.average(y, weights=w) - b * np.average(x, weights=w)
        return w, a, y - a - b * x

    def derivative(b):
        w, _, r = parts(b)
        return float(np.sum(-2 * b * sx**2 * w**2 * r**2 - 2 * w * r * x))

    start = np.polyfit(x, y, 1)[0]
    b = optimize.brentq(derivative, start - 0.4, start + 0.4, xtol=1e-14, rtol=1e-15)
    w, a, r = parts(b)
    return [{"slope": float(b), "intercept": float(a), "mswd": float(w @ r**2 / (len(x) - 2))}]


def noncompartmental_linear_up_log_down_pharmacokinetics(rows):
    t, c = _col(rows, "time_h"), _col(rows, "conc_mg_L")
    auc = aumc = 0.0
    for t1, t2, c1, c2 in zip(t[:-1], t[1:], c[:-1], c[1:]):
        dt = t2 - t1
        if c2 >= c1:
            auc += dt * (c1 + c2) / 2
            aumc += dt * (t1 * c1 + t2 * c2) / 2
        else:
            k = math.log(c1 / c2) / dt
            auc += (c1 - c2) / k
            aumc += (t1 * c1 - t2 * c2) / k + (c1 - c2) / k**2
    lz = -stats.linregress(t[-4:], np.log(c[-4:])).slope
    aucinf = auc + c[-1] / lz
    aumcinf = aumc + t[-1] * c[-1] / lz + c[-1] / lz**2
    return [{"auc_inf": float(aucinf), "half_life": float(math.log(2) / lz),
             "clearance_f": float(100 / aucinf), "mrt": float(aumcinf / aucinf)}]


def alexandersson_standard_normal_homogeneity(rows):
    x = _col(rows, "temperature")
    z = stats.zscore(x, ddof=1)
    n = len(x)
    tk = [k * z[:k].mean() ** 2 + (n - k) * z[k:].mean() ** 2 for k in range(1, n)]
    i = int(np.argmax(tk))
    return [{"t0": float(tk[i]), "last_year_before_break": int(rows[i]["year"]),
             "shift": float(x[i + 1:].mean() - x[: i + 1].mean())}]


def mann_kendall_hamed_rao_trend(rows):
    x = _col(rows, "temperature")
    year = _col(rows, "year")
    n = len(x)
    i, j = np.triu_indices(n, 1)
    s = int(np.sign(x[j] - x[i]).sum())
    _, ties = np.unique(x, return_counts=True)
    var = (n * (n - 1) * (2 * n + 5) - np.sum(ties * (ties - 1) * (2 * ties + 5))) / 18
    slope = np.median((x[j] - x[i]) / (year[j] - year[i]))
    ranks = stats.rankdata(np.round(x - slope * np.arange(1, n + 1), 10))
    d = ranks - ranks.mean()
    acc = sum((n - k) * (n - k - 1) * (n - k - 2) * float(d[:-k] @ d[k:]) / float(d @ d)
              for k in (1, 2, 3))
    factor = 1 + 2 / (n * (n - 1) * (n - 2)) * acc
    z = (s - np.sign(s)) / math.sqrt(var * factor)
    return [{"s": s, "correction_factor": float(factor), "z": float(z)}]


def d8_steepest_descent_flow_accumulation(rows):
    import networkx as nx

    elev = {(int(r["row"]), int(r["col"])): float(r["elevation"]) for r in rows}
    graph = nx.DiGraph()
    graph.add_nodes_from(elev)
    for (r, c), z in elev.items():
        options = []
        for dr in (-1, 0, 1):
            for dc in (-1, 0, 1):
                nb = (r + dr, c + dc)
                if (dr or dc) and nb in elev and z > elev[nb]:
                    options.append((-(z - elev[nb]) / math.hypot(dr, dc), nb))
        if options:
            graph.add_edge((r, c), min(options)[1])
    acc = {cell: len(nx.ancestors(graph, cell)) + 1 for cell in elev}
    top = sorted(acc, key=lambda cell: (-acc[cell], cell))[:5]
    return [{"row": r, "col": c, "accumulation": int(acc[(r, c)])} for r, c in top]


def oracle(method, rows):
    return globals()[method](rows)
