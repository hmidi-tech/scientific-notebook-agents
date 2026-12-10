"""Independent oracle for pack a01_acquired (SYNTHETIC data)."""

import math

import numpy as np
from scipy import optimize, special, stats


def _surv(rows, cov):
    return [(int(r["subject"]), r["stratum"], float(r["week"]), int(r["arrest"]),
             float(r[cov])) for r in rows]


def _cox_terms(data, beta):
    """Efron log likelihood, score and observed information."""
    ll = score = info = 0.0
    for s in sorted({d[1] for d in data}):
        sub = [d for d in data if d[1] == s]
        for t in sorted({d[2] for d in sub if d[3]}):
            risk = np.array([d[4] for d in sub if d[2] >= t])
            dead = np.array([d[4] for d in sub if d[2] == t and d[3]])
            wr, wd = np.exp(beta * risk), np.exp(beta * dead)
            ll += beta * dead.sum()
            score += dead.sum()
            for k in range(len(dead)):
                f = k / len(dead)
                s0, s1, s2 = ((wr * risk**p).sum() - f * (wd * dead**p).sum()
                              for p in range(3))
                ll -= math.log(s0)
                score -= s1 / s0
                info += s2 / s0 - (s1 / s0) ** 2
    return float(ll), float(score), float(info)


def _cox_fit(data):
    beta = 0.0
    for _ in range(100):
        ll, g, h = _cox_terms(data, beta)
        step = g / h
        while _cox_terms(data, beta + step)[0] < ll - 1e-12:
            step /= 2
        beta += step
        if abs(step) < 1e-13:
            break
    return float(beta)


def _efron(rows):
    data = _surv(rows, "prio")
    beta = _cox_fit(data)
    ll, _, info = _cox_terms(data, beta)
    return [{"beta": beta, "standard_error": 1 / math.sqrt(info),
             "log_likelihood_null": _cox_terms(data, 0.0)[0],
             "log_likelihood_fit": ll, "events": sum(d[3] for d in data)}]


def _event_sets(data, beta, stratum, upto):
    for sid, s, t, e, _ in data:
        if s == stratum and e and t <= upto:
            x = np.array([d[4] for d in data if d[1] == s and d[2] >= t])
            w = np.exp(beta * x)
            yield float(w.sum()), float((w * x).sum() / w.sum())


def _deviance(rows):
    data = _surv(rows, "prio")
    beta = _cox_fit(data)
    out = []
    for sid, s, t, e, x in sorted(data):
        h = sum(1 / s0 for s0, _ in _event_sets(data, beta, s, t))
        m = e - h * math.exp(beta * x)
        term = m + (math.log(e - m) if e else 0.0)
        dev = float(np.sign(m)) * math.sqrt(max(-2 * term, 0.0))
        out.append({"subject": sid, "martingale": float(m), "deviance": dev})
    return out


def _score(rows):
    data = _surv(rows, "age")
    beta = _cox_fit(data)
    info = _cox_terms(data, beta)[2]
    out = []
    for sid, s, t, e, x in sorted(data):
        w = math.exp(beta * x)
        val = 0.0
        if e:
            risk = np.array([d[4] for d in data if d[1] == s and d[2] >= t])
            wr = np.exp(beta * risk)
            val = x - float((wr * risk).sum() / wr.sum())
        val -= sum(w * (x - xb) / s0 for s0, xb in _event_sets(data, beta, s, t))
        out.append({"subject": sid, "score_residual": float(val),
                    "delta_beta": float(val / info)})
    return out


def _concordance(rows):
    data = _surv(rows, "risk_score")
    out, total = [], np.zeros(3, dtype=int)

    def row(label, c):
        n = int(c.sum())
        return {"stratum": label, "comparable": n, "concordant": int(c[0]),
                "discordant": int(c[1]), "tied": int(c[2]),
                "c_index": float((c[0] + 0.5 * c[2]) / n)}

    for s in sorted({d[1] for d in data}):
        sub = [d for d in data if d[1] == s]
        c = np.zeros(3, dtype=int)
        # ordered pairs (a fails first, b outlives a)
        for a in sub:
            for b in sub:
                if a[3] and (a[2] < b[2] or (a[2] == b[2] and not b[3])):
                    c[0 if a[4] > b[4] else 2 if a[4] == b[4] else 1] += 1
        total += c
        out.append(row(s, c))
    out.append(row("ALL", total))
    return out


def _logp(point):
    x = np.atleast_1d(np.asarray(point, dtype=float))
    return float(np.sum(np.logaddexp(-0.5 * (x - 2) ** 2, -0.5 * (x + 2) ** 2)
                        - 0.5 * math.log(2 * math.pi) - math.log(2)))


def _ensemble(rows, kind):
    cols = ["x1", "x2"] if kind == "snooker" else ["x"]
    pos = {int(r["walker"]): np.array([float(r[c]) for c in cols])
           for r in rows if r["kind"] == "init"}
    acc = {k: 0 for k in pos}
    draws = sorted((r for r in rows if r["kind"] == "draw"),
                   key=lambda r: (int(r["step"]), int(r["walker"])))
    for r in draws:
        k = int(r["walker"])
        x = pos[k]
        extra = 0.0
        if kind == "stretch":
            xj = pos[int(r["partner"])]
            z = (float(r["u_stretch"]) + 1) ** 2 / 2
            y = xj + z * (x - xj)
        else:
            a, b = pos[int(r["partner_a"])], pos[int(r["partner_b"])]
            if kind == "de":
                gamma = 2.38 / math.sqrt(2) * (1 + 0.1 * float(r["normal_draw"]))
                y = x + gamma * (a - b)
            else:
                anchor = pos[int(r["anchor"])]
                norm = float(np.linalg.norm(x - anchor))
                e = (x - anchor) / norm
                y = x + 1.7 * (e @ a - e @ b) * e
                extra = math.log(float(np.linalg.norm(y - anchor))) - math.log(norm)
        if math.log(float(r["u_accept"])) < extra + _logp(y) - _logp(x):
            pos[k] = y
            acc[k] += 1
    out = []
    for k in sorted(pos):
        if kind == "snooker":
            out.append({"walker": k, "final_x1": float(pos[k][0]),
                        "final_x2": float(pos[k][1]), "accepted": acc[k]})
        else:
            out.append({"walker": k, "final_x": float(pos[k][0]),
                        "accepted": acc[k], "final_log_density": _logp(pos[k])})
    return out


def _sokal(rows):
    walkers = sorted({int(r["walker"]) for r in rows})
    chains = []
    for w in walkers:
        sub = sorted((int(r["step"]), float(r["x"])) for r in rows
                     if int(r["walker"]) == w)
        v = np.array([x for _, x in sub])
        v = v - v.mean()
        c = np.correlate(v, v, mode="full")[len(v) - 1:]
        chains.append(c / c[0])
    rho = np.mean(chains, axis=0)
    n = len(rho)
    tau = 2 * np.cumsum(rho) - 1
    window = next((m for m in range(n) if m >= 5 * tau[m]), n - 1)
    return [{"window": int(window), "tau": float(tau[window]),
             "effective_samples": float(len(walkers) * n / tau[window]),
             "lag1_autocorrelation": float(rho[1])}]


def _sdr(rows):
    r = np.array([10.0, 10.0])
    p, dprev = np.zeros(2), np.zeros(2)
    best, opt, out = -math.inf, None, []
    for row in rows:
        x, y = float(row["x"]), float(row["y"])
        f = (20 * math.exp(-0.2 * math.sqrt(0.5 * (x * x + y * y)))
             + math.exp(0.5 * (math.cos(2 * math.pi * x) + math.cos(2 * math.pi * y)))
             - 20 - math.e)
        if f > best:
            best, opt = f, np.array([x, y])
        d = 2 * (opt - p) / r
        c = d * dprev
        chat = np.sign(c) * np.sqrt(np.abs(c))
        gamma = 0.5 * (1.0 * (1 + chat) + 0.7 * (1 - chat))
        r = np.maximum((0.9 + np.abs(d) * (gamma - 0.9)) * r, 0.5)
        lo = np.clip(opt - r / 2, -5, 5)
        hi = np.clip(opt + r / 2, -5, 5)
        p, dprev = opt.copy(), d
        out.append({"iteration": int(row["iteration"]),
                    "x_lower": float(lo[0]), "x_upper": float(hi[0]),
                    "y_lower": float(lo[1]), "y_upper": float(hi[1]),
                    "best_value": float(best)})
    return out


def _ucb(rows):
    from sklearn.gaussian_process import GaussianProcessRegressor
    from sklearn.gaussian_process.kernels import Matern

    obs = [r for r in rows if r["kind"] == "observed"]
    xs = [[float(r["x"]), float(r["y"])] for r in obs]
    ts = [float(r["target"]) for r in obs]
    cand = np.array([[float(r["x"]), float(r["y"])] for r in rows
                     if r["kind"] == "candidate"])
    chosen, out = set(), []
    for rnd in range(1, 4):
        gp = GaussianProcessRegressor(Matern(1.0, nu=2.5), alpha=0.001,
                                      optimizer=None, normalize_y=False)
        gp.fit(np.array(xs), np.array(ts))
        mu, sd = gp.predict(cand, return_std=True)
        score = mu + 2.5 * sd
        score[list(chosen)] = -np.inf
        i = int(np.argmax(score))
        chosen.add(i)
        x, y = float(cand[i, 0]), float(cand[i, 1])
        target = -x**2 - (y - 1) ** 2 + 1
        out.append({"round": rnd, "x": x, "y": y, "mean": float(mu[i]),
                    "std": float(sd[i]), "ucb": float(score[i]),
                    "target": float(target)})
        xs.append([x, y])
        ts.append(target)
    return out


def _lml(rows):
    x = np.array([[float(r["x"]), float(r["y"])] for r in rows])
    t = np.array([float(r["target"]) for r in rows])
    t = t - t.mean()
    n = len(t)
    dist = np.linalg.norm(x[:, None] - x[None, :], axis=2)
    out = []
    for ell in (0.25, 0.5, 1.0, 2.0, 4.0, 8.0):
        a = math.sqrt(5) * dist / ell
        k = (1 + a + a**2 / 3) * np.exp(-a) + 0.001 * np.eye(n)
        fit = float(-0.5 * t @ np.linalg.solve(k, t))
        logdet = float(np.linalg.slogdet(k)[1])
        out.append({"length_scale": ell, "data_fit": fit, "log_determinant": logdet,
                    "log_marginal_likelihood":
                        fit - 0.5 * logdet - n / 2 * math.log(2 * math.pi)})
    best = max(range(len(out)), key=lambda i: out[i]["log_marginal_likelihood"])
    for i, row in enumerate(out):
        row["selected"] = int(i == best)
    return out


def _unmix(rows):
    a = np.array([[float(r["peak_profile"]), float(r["background_profile"])]
                  for r in rows])
    var = a @ np.array([18.0, 30.0])
    w = a / np.sqrt(var)[:, None]
    _, r = np.linalg.qr(w)
    rinv = np.linalg.inv(r)
    cov = rinv @ rinv.T
    sd = np.sqrt(np.diag(cov))
    ind = 1 / np.linalg.norm(w, axis=0)
    return [{"sigma_signal": float(sd[0]), "sigma_background": float(sd[1]),
             "correlation": float(cov[0, 1] / (sd[0] * sd[1])),
             "relative_error_signal_percent": float(100 * sd[0] / 18),
             "independent_sigma_signal": float(ind[0]),
             "independent_sigma_background": float(ind[1])}]


def _currie(rows):
    out = []
    for r in rows:
        b = float(r["background_mean"])
        n = 0
        while stats.poisson.sf(n, b) > 0.05:
            n += 1
        # P(N <= n | mu) equals the regularized upper incomplete gamma Q(n+1, mu)
        mu = float(special.gammainccinv(n + 1, 0.05))
        out.append({"roi": r["roi"], "critical_count": n,
                    "false_positive_probability": float(stats.poisson.sf(n, b)),
                    "detection_limit_signal": mu - b})
    return out


_METHODS = {
    "stratified_cox_efron_partial_likelihood": _efron,
    "cox_deviance_residuals": _deviance,
    "cox_score_residual_delta_beta": _score,
    "stratified_harrell_concordance": _concordance,
    "goodman_weare_stretch_move": lambda rows: _ensemble(rows, "stretch"),
    "differential_evolution_ensemble_move": lambda rows: _ensemble(rows, "de"),
    "differential_evolution_snooker_move": lambda rows: _ensemble(rows, "snooker"),
    "sokal_windowed_integrated_autocorrelation_time": _sokal,
    "sequential_domain_reduction": _sdr,
    "gp_upper_confidence_bound_acquisition": _ucb,
    "gp_marginal_likelihood_length_scale_selection": _lml,
    "poisson_peak_background_unmixing_covariance": _unmix,
    "currie_exact_poisson_detection_limit": _currie,
}


def oracle(method, rows):
    return _METHODS[method](rows)
