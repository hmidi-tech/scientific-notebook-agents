"""Independent oracle for pack p06_unsupervised, written from spec.json only."""

import math
from fractions import Fraction

import numpy as np
from scipy.linalg import sqrtm
from scipy.optimize import brentq
from scipy.sparse.csgraph import connected_components
from scipy.spatial.distance import cdist, pdist, squareform
from scipy.special import digamma, gammaln, logsumexp

VARS = ["bill_length_mm", "bill_depth_mm", "flipper_length_mm", "body_mass_g"]


def _load(rows):
    kept = [(i + 1, r) for i, r in enumerate(rows) if all(r[v] != "NA" for v in VARS)]
    ids = [i for i, _ in kept]
    x = np.array([[float(r[v]) for v in VARS] for _, r in kept])
    sp = np.array([r["species"] for _, r in kept])
    return ids, x, sp


def _z(x):
    return (x - x.mean(0)) / x.std(0, ddof=1)


def _integer(x):
    return np.rint(x * np.array([150, 450, 60, 1])).astype(np.int64)


def _d2(a):
    return ((a[:, None, :] - a[None, :, :]) ** 2).sum(2)


def _species_indices(z, sp):
    names = sorted(set(sp))
    groups = [np.where(sp == s)[0] for s in names]
    cents = np.array([z[g].mean(0) for g in groups])
    return names, groups, cents


def calinski(ids, x, sp):
    from sklearn.metrics import calinski_harabasz_score

    z = _z(x)
    _, groups, cents = _species_indices(z, sp)
    w = sum(((z[g] - c) ** 2).sum() for g, c in zip(groups, cents))
    b = ((z - z.mean(0)) ** 2).sum() - w
    return [dict(n=len(z), between_ss=float(b), within_ss=float(w),
                 calinski_harabasz=float(calinski_harabasz_score(z, sp)))]


def davies(ids, x, sp):
    z = _z(x)
    names, groups, cents = _species_indices(z, sp)
    s = [float(np.linalg.norm(z[g] - c, axis=1).mean()) for g, c in zip(groups, cents)]
    dist = cdist(cents, cents)
    worst = [max((s[i] + s[j]) / dist[i, j] for j in range(3) if j != i) for i in range(3)]
    db = float(np.mean(worst))
    return [dict(species=str(n), scatter=s[i], worst_ratio=float(worst[i]), davies_bouldin=db)
            for i, n in enumerate(names)]


def dunn(ids, x, sp):
    d = squareform(pdist(_z(x)))
    same = sp[:, None] == sp[None, :]
    lo = float(d[~same].min())
    hi = float(d[same].max())
    return [dict(min_between_distance=lo, max_diameter=hi, dunn_index=lo / hi)]


def cindex(ids, x, sp):
    d = pdist(_z(x))
    i, j = np.triu_indices(len(x), 1)
    mask = sp[i] == sp[j]
    nw = int(mask.sum())
    srt = np.sort(d)
    s = float(d[mask].sum())
    lo = float(srt[:nw].sum())
    hi = float(srt[-nw:].sum())
    return [dict(within_pairs=nw, within_sum=s, min_sum=lo, max_sum=hi,
                 c_index=(s - lo) / (hi - lo))]


def fcm(ids, x, sp):
    z = _z(x)
    v = np.array([z[np.where(sp == s)[0][0]] for s in ["Adelie", "Chinstrap", "Gentoo"]])

    def member(v):
        d2 = cdist(z, v, "sqeuclidean")
        zero = d2 == 0
        with np.errstate(divide="ignore", invalid="ignore"):
            inv = 1 / d2
            u = inv / inv.sum(1, keepdims=True)
        rows = zero.any(1)
        u[rows] = zero[rows] / zero[rows].sum(1, keepdims=True)
        return u

    for _ in range(100000):
        u = member(v)
        new = (u ** 2).T @ z / (u ** 2).sum(0)[:, None]
        delta = np.abs(new - v).max()
        v = new
        if delta < 1e-12:
            break
    u = member(v)
    pc = float((u ** 2).sum() / len(z))
    return [dict(cluster=k + 1, center_bill_length=float(v[k, 0]),
                 center_bill_depth=float(v[k, 1]), center_flipper=float(v[k, 2]),
                 center_mass=float(v[k, 3]), membership_sum=float(u[:, k].sum()),
                 partition_coefficient=pc) for k in range(3)]


def density_peaks(ids, x, sp):
    d2 = _d2(_integer(x))
    n = len(x)
    d = np.sqrt(d2) / 1000
    rho = [math.fsum(math.exp(-int(d2[i, j]) / 1e6 / 0.25) for j in range(n) if j != i)
           for i in range(n)]
    order = sorted(range(n), key=lambda i: (-rho[i], ids[i]))
    delta = [0.0] * n
    parent = [-1] * n
    delta[order[0]] = float(d[order[0]].max())
    for pos in range(1, n):
        i = order[pos]
        p = min(order[:pos], key=lambda j: (int(d2[i, j]), ids[j]))
        parent[i] = p
        delta[i] = float(d[i, p])
    centres = sorted(range(n), key=lambda i: (-rho[i] * delta[i], ids[i]))[:3]
    label = {}
    for i in order:
        label[i] = i if i in centres else label[parent[i]]
    return [dict(center_id=ids[c], rho=rho[c], delta=delta[c],
                 cluster_size=sum(1 for v in label.values() if v == c)) for c in centres]


def jarvis(ids, x, sp):
    d2 = _d2(_integer(x))
    n = len(x)
    member = np.zeros((n, n), dtype=int)
    for i in range(n):
        near = sorted((j for j in range(n) if j != i), key=lambda j: (int(d2[i, j]), ids[j]))[:12]
        member[i, near] = 1
    adj = (member & member.T) & ((member @ member.T) >= 6)
    count, lab = connected_components(adj, directed=False)
    comps = [[ids[i] for i in range(n) if lab[i] == c] for c in range(count)]
    small = sum(len(c) for c in comps if len(c) < 5)
    big = sorted((c for c in comps if len(c) >= 5), key=lambda c: (-len(c), min(c)))
    return [dict(smallest_id=min(c), size=len(c), total_clusters=int(count),
                 points_in_small_clusters=small) for c in big]


def upgma(ids, x, sp):
    a = _integer(x)[::6]
    n = len(a)
    d = np.sqrt(_d2(a)) / 1000
    clusters = [[i] for i in range(n)]  # kept in order of minimum id
    coph = np.zeros((n, n))
    heights = []
    while len(clusters) > 1:
        best = None
        for p in range(len(clusters)):
            for q in range(p + 1, len(clusters)):
                h = math.fsum(d[np.ix_(clusters[p], clusters[q])].ravel()) / (
                    len(clusters[p]) * len(clusters[q]))
                if best is None or h < best[0] - 1e-12:
                    best = (h, p, q)
        h, p, q = best
        for i in clusters[p]:
            for j in clusters[q]:
                coph[i, j] = coph[j, i] = h
        heights.append(h)
        clusters[p] = sorted(clusters[p] + clusters[q])
        del clusters[q]
    iu = np.triu_indices(n, 1)
    return [dict(points=n, final_merge_height=float(heights[-1]),
                 second_last_merge_height=float(heights[-2]),
                 cophenetic_correlation=float(np.corrcoef(d[iu], coph[iu])[0, 1]))]


def hbos(ids, x, sp):
    v = np.rint(x * np.array([10, 10, 1, 1])).astype(np.int64)
    n = len(v)
    counts = np.zeros_like(v)
    for j in range(4):
        c = v[:, j]
        b = np.minimum(9, 10 * (c - c.min()) // (c.max() - c.min()))
        counts[:, j] = np.bincount(b, minlength=10)[b]
    prod = [math.prod(int(c) for c in row) for row in counts]
    order = sorted(range(n), key=lambda i: (prod[i], ids[i]))[:6]
    return [dict(rank=r + 1, id=ids[i],
                 score=float(-sum(math.log(int(c) / n) for c in counts[i])))
            for r, i in enumerate(order)]


def ecod(ids, x, sp):
    from scipy.stats import rankdata, skew

    n = len(x)
    left = rankdata(x, method="max", axis=0) / n
    right = rankdata(-x, method="max", axis=0) / n
    g = skew(x, axis=0, bias=True)
    auto = np.where(g < 0, left, right)
    sums = [-np.log(m).sum(1) for m in (left, right, auto)]
    score = np.maximum.reduce(sums)
    order = sorted(range(n), key=lambda i: (-round(float(score[i]), 10), ids[i]))[:6]
    return [dict(rank=r + 1, id=ids[i], left_sum=float(sums[0][i]), right_sum=float(sums[1][i]),
                 auto_sum=float(sums[2][i]), score=float(score[i])) for r, i in enumerate(order)]


def fabod(ids, x, sp):
    a = _integer(x)
    d2 = _d2(a)
    n = len(a)
    out = []
    for i in range(n):
        near = sorted((j for j in range(n) if d2[i, j] > 0),
                      key=lambda j: (int(d2[i, j]), ids[j]))[:15]
        diff = (a[near] - a[i]) / 1000
        gram = diff @ diff.T
        sq = np.diag(gram)
        p, q = np.triu_indices(len(near), 1)
        v = gram[p, q] / (sq[p] * sq[q])
        w = 1 / np.sqrt(sq[p] * sq[q])
        mean = (w * v).sum() / w.sum()
        out.append(float((w * (v - mean) ** 2).sum() / w.sum()))
    order = sorted(range(n), key=lambda i: (out[i], ids[i]))[:6]
    return [dict(rank=r + 1, id=ids[i], abof=out[i]) for r, i in enumerate(order)]


def pca_q(ids, x, sp):
    z = _z(x)
    _, s, vt = np.linalg.svd(z, full_matrices=False)
    lam = s ** 2 / (len(z) - 1)
    q = ((z @ vt[2:].T) ** 2).sum(1)
    t1, t2, t3 = (float((lam[2:] ** r).sum()) for r in (1, 2, 3))
    h0 = 1 - 2 * t1 * t3 / (3 * t2 ** 2)
    c = 2.3263478740408408
    lim = t1 * (c * math.sqrt(2 * t2 * h0 ** 2) / t1 + 1
                + t2 * h0 * (h0 - 1) / t1 ** 2) ** (1 / h0)
    i = int(np.argmax(q))
    return [dict(q_limit=float(lim), exceedances=int((q > lim).sum()), max_q=float(q[i]),
                 max_q_id=ids[i], mean_q=float(q.mean()))]


def stahel(ids, x, sp):
    z = _z(x[:, :2])
    t = np.pi * np.arange(360) / 360
    p = z @ np.vstack([np.cos(t), np.sin(t)])
    dev = np.abs(p - np.median(p, axis=0))
    out = (dev / np.median(dev, axis=0)).max(1)
    order = sorted(range(len(z)), key=lambda i: (-round(float(out[i]), 10), ids[i]))[:6]
    return [dict(rank=r + 1, id=ids[i], outlyingness=float(out[i])) for r, i in enumerate(order)]


def perplexity(ids, x, sp):
    z = _z(x)
    n = len(z)
    d2 = cdist(z, z, "sqeuclidean")
    cond = np.zeros((n, n))
    sigma = np.zeros(n)
    for i in range(n):
        d = np.delete(d2[i], i)
        d0 = d - d.min()

        def probs(logb):
            e = -math.exp(logb) * d0
            return e - logsumexp(e)

        def gap(logb):
            lp = probs(logb)
            return -float((np.exp(lp) * lp).sum()) - math.log(30)

        logb = brentq(gap, -15, 15, xtol=1e-15, rtol=1e-15, maxiter=500)
        cond[i, np.arange(n) != i] = np.exp(probs(logb))
        sigma[i] = 1 / math.sqrt(2 * math.exp(logb))
    joint = (cond + cond.T) / (2 * n)
    return [dict(species=str(s), mean_sigma=float(sigma[sp == s].mean()),
                 same_species_mass=float(joint[np.ix_(sp == s, sp == s)].sum()),
                 total_mass=float(joint[sp == s].sum())) for s in sorted(set(sp))]


def fastica(ids, x, sp):
    z = _z(x)
    vals, vecs = np.linalg.eigh(np.corrcoef(x, rowvar=False))
    y = z @ (vecs @ np.diag(vals ** -0.5) @ vecs.T)
    w = np.array([1.0, 0, 0, 0])
    for _ in range(100000):
        g = np.tanh(y @ w)
        new = (y * g[:, None]).mean(0) - (1 - g ** 2).mean() * w
        new /= np.linalg.norm(new)
        done = 1 - abs(new @ w) < 1e-14
        w = new
        if done:
            break
    # polish towards the fixed point
    for _ in range(200):
        g = np.tanh(y @ w)
        new = (y * g[:, None]).mean(0) - (1 - g ** 2).mean() * w
        w = new / np.linalg.norm(new)
    if w[np.argmax(np.abs(w))] < 0:
        w = -w
    s = y @ w
    m2 = (s ** 2).mean()
    return [dict(w1=float(w[0]), w2=float(w[1]), w3=float(w[2]), w4=float(w[3]),
                 excess_kurtosis=float((s ** 4).mean() / m2 ** 2 - 3),
                 skewness=float((s ** 3).mean() / m2 ** 1.5))]


def velicer(ids, x, sp):
    r = np.corrcoef(x, rowvar=False)
    vals, vecs = np.linalg.eigh(r)
    vals, vecs = vals[::-1], vecs[:, ::-1]
    f = []
    for m in range(4):
        load = vecs[:, :m] * np.sqrt(vals[:m])
        c = r - load @ load.T
        s = 1 / np.sqrt(np.diag(c))
        p = c * np.outer(s, s)
        f.append(float((p[~np.eye(4, dtype=bool)] ** 2).mean()))
    best = int(np.argmin(f))
    return [dict(components=m, average_squared_partial=f[m], selected_components=best)
            for m in range(4)]


def lscv(ids, x, sp):
    v = x[:, 0]
    n = len(v)
    d2 = (v[:, None] - v[None, :]) ** 2
    off = d2[~np.eye(n, dtype=bool)]

    def score(h):
        first = np.exp(-d2 / (4 * h * h)).sum() / math.sqrt(4 * math.pi * h * h) / n ** 2
        loo = np.exp(-off / (2 * h * h)).sum() / math.sqrt(2 * math.pi * h * h) / (n - 1)
        return float(first - 2 * loo / n)

    vals = [(score(k / 20), k / 20) for k in range(10, 81)]
    best, h = min(vals)
    return [dict(n=n, best_h=h, best_lscv=best, lscv_at_h1=score(1.0), lscv_at_h3=score(3.0))]


def knuth(ids, x, sp):
    v = np.rint(x[:, 0] * 10).astype(np.int64)
    n = len(v)
    res = []
    for m in range(1, 41):
        b = np.minimum(m - 1, m * (v - v.min()) // (v.max() - v.min()))
        c = np.bincount(b, minlength=m)
        lp = (n * math.log(m) + gammaln(m / 2) - m * gammaln(0.5) - gammaln(n + m / 2)
              + gammaln(c + 0.5).sum())
        res.append((float(lp), m, int((c > 0).sum())))
    res.sort(key=lambda t: (-t[0], t[1]))
    return [dict(rank=i + 1, bins=m, log_posterior=lp, occupied_bins=o)
            for i, (lp, m, o) in enumerate(res[:3])]


def kl_entropy(ids, x, sp):
    z = _z(x)
    n = len(z)
    d = squareform(pdist(z))
    np.fill_diagonal(d, np.inf)
    r = np.sort(d, axis=1)[:, 4]
    h = float(digamma(n) - digamma(5) + math.log(math.pi ** 2 / 2) + 4 * np.log(r).mean())
    det = np.linalg.det(np.corrcoef(x, rowvar=False))
    g = 0.5 * math.log((2 * math.pi * math.e) ** 4 * det)
    return [dict(n=n, entropy=h, gaussian_entropy=g, negentropy=g - h)]


def sinkhorn(ids, x, sp):
    z = _z(x[:, :2])
    c = cdist(z[sp == "Adelie"], z[sp == "Chinstrap"], "sqeuclidean")
    n, m = c.shape
    k = np.exp(-c)
    a, b = np.full(n, 1 / n), np.full(m, 1 / m)
    v = np.ones(m)
    for it in range(2000000):
        u = a / (k @ v)
        v = b / (k.T @ u)
        if it % 20 == 0 and np.abs(u * (k @ v) - a).max() < 1e-14:
            break
    u = a / (k @ v)
    p = u[:, None] * k * v[None, :]
    assert np.abs(p.sum(1) - a).max() < 1e-13 and np.abs(p.sum(0) - b).max() < 1e-13
    cost = float((p * c).sum())
    nz = p[p > 0]
    ent = float(-(nz * np.log(nz)).sum())
    return [dict(transport_cost=cost, plan_entropy=ent, regularized_objective=cost - ent,
                 max_plan_entry=float(p.max()))]


def bures(ids, x, sp):
    z = _z(x)
    names = sorted(set(sp))
    out = []
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            za, zb = z[sp == a], z[sp == b]
            s1, s2 = np.cov(za, rowvar=False), np.cov(zb, rowvar=False)
            mean = float(((za.mean(0) - zb.mean(0)) ** 2).sum())
            r1 = np.real(sqrtm(s1))
            cov = float(np.trace(s1 + s2) - 2 * np.trace(np.real(sqrtm(r1 @ s2 @ r1))))
            out.append(dict(first=str(a), second=str(b), mean_part=mean, covariance_part=cov,
                            w2=math.sqrt(mean + cov)))
    return out


def _mask(n):
    hidden = np.zeros((n, 4), dtype=bool)
    for i in range(0, n, 5):
        hidden[i, (i // 5) % 4] = True
    return hidden


def soft_impute(ids, x, sp):
    hid = _mask(len(x))
    obs = np.ma.array(x, mask=hid)
    mean = np.asarray(obs.mean(0))
    sd = np.asarray(obs.std(0, ddof=1))
    z = (x - mean) / sd
    m = np.zeros_like(z)
    for _ in range(100000):
        u, s, vt = np.linalg.svd(np.where(hid, m, z), full_matrices=False)
        new = (u * np.maximum(s - 5, 0)) @ vt
        delta = np.abs(new - m).max()
        m = new
        if delta < 1e-12:
            break
    s = np.linalg.svd(m, compute_uv=False)
    return [dict(hidden=int(hid.sum()), rank=int((s > 1e-6).sum()), nuclear_norm=float(s.sum()),
                 hidden_rmse=float(np.sqrt(((m - z)[hid] ** 2).mean())))]


def em(ids, x, sp):
    hid = _mask(len(x))
    n = len(x)
    obs = np.ma.array(x, mask=hid)
    mu = np.asarray(obs.mean(0))
    cov = np.diag(np.asarray(obs.var(0)))
    patterns = [(np.array(p), np.where((hid == np.array(p)).all(1))[0])
                for p in sorted({tuple(r) for r in hid})]
    for _ in range(100000):
        filled = x.copy()
        extra = np.zeros((4, 4))
        for h, idx in patterns:
            if not h.any():
                continue
            o = ~h
            beta = np.linalg.solve(cov[np.ix_(o, o)], cov[np.ix_(o, h)]).T
            filled[np.ix_(idx, h)] = mu[h] + (x[np.ix_(idx, o)] - mu[o]) @ beta.T
            extra[np.ix_(h, h)] += len(idx) * (cov[np.ix_(h, h)] - beta @ cov[np.ix_(o, h)])
        new_mu = filled.mean(0)
        dev = filled - new_mu
        new_cov = (dev.T @ dev + extra) / n
        old = np.concatenate([mu, cov.ravel()])
        new = np.concatenate([new_mu, new_cov.ravel()])
        mu, cov = new_mu, new_cov
        if (np.abs(new - old) / np.maximum(np.abs(old), 1e-12)).max() < 1e-13:
            break
    out = []
    for j, name in enumerate(VARS):
        h = hid[:, j]
        # conditional means under the converged parameters
        o = np.arange(4) != j
        beta = np.linalg.solve(cov[np.ix_(o, o)], cov[o, j])
        pred = mu[j] + (x[h][:, o] - mu[o]) @ beta
        out.append(dict(variable=name, mean=float(mu[j]), variance=float(cov[j, j]),
                        imputation_rmse=float(np.sqrt(((pred - x[h, j]) ** 2).mean()))))
    return out


def gower(ids, x, sp):
    hid = _mask(len(x))
    obs = np.ma.array(x, mask=hid)
    rng = np.asarray(obs.max(0) - obs.min(0))
    donors = np.where(~hid.any(1))[0]
    out = []
    for j, name in enumerate(VARS):
        preds, truth = [], []
        o = np.arange(4) != j
        for i in np.where(hid[:, j])[0]:
            d = (np.abs(x[donors][:, o] - x[i, o]) / rng[o]).mean(1)
            near = sorted(range(len(donors)),
                          key=lambda k: (round(float(d[k]), 12), ids[donors[k]]))[:7]
            w = 1 / (d[near] + 0.001)
            preds.append(float((w * x[donors[near], j]).sum() / w.sum()))
            truth.append(float(x[i, j]))
        out.append(dict(variable=name, hidden=len(preds), mean_imputed=float(np.mean(preds)),
                        mae=float(np.mean(np.abs(np.subtract(preds, truth))))))
    return out


METHODS = {
    "calinski_harabasz_index": calinski,
    "davies_bouldin_index": davies,
    "dunn_separation_index": dunn,
    "hubert_levin_c_index": cindex,
    "fuzzy_c_means_partition": fcm,
    "density_peaks_clustering": density_peaks,
    "jarvis_patrick_shared_neighbors": jarvis,
    "upgma_cophenetic_correlation": upgma,
    "histogram_based_outlier_score": hbos,
    "ecod_tail_probability_outliers": ecod,
    "fast_angle_based_outlier_factor": fabod,
    "pca_residual_q_statistic_control": pca_q,
    "stahel_donoho_outlyingness": stahel,
    "entropic_perplexity_affinities": perplexity,
    "fastica_tanh_component": fastica,
    "velicer_minimum_average_partial": velicer,
    "least_squares_cross_validation_bandwidth": lscv,
    "knuth_optimal_bin_number": knuth,
    "kozachenko_leonenko_entropy": kl_entropy,
    "sinkhorn_entropic_transport": sinkhorn,
    "bures_wasserstein_gaussian_distance": bures,
    "soft_impute_nuclear_norm": soft_impute,
    "gaussian_em_missing_data": em,
    "knn_gower_distance_imputation": gower,
}


def oracle(method, rows):
    return METHODS[method](*_load(rows))
