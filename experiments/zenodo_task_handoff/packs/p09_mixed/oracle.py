"""Independent oracle for pack p09_mixed, written from spec.json only."""

import math
from collections import defaultdict
from datetime import datetime
from fractions import Fraction

import networkx as nx
import numpy as np
from scipy import linalg, stats
from scipy.spatial.distance import cdist

FEATS = ["sepal_length", "sepal_width", "petal_length", "petal_width"]


def _col(rows, name):
    return np.array([float(r[name]) for r in rows])


def _iris(rows):
    X = np.array([[float(r[f]) for f in FEATS] for r in rows])
    y = np.array([r["species"] for r in rows])
    return X, y


def _two(rows):
    X, y = _iris(rows)
    keep = np.isin(y, ["versicolor", "virginica"])
    return X[keep], y[keep]


def _sqint(X):
    Z = np.rint(X * 10).astype(np.int64)
    return ((Z[:, None, :] - Z[None, :, :]) ** 2).sum(axis=2)


def _knn(D, k):
    n = len(D)
    return [sorted((j for j in range(n) if j != i), key=lambda j: (D[i, j], j))[:k]
            for i in range(n)]


def _graph(rows, carrier=None, largest=False):
    G = nx.Graph()
    for r in rows:
        if carrier is not None and r["carrier"] != carrier:
            continue
        a, b = r["origin"], r["destination"]
        G.add_node(a)
        G.add_node(b)
        if a != b:
            G.add_edge(a, b)
    if largest:
        G = G.subgraph(max(nx.connected_components(G), key=len)).copy()
    return G


def _ols(X, y):
    beta = linalg.lstsq(X, y)[0]
    e = y - X @ beta
    return beta, float(e @ e)


def _design(*cols):
    return np.column_stack([np.ones(len(cols[0])), *cols])


def _ticker(rows, t):
    return sorted((r for r in rows if r["ticker"] == t), key=lambda r: r["date"])


def friedman(rows):
    X, y = _two(rows)
    D = _sqint(X)
    n = len(X)
    parent = list(range(n))

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    deg = [0] * n
    cross = 0
    for _, i, j in sorted((int(D[i, j]), i, j) for i in range(n) for j in range(i + 1, n)):
        a, b = find(i), find(j)
        if a != b:
            parent[a] = b
            deg[i] += 1
            deg[j] += 1
            cross += int(y[i] != y[j])
    m = int((y == "versicolor").sum())
    k = n - m
    R = cross + 1
    C = sum(d * (d - 1) // 2 for d in deg)
    ER = 2 * m * k / n + 1
    var = (2 * m * k / (n * (n - 1))) * (
        (2 * m * k - n) / n
        + (C - n + 2) / ((n - 2) * (n - 3)) * (n * (n - 1) - 4 * m * k + 2))
    return [dict(runs=R, shared_node_pairs=C, expected_runs=float(ER),
                 z=float((R - ER) / math.sqrt(var)))]


def energy(rows):
    X, y = _two(rows)
    a, b = X[y == "versicolor"], X[y == "virginica"]
    A, B, C = (float(cdist(p, q).mean()) for p, q in ((a, b), (a, a), (b, b)))
    e = 2 * A - B - C
    return [dict(between_mean=A, within_versicolor=B, within_virginica=C, energy=e,
                 statistic=len(a) * len(b) / (len(a) + len(b)) * e, h=e / (2 * A))]


def schilling(rows):
    X, y = _two(rows)
    nb = _knn(_sqint(X), 3)
    n = len(X)
    same = sum(int(y[i] == y[j]) for i in range(n) for j in nb[i])
    n1 = int((y == "versicolor").sum())
    n2 = n - n1
    mu = (n1 * (n1 - 1) + n2 * (n2 - 1)) / (n * (n - 1))
    T = same / (n * 3)
    mutual = sum(1 for i in range(n) for j in nb[i] if i < j and i in nb[j])
    indeg = np.bincount([j for l in nb for j in l], minlength=n)
    return [dict(same=same, T=T, null_mean=mu, excess=T - mu, mutual_pairs=mutual,
                 max_indegree=int(indeg.max()))]


def mardia(rows):
    X, y = _iris(rows)
    out = []
    for s in sorted(set(y)):
        Z = X[y == s]
        n, p = Z.shape
        Z = Z - Z.mean(0)
        # whitening route: g_ij = u_i . u_j
        L = np.linalg.cholesky(Z.T @ Z / n)
        U = linalg.solve_triangular(L, Z.T, lower=True).T
        b1 = float(((U @ U.T) ** 3).sum() / n**2)
        out.append(dict(species=str(s), skewness=b1, statistic=n * b1 / 6,
                        df=p * (p + 1) * (p + 2) // 6))
    return out


def mauchly(rows):
    X, y = _iris(rows)
    out = []
    p = 4
    for s in sorted(set(y)):
        Z = X[y == s]
        n = len(Z)
        ev = np.linalg.eigvalsh(np.cov(Z.T))
        lw = float(np.log(ev).sum() - p * math.log(ev.mean()))
        c = 1 - (2 * p * p + p + 2) / (6 * p * (n - 1))
        out.append(dict(species=str(s), W=math.exp(lw), chi_square=-(n - 1) * c * lw,
                        df=p * (p + 1) // 2 - 1))
    return out


def kmo(rows):
    X, _ = _iris(rows)
    R = np.corrcoef(X.T)
    Q = np.linalg.inv(R)
    d = np.sqrt(np.diag(Q))
    A = -Q / np.outer(d, d)
    r2, a2 = R**2, A**2
    np.fill_diagonal(r2, 0)
    np.fill_diagonal(a2, 0)
    out = [dict(variable=f, msa=float(r2[i].sum() / (r2[i].sum() + a2[i].sum())))
           for i, f in enumerate(FEATS)]
    out.append(dict(variable="overall", msa=float(r2.sum() / (r2.sum() + a2.sum()))))
    return out


def tomek(rows):
    X, y = _iris(rows)
    D = _sqint(X)
    nn = [l[0] for l in _knn(D, 1)]
    out = [dict(i=i, j=j, distance=math.sqrt(int(D[i, j])) / 10)
           for i, j in enumerate(nn) if i < j and nn[j] == i and y[i] != y[j]]
    return out or [dict(i=-1, j=-1, distance=0.0)]


def laplacian(rows):
    X, _ = _iris(rows)
    D = _sqint(X)
    n = len(X)
    A = np.zeros((n, n), bool)
    for i, l in enumerate(_knn(D, 5)):
        A[i, l] = True
    W = np.where(A | A.T, np.exp(-D / 100.0), 0.0)
    d = W.sum(1)
    out = []
    for k, f in enumerate(FEATS):
        v = X[:, k] - (X[:, k] @ d) / d.sum()
        num = 0.5 * float((W * (v[:, None] - v[None, :]) ** 2).sum())
        out.append(dict(feature=f, score=num / float(v @ (d * v))))
    return sorted(out, key=lambda r: r["score"])


def alignment(rows):
    X, y = _iris(rows)
    K = np.exp(-cdist(X, X, "sqeuclidean") / 2)
    Y = (y[:, None] == y[None, :]).astype(float)

    def center(M):
        return M - M.mean(0) - M.mean(1)[:, None] + M.mean()

    def al(P, Q):
        return float((P * Q).sum() / math.sqrt((P * P).sum() * (Q * Q).sum()))

    return [dict(centered_alignment=al(center(K), center(Y)),
                 uncentered_alignment=al(K, Y))]


def wilks(rows):
    X, y = _iris(rows)
    out = []
    for s in sorted(set(y)):
        idx = np.flatnonzero(y == s)
        Z = X[idx] - X[idx].mean(0)
        n = len(Z)
        q = np.einsum("ij,ji->i", Z, np.linalg.solve(Z.T @ Z, Z.T))
        lam = 1 - n / (n - 1) * q
        k = int(np.flatnonzero(lam <= lam.min() + 1e-12)[0])
        out.append(dict(species=str(s), row_index=int(idx[k]), wilks_lambda=float(lam[k]),
                        d2=float(q[k] * (n - 1))))
    return out


def goldfeld(rows):
    rs = sorted(rows, key=lambda r: float(r["weight"]))
    res = []
    for part in (rs[:157], rs[-157:]):
        res.append(_ols(_design(_col(part, "weight"), _col(part, "hp")), _col(part, "mpg"))[1])
    return [dict(rss_low=res[0], rss_high=res[1], F=res[1] / res[0], df=154)]


def chow(rows):
    early = [r for r in rows if int(r["yr"]) <= 75]
    late = [r for r in rows if int(r["yr"]) >= 76]
    fits = [_ols(_design(_col(p, "weight")), _col(p, "mpg")) for p in (early, late, rows)]
    s = fits[0][1] + fits[1][1]
    n = len(early) + len(late)
    return [dict(n_early=len(early), n_late=len(late), slope_early=float(fits[0][0][1]),
                 slope_late=float(fits[1][0][1]), rss_pooled=fits[2][1],
                 F=((fits[2][1] - s) / 2) / (s / (n - 4)))]


def mallows(rows):
    names = ["cyl", "displ", "hp", "weight", "accel", "yr"]
    y = _col(rows, "mpg")
    n = len(y)
    res = []
    for mask in range(64):
        sel = [v for i, v in enumerate(names) if mask >> i & 1]
        X = np.column_stack([np.ones(n)] + [_col(rows, v) for v in sel])
        res.append((sel, _ols(X, y)[1]))
    s2 = res[63][1] / (n - 7)
    scored = sorted(((rss / s2 - n + 2 * (len(s) + 1), s) for s, rss in res),
                    key=lambda t: t[0])
    return [dict(rank=i + 1, predictors="+".join(s) or "none", q=len(s) + 1, cp=float(cp))
            for i, (cp, s) in enumerate(scored[:5])]


def cuzick(rows):
    score = {4: 1, 6: 2, 8: 3}
    kept = [r for r in rows if int(r["cyl"]) in score]
    s = np.array([score[int(r["cyl"])] for r in kept], float)
    rk = stats.rankdata(_col(kept, "mpg"))
    N = len(kept)
    T = float(s @ rk)
    L = float(s.sum())
    E = (N + 1) * L / 2
    V = (N + 1) / 12 * (N * float(s @ s) - L * L)
    return [dict(n=N, T=T, expected=E, variance=V, z=(T - E) / math.sqrt(V))]


def waerden(rows):
    x = _col(rows, "accel")
    g = np.array([int(r["origin"]) for r in rows])
    N = len(x)
    a = stats.norm.ppf(stats.rankdata(x) / (N + 1))
    s2 = float(a @ a) / (N - 1)
    groups = sorted(set(g.tolist()))
    T = sum((g == k).sum() * a[g == k].mean() ** 2 for k in groups) / s2
    return [dict(origin=int(k), n=int((g == k).sum()), mean_score=float(a[g == k].mean()),
                 statistic=float(T), df=2) for k in groups]


def hoeffding(rows):
    x, y = _col(rows, "accel"), _col(rows, "hp")
    n = len(x)
    R, S = stats.rankdata(x), stats.rankdata(y)

    def phi(v):
        return (v[None, :] < v[:, None]) + 0.5 * (v[None, :] == v[:, None])

    P = phi(x) * phi(y)
    Q = 1 + P.sum(1) - np.diag(P)
    D1 = float(((Q - 1) * (Q - 2)).sum())
    D2 = float(((R - 1) * (R - 2) * (S - 1) * (S - 2)).sum())
    D3 = float(((R - 2) * (S - 2) * (Q - 1)).sum())
    D = 30 * ((n - 2) * (n - 3) * D1 + D2 - 2 * (n - 2) * D3) / (
        n * (n - 1) * (n - 2) * (n - 3) * (n - 4))
    return [dict(n=n, D1=D1, D2=D2, D3=D3, D=D)]


def chatterjee(rows):
    w, m = _col(rows, "weight"), _col(rows, "mpg")
    out = []
    for name, x, y in (("weight_to_mpg", w, m), ("mpg_to_weight", m, w)):
        n = len(x)
        z = y[np.argsort(x, kind="stable")]
        r = stats.rankdata(z, method="max")
        lo = stats.rankdata(-z, method="max")
        xi = 1 - n * np.abs(np.diff(r)).sum() / (2 * (lo * (n - lo)).sum())
        out.append(dict(direction=name, xi=float(xi)))
    return out


def katz(rows):
    G = _graph(rows)
    nodes = sorted(G)
    A = nx.to_numpy_array(G, nodelist=nodes)
    x = np.linalg.solve(np.eye(len(nodes)) - 0.01 * A, np.ones(len(nodes)))
    top = sorted(zip(nodes, x), key=lambda t: (-t[1], t[0]))[:10]
    return [dict(airport=a, katz=float(v)) for a, v in top]


def efficiency(rows):
    G = _graph(rows)
    return [dict(nodes=G.number_of_nodes(), edges=G.number_of_edges(),
                 global_efficiency=float(nx.global_efficiency(G)),
                 local_efficiency=float(sum(nx.global_efficiency(G.subgraph(list(G[v])))
                                            for v in G) / len(G)))]


def onion(rows):
    H = _graph(rows)
    core = layer = 0
    core = 1
    layers = {}
    while len(H):
        core = max(core, min(d for _, d in H.degree()))
        layer += 1
        gone = [v for v, d in H.degree() if d <= core]
        for v in gone:
            layers[v] = layer
        H.remove_nodes_from(gone)
    vals = list(layers.values())
    return [dict(max_coreness=int(core), layers=layer, nodes_in_layer_1=vals.count(1),
                 nodes_in_last_layer=vals.count(layer), mean_layer=sum(vals) / len(vals))]


def estrada(rows):
    G = _graph(rows, "AS", True)
    nodes = sorted(G)
    d = np.diag(linalg.expm(nx.to_numpy_array(G, nodelist=nodes)))
    EE = float(d.sum())
    # round the sort key so that structurally equivalent nodes tie by code
    top = sorted(zip(nodes, d), key=lambda t: (-float(f"{t[1]:.11g}"), t[0]))[:8]
    return [dict(airport=a, subgraph_centrality=float(v), estrada_index=EE) for a, v in top]


def kemeny(rows):
    G = _graph(rows, "DL", True)
    A = nx.to_numpy_array(G)
    d = A.sum(1)
    ev = np.linalg.eigvalsh(A / np.sqrt(np.outer(d, d)))
    return [dict(nodes=G.number_of_nodes(), edges=G.number_of_edges(),
                 kemeny_constant=float((1 / (1 - ev[:-1])).sum()))]


def multiplex(rows):
    nb = defaultdict(lambda: defaultdict(set))
    carriers = set()
    for r in rows:
        carriers.add(r["carrier"])
        a, b = r["origin"], r["destination"]
        if a != b:
            nb[a][r["carrier"]].add(b)
            nb[b][r["carrier"]].add(a)
    M = len(carriers)
    cls = {"focused": [], "mixed": [], "multiplex": []}
    for layers in nb.values():
        k = [len(s) for s in layers.values()]
        o = sum(k)
        P = Fraction(M, M - 1) * (1 - Fraction(sum(v * v for v in k), o * o))
        key = "focused" if P < Fraction(1, 3) else ("mixed" if P <= Fraction(2, 3)
                                                     else "multiplex")
        cls[key].append((float(P), o))
    return [{"class": c, "airports": len(v),
             "mean_participation": sum(p for p, _ in v) / len(v) if v else 0.0,
             "mean_overlapping_degree": sum(o for _, o in v) / len(v) if v else 0.0}
            for c, v in cls.items()]


def funnel(rows):
    n = _col(rows, "civilian_labor_force")
    u = _col(rows, "unemployed")
    p0 = u.sum() / n.sum()
    z = (u / n - p0) / np.sqrt(p0 * (1 - p0) / n)
    g = int(0.1 * len(z))
    s = np.sort(z)
    phi = float((np.clip(z, s[g], s[-g - 1]) ** 2).mean())
    q = 1.959963984540054
    lim = q * math.sqrt(phi)
    return [dict(p0=float(p0), phi=phi, naive_flags=int((np.abs(z) > q).sum()),
                 adjusted_high=int((z > lim).sum()), adjusted_low=int((z < -lim).sum()))]


def atkinson(rows):
    x = _col(rows, "civilian_labor_force")
    out = []
    for e in (0.5, 1.0, 2.0):
        ede = float(stats.pmean(x, 1 - e)) if e != 1 else float(stats.gmean(x))
        out.append(dict(epsilon=e, equally_distributed_equivalent=ede,
                        atkinson=float(1 - ede / x.mean())))
    return out


def dalenius(rows):
    rate = _col(rows, "unemployment_rate")
    t = np.rint(rate * 10).astype(int)
    b = t // 5
    f = np.bincount(b - b.min())
    c = np.cumsum(np.sqrt(f))
    edges = [5 * (int(np.argmin(np.abs(c - h * c[-1] / 4))) + int(b.min()) + 1)
             for h in (1, 2, 3)]
    lab = np.searchsorted(edges, t, side="right")
    uppers = [e / 10 for e in edges] + [float(rate.max())]
    return [dict(stratum=h + 1, upper_boundary=float(uppers[h]),
                 counties=int((lab == h).sum()),
                 mean_rate=float(rate[lab == h].mean()) if (lab == h).any() else 0.0)
            for h in range(4)]


def huntington(rows):
    L = defaultdict(int)
    for r in rows:
        L[r["state"]] += int(r["civilian_labor_force"])
    # equivalent single sort of all priority values
    pr = sorted(((-v / math.sqrt(s * (s + 1)), st) for st, v in L.items()
                 for s in range(1, 435)))
    seats = {st: 1 for st in L}
    for _, st in pr[: 435 - len(L)]:
        seats[st] += 1
    top = sorted(L, key=lambda s: (-seats[s], s))[:8]
    return [dict(state=s, labor_force=L[s], seats=seats[s],
                 last_priority=L[s] / math.sqrt((seats[s] - 1) * seats[s])) for s in top]


def jenks(rows):
    x = np.sort([float(r["unemployment_rate"]) for r in rows if int(r["state"]) == 48])
    vals, cnt = np.unique(x, return_counts=True)
    m = len(vals)
    N = np.concatenate([[0], np.cumsum(cnt)])
    S = np.concatenate([[0], np.cumsum(cnt * vals)])
    Q = np.concatenate([[0], np.cumsum(cnt * vals**2)])

    def ssd(i, j):
        return Q[j] - Q[i] - (S[j] - S[i]) ** 2 / (N[j] - N[i])

    best = {(1, j): (ssd(0, j), [0, j]) for j in range(1, m + 1)}
    for k in range(2, 5):
        for j in range(k, m + 1):
            best[k, j] = min(((best[k - 1, i][0] + ssd(i, j), best[k - 1, i][1] + [j])
                              for i in range(k - 1, j)), key=lambda t: t[0])
    cuts = best[4, m][1]
    parts = [x[N[a]:N[b]] for a, b in zip(cuts[:-1], cuts[1:])]
    ssw = sum(((p - p.mean()) ** 2).sum() for p in parts)
    gvf = float(1 - ssw / ((x - x.mean()) ** 2).sum())
    return [dict(class_id=i + 1, lower=float(p[0]), upper=float(p[-1]), counties=len(p),
                 gvf=gvf) for i, p in enumerate(parts)]


def gabaix(rows):
    x = np.sort(_col(rows, "civilian_labor_force"))[::-1][:200]
    res = stats.linregress(np.log(x), np.log(np.arange(1, 201) - 0.5))
    z = float(-res.slope)
    return [dict(zeta=z, standard_error=z * math.sqrt(2 / 200),
                 intercept=float(res.intercept), r_squared=float(res.rvalue**2))]


def yang_zhang(rows):
    rs = _ticker(rows, "MSFT")
    O, H, L, C = (_col(rs, k) for k in ("open", "high", "low", "close"))
    o = np.log(O[1:] / C[:-1])
    u, d, c = (np.log(v[1:] / O[1:]) for v in (H, L, C))
    n = len(o)
    vo, vc = float(o.var(ddof=1)), float(c.var(ddof=1))
    vrs = float((u * (u - c) + d * (d - c)).mean())
    k = 0.34 / (1.34 + (n + 1) / (n - 1))
    yz = vo + k * vc + (1 - k) * vrs
    return [dict(n=n, overnight_variance=vo, open_close_variance=vc,
                 rogers_satchell_variance=vrs, yang_zhang_variance=yz,
                 annualized_volatility=math.sqrt(252 * yz))]


def lo_rs(rows):
    x = np.abs(np.diff(np.log(_col(_ticker(rows, "IBM"), "adjusted_close"))))
    n = len(x)
    e = x - x.mean()
    S = np.cumsum(e)
    R = float(S.max() - S.min())
    g = [float(e[j:] @ e[: n - j]) / n for j in range(21)]
    s2 = g[0] + 2 * sum((1 - j / 21) * g[j] for j in range(1, 21))
    return [dict(n=n, range=R, classical_v=R / math.sqrt(g[0] * n),
                 modified_v=R / math.sqrt(s2 * n))]


def roll(rows):
    out = []
    for t in ("AAPL", "IBM", "MSFT"):
        rs = _ticker(rows, t)
        r = np.diff(np.log(_col(rs, "adjusted_close")))
        yr = [row["date"][:4] for row in rs[1:]]
        pairs = defaultdict(list)
        for i in range(1, len(r)):
            if yr[i] == yr[i - 1]:
                pairs[yr[i]].append((r[i], r[i - 1]))
        spreads, neg = [], 0
        for y in sorted(pairs):
            if len(pairs[y]) < 2:
                continue
            cov = float(np.cov(np.array(pairs[y]).T)[0, 1])
            neg += cov < 0
            spreads.append(2 * math.sqrt(-cov) if cov < 0 else 0.0)
        out.append(dict(ticker=t, years=len(spreads), negative_cov_years=int(neg),
                        mean_spread=sum(spreads) / len(spreads)))
    return out


def _weighted(rows):
    G = nx.Graph()
    for r in rows:
        G.add_edge(r["source"], r["target"], weight=float(r["weight"]))
    return G


def disparity(rows):
    G = _weighted(rows)
    s = dict(G.degree(weight="weight"))

    def alpha(i, w):
        k = G.degree(i)
        return (1 - w / s[i]) ** (k - 1) if k > 1 else 1.0

    H = nx.Graph()
    for i, j, w in G.edges(data="weight"):
        if min(alpha(i, w), alpha(j, w)) < 0.05:
            H.add_edge(i, j, weight=w)
    return [dict(backbone_edges=H.number_of_edges(), backbone_nodes=H.number_of_nodes(),
                 weight_fraction=H.size("weight") / G.size("weight"),
                 largest_component_nodes=max(map(len, nx.connected_components(H)), default=0))]


def barrat(rows):
    G = _weighted(rows)
    cw, c = {}, nx.clustering(G)
    for i in G:
        k = G.degree(i)
        if k < 2:
            continue
        s = G.degree(i, weight="weight")
        tot = sum((G[i][j]["weight"] + G[i][h]["weight"]) / 2
                  for j in G[i] for h in G[i] if j != h and G.has_edge(j, h))
        cw[i] = tot / (s * (k - 1))
    top = sorted(G, key=lambda v: (-G.degree(v), v))[:8]
    out = [dict(node=v, degree=float(G.degree(v)), weighted_clustering=float(cw.get(v, 0.0)),
                clustering=float(c[v])) for v in top]
    m = len(cw)
    out.append(dict(node="MEAN", degree=sum(G.degree(v) for v in cw) / m,
                    weighted_clustering=sum(cw.values()) / m,
                    clustering=sum(c[v] for v in cw) / m))
    return out


def tidal(rows):
    ts = [datetime.fromisoformat(r["time"].replace("Z", "+00:00")) for r in rows]
    t = np.array([(v - ts[0]).total_seconds() / 3600 for v in ts])
    periods = [("M2", 12.4206012), ("S2", 12.0), ("K1", 23.93447213)]
    cols = [np.ones_like(t)]
    for T in [8766] + [p for _, p in periods]:
        cols += [np.cos(2 * np.pi * t / T), np.sin(2 * np.pi * t / T)]
    beta, rss = _ols(np.column_stack(cols), _col(rows, "temperature_c"))
    out = []
    for i, (name, _) in enumerate(periods):
        p, q = float(beta[3 + 2 * i]), float(beta[4 + 2 * i])
        out.append(dict(constituent=name, amplitude=math.hypot(p, q),
                        phase_deg=math.degrees(math.atan2(q, p)) % 360, residual_rss=rss))
    return out


METHODS = {
    "friedman_rafsky_mst_runs_test": friedman,
    "szekely_rizzo_energy_distance": energy,
    "schilling_henze_neighbor_coincidence": schilling,
    "mardia_multivariate_skewness": mardia,
    "mauchly_sphericity_test": mauchly,
    "kaiser_meyer_olkin_adequacy": kmo,
    "tomek_link_boundary_pairs": tomek,
    "laplacian_score_feature_ranking": laplacian,
    "centered_kernel_target_alignment": alignment,
    "wilks_scatter_ratio_outlier": wilks,
    "goldfeld_quandt_variance_split": goldfeld,
    "chow_structural_break_test": chow,
    "mallows_cp_exhaustive_subsets": mallows,
    "cuzick_ordered_rank_trend": cuzick,
    "van_der_waerden_normal_scores_location": waerden,
    "hoeffding_d_independence": hoeffding,
    "chatterjee_rank_correlation": chatterjee,
    "katz_attenuated_walk_centrality": katz,
    "latora_marchiori_network_efficiency": efficiency,
    "onion_decomposition_layers": onion,
    "estrada_subgraph_centrality": estrada,
    "kemeny_constant_random_walk": kemeny,
    "multiplex_participation_coefficient": multiplex,
    "spiegelhalter_funnel_overdispersion_limits": funnel,
    "atkinson_welfare_inequality": atkinson,
    "dalenius_hodges_cum_root_f_strata": dalenius,
    "huntington_hill_equal_proportions": huntington,
    "fisher_jenks_optimal_breaks": jenks,
    "gabaix_ibragimov_rank_size_tail": gabaix,
    "yang_zhang_drift_independent_volatility": yang_zhang,
    "lo_modified_rescaled_range": lo_rs,
    "roll_effective_spread_autocovariance": roll,
    "serrano_disparity_filter_backbone": disparity,
    "barrat_weighted_clustering": barrat,
    "tidal_diurnal_harmonic_analysis": tidal,
}


def oracle(method, rows):
    return METHODS[method](rows)
