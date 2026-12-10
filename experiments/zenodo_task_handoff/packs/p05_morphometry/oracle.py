"""Independent oracle for pack p05_morphometry, written from spec.json only."""

import math
from fractions import Fraction

import numpy as np
from scipy import linalg, optimize, stats
from scipy.sparse.csgraph import minimum_spanning_tree
from scipy.spatial import ConvexHull
from scipy.spatial.distance import pdist, squareform

SPECIES = ["Adelie", "Chinstrap", "Gentoo"]
PAIRS = [("Adelie", "Chinstrap"), ("Adelie", "Gentoo"), ("Chinstrap", "Gentoo")]
BL, BD, FL, BM = "bill_length_mm", "bill_depth_mm", "flipper_length_mm", "body_mass_g"
FOUR = [BL, BD, FL, BM]


def _keep(rows, cols):
    return [r for r in rows if all(r[c] != "NA" for c in cols)]


def _mat(rows, species, cols):
    return np.array([[float(r[c]) for c in cols] for r in rows if r["species"] == species])


def _logs(X, cube_root_mass=False):
    L = np.log(X)
    if cube_root_mass:
        L[:, 3] /= 3.0
    return L


def _pair(a, b, **kw):
    return {"species_a": a, "species_b": b, **kw}


def _sma(rows):
    out = []
    data = _keep(rows, [FL, BM])
    for s in SPECIES:
        X = np.log10(_mat(data, s, [FL, BM]))
        x, y = X[:, 0], X[:, 1]
        n = len(x)
        r = float(stats.pearsonr(x, y)[0])
        slope = math.copysign(1.0, r) * float(np.std(y, ddof=1) / np.std(x, ddof=1))
        B = 3.9 * (1 - r * r) / (n - 2)
        out.append({
            "species": s, "n": n, "slope": slope,
            "intercept": float(y.mean() - slope * x.mean()),
            "slope_lower": slope * (math.sqrt(B + 1) - math.sqrt(B)),
            "slope_upper": slope * (math.sqrt(B + 1) + math.sqrt(B)),
        })
    return out


def _common_slope(rows):
    data = _keep(rows, [FL, BM])
    groups = []
    for s in SPECIES:
        X = np.log10(_mat(data, s, [FL, BM]))
        C = np.cov(X.T)
        groups.append((len(X), C[0, 0], C[1, 1], C[0, 1]))

    def deriv(b):
        total = 0.0
        for n, sxx, syy, sxy in groups:
            a = syy + b * b * sxx
            D = a * a - 4 * b * b * sxy * sxy
            total -= (n - 2.5) * (2 / b - (4 * b * sxx * a - 8 * b * sxy * sxy) / D)
        return total

    def value(b):
        total = 0.0
        for n, sxx, syy, sxy in groups:
            a = syy + b * b * sxx
            D = a * a - 4 * b * b * sxy * sxy
            one_minus = 4 * b * b * (sxx * syy - sxy * sxy) / D
            total -= (n - 2.5) * math.log(one_minus)
        return total

    sl = [math.sqrt(g[2] / g[1]) for g in groups]
    b = float(optimize.brentq(deriv, min(sl), max(sl), xtol=1e-15, rtol=8.9e-16, maxiter=500))
    return [{"common_slope": b, "lr_statistic": float(value(b)),
             "degrees_of_freedom": len(groups) - 1}]


def _mosimann(rows):
    data = _keep(rows, FOUR)
    out = []
    for s in SPECIES:
        X = _mat(data, s, FOUR)
        X[:, 3] = np.cbrt(X[:, 3])
        size = stats.gmean(X, axis=1)
        sh = np.log(X / size[:, None]).mean(axis=0)
        out.append({"species": s, "n": len(X), "mean_size": float(size.mean()),
                    "shape_bill_length": float(sh[0]), "shape_bill_depth": float(sh[1]),
                    "shape_flipper": float(sh[2]), "shape_mass": float(sh[3])})
    return out


def _burnaby(rows):
    data = _keep(rows, FOUR)
    L = {s: np.log(_mat(data, s, FOUR)) for s in SPECIES}
    N = sum(len(v) for v in L.values())
    W = sum((v - v.mean(0)).T @ (v - v.mean(0)) for v in L.values()) / (N - 3)
    v = linalg.eigh(W)[1][:, -1]
    P = np.eye(4) - np.outer(v, v)
    c = {s: (L[s] @ P).mean(0) for s in SPECIES}
    return [_pair(a, b, distance=float(np.linalg.norm(c[a] - c[b]))) for a, b in PAIRS]


def _jolicoeur(rows):
    data = _keep(rows, FOUR)
    out = []
    for s in SPECIES:
        L = _logs(_mat(data, s, FOUR), True)
        v = linalg.eigh(np.cov(L.T))[1][:, -1]
        if v.sum() < 0:
            v = -v
        iso = np.ones(4) / 2
        cos = float(v @ iso)
        sin = float(np.linalg.norm(v - cos * iso))
        out.append({"species": s, "coef_bill_length": float(2 * v[0]),
                    "coef_bill_depth": float(2 * v[1]), "coef_flipper": float(2 * v[2]),
                    "coef_mass": float(2 * v[3]),
                    "isometry_angle_deg": math.degrees(math.atan2(sin, cos))})
    return out


def _smi(rows):
    data = _keep(rows, [FL, BM, "sex"])
    out = []
    for s in SPECIES:
        sub = [r for r in data if r["species"] == s]
        L = np.array([float(r[FL]) for r in sub])
        M = np.array([float(r[BM]) for r in sub])
        sex = np.array([r["sex"].lower() for r in sub])
        b = float(np.std(np.log(M), ddof=1) / np.std(np.log(L), ddof=1))
        idx = M * (L.mean() / L) ** b
        for g in ["female", "male"]:
            out.append({"species": s, "sex": g, "exponent": b,
                        "mean_smi": float(idx[sex == g].mean())})
    return out


def _sdi(rows):
    data = _keep(rows, FOUR + ["sex"])
    out = []
    for s in SPECIES:
        F = _mat([r for r in data if r["sex"].lower() == "female"], s, FOUR).mean(0)
        M = _mat([r for r in data if r["sex"].lower() == "male"], s, FOUR).mean(0)
        row = {"species": s}
        for k, f, m in zip(["sdi_bill_length", "sdi_bill_depth", "sdi_flipper", "sdi_mass"], F, M):
            row[k] = float(f / m - 1) if f >= m else float(-(m / f - 1))
        out.append(row)
    return out


def _overlap_normals(rows):
    data = _keep(rows, ["sex", BM])
    out = []
    for s in SPECIES:
        d = []
        for g in ["female", "male"]:
            x = _mat([r for r in data if r["sex"].lower() == g], s, [BM])[:, 0]
            d.append(stats.norm(float(x.mean()), float(x.std(ddof=1))))
        (m1, s1), (m2, s2) = [(q.mean(), q.std()) for q in d]
        coeffs = [1 / (2 * s2**2) - 1 / (2 * s1**2),
                  m1 / s1**2 - m2 / s2**2,
                  m2**2 / (2 * s2**2) - m1**2 / (2 * s1**2) + math.log(s2 / s1)]
        roots = sorted(float(z.real) for z in np.roots(coeffs) if abs(z.imag) < 1e-9)
        edges = [-math.inf] + roots + [math.inf]
        total = 0.0
        for i, (lo, hi) in enumerate(zip(edges[:-1], edges[1:])):
            if math.isinf(lo) and math.isinf(hi):
                mid = (m1 + m2) / 2
            elif math.isinf(lo):
                mid = hi - min(s1, s2)
            elif math.isinf(hi):
                mid = lo + min(s1, s2)
            else:
                mid = (lo + hi) / 2
            q = d[0] if d[0].logpdf(mid) <= d[1].logpdf(mid) else d[1]
            if lo >= q.mean():
                total += q.sf(lo) - q.sf(hi)
            else:
                total += q.cdf(hi) - q.cdf(lo)
        out.append({"species": s, "overlap": float(total), "dimorphism": float(1 - total)})
    return out


def _class_table(rows, col, width):
    data = _keep(rows, [col])
    cls = [int(math.floor(float(r[col]) / width)) for r in data]
    levels = sorted(set(cls))
    T = np.zeros((3, len(levels)), dtype=int)
    for r, c in zip(data, cls):
        T[SPECIES.index(r["species"]), levels.index(c)] += 1
    return T


def _smith(rows):
    T = _class_table(rows, BM, 500)
    a = T.sum(0) / T.sum()
    return [{"species": s, "ft": float(np.sqrt(T[i] / T[i].sum() * a).sum()),
             "classes_used": int((T[i] > 0).sum())} for i, s in enumerate(SPECIES)]


def _pianka(rows):
    T = _class_table(rows, BM, 500)
    P = T / T.sum(1, keepdims=True)
    U = P / np.linalg.norm(P, axis=1, keepdims=True)
    G = U @ U.T
    return [_pair(a, b, overlap=float(G[SPECIES.index(a), SPECIES.index(b)])) for a, b in PAIRS]


def _schoener(rows):
    data = _keep(rows, [BD])
    grid = np.array([11 + 13 * k / 200 for k in range(201)])
    z = {}
    for s in SPECIES:
        x = _mat(data, s, [BD])[:, 0]
        v = stats.gaussian_kde(x, bw_method=1.06 * len(x) ** (-0.2))(grid)
        z[s] = v / v.sum()
    return [_pair(a, b, schoener_d=float(1 - 0.5 * np.abs(z[a] - z[b]).sum())) for a, b in PAIRS]


def _hurlbert(rows):
    data = _keep(rows, [FL])
    out = []
    for s in SPECIES:
        x = _mat(data, s, [FL])[:, 0]
        _, counts = np.unique(x, return_counts=True)
        N = len(x)
        den = math.comb(N, 50)
        E = sum(1 - Fraction(math.comb(N - int(c), 50), den) if den else 0 for c in counts)
        out.append({"species": s, "n": N, "observed_morphotypes": int(len(counts)),
                    "expected_at_50": float(E)})
    return out


def _mao_tau(rows):
    T = _class_table(rows, FL, 3)
    H = T.shape[1]
    Y = [int(v) for v in (T > 0).sum(1) if v > 0]
    out = []
    for h in [1, 2, 4, 8]:
        tau = len(Y) - sum(Fraction(math.comb(H - y, h), math.comb(H, h)) for y in Y)
        out.append({"h": h, "total_units": int(H), "expected_species": float(tau)})
    return out


def _jost(rows):
    islands = sorted({r["island"] for r in rows})
    species = sorted({r["species"] for r in rows})
    T = np.array([[sum(r["island"] == j and r["species"] == i for r in rows)
                   for i in species] for j in islands], dtype=float)
    P = T / T.sum(1, keepdims=True)
    pbar = P.mean(0)
    out = []
    for q in [0, 1, 2]:
        if q == 1:
            alpha = math.exp(np.mean([stats.entropy(p) for p in P]))
            gamma = math.exp(stats.entropy(pbar))
        else:
            alpha = float(np.mean([(p[p > 0] ** q).sum() for p in P])) ** (1 / (1 - q))
            gamma = float((pbar[pbar > 0] ** q).sum()) ** (1 / (1 - q))
        out.append({"q": q, "alpha": float(alpha), "gamma": float(gamma),
                    "beta": float(gamma / alpha)})
    return out


def _cscore(rows):
    M = (_class_table(rows, BM, 250) > 0).astype(int)
    G = M @ M.T
    out = []
    for a, b in PAIRS:
        i, j = SPECIES.index(a), SPECIES.index(b)
        S, Ri, Rj = int(G[i, j]), int(G[i, i]), int(G[j, j])
        C = (Ri - S) * (Rj - S)
        out.append(_pair(a, b, shared_sites=S, checkerboard_units=C,
                         standardized_units=C / (Ri * Rj)))
    return out


def _integration(rows):
    data = _keep(rows, FOUR)
    out = []
    for s in SPECIES:
        X = _mat(data, s, FOUR)
        R = np.corrcoef(X.T)
        V = float(((linalg.eigvalsh(R) - 1) ** 2).sum() / 4)
        Vc = V - 3 / len(X)
        out.append({"species": s, "n": len(X), "eigenvalue_variance": V,
                    "corrected_variance": Vc, "relative_integration": Vc / 3})
    return out


def _rv(rows):
    data = _keep(rows, FOUR)
    out = []
    for s in SPECIES:
        S = np.cov(_mat(data, s, FOUR).T)
        A, B, C = S[:2, :2], S[2:, 2:], S[:2, 2:]
        out.append({"species": s, "rv": float((C**2).sum() / math.sqrt((A**2).sum() * (B**2).sum()))})
    return out


def _krzanowski(rows):
    data = _keep(rows, FOUR)
    A = {}
    for s in SPECIES:
        L = np.log(_mat(data, s, FOUR))
        A[s] = np.linalg.svd(L - L.mean(0), full_matrices=False)[2][:2].T
    out = []
    for a, b in PAIRS:
        sv = np.linalg.svd(A[a].T @ A[b], compute_uv=False)
        out.append(_pair(a, b, similarity=float((sv**2).sum()),
                         cos2_first=float(sv[0] ** 2), cos2_second=float(sv[1] ** 2)))
    return out


def _evolvability(rows):
    data = _keep(rows, FOUR)
    out = []
    for s in SPECIES:
        X = _mat(data, s, FOUR)
        P = np.cov((X / X.mean(0)).T)
        c = 1 / np.diag(np.linalg.inv(P))
        out.append({"species": s, "mean_evolvability": float(np.trace(P) / 4),
                    "mean_conditional_evolvability": float(c.mean()),
                    "mean_autonomy": float((c / np.diag(P)).mean())})
    return out


def _cross(o, a, b):
    return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])


def _clip(subject, clipper):
    """Sutherland-Hodgman clipping of convex counter-clockwise polygons."""
    poly = [tuple(p) for p in subject]
    for k in range(len(clipper)):
        a, b = clipper[k], clipper[(k + 1) % len(clipper)]
        new = []
        for i in range(len(poly)):
            p, q = poly[i - 1], poly[i]
            dp, dq = _cross(a, b, p), _cross(a, b, q)
            if (dp >= 0) != (dq >= 0):
                t = dp / (dp - dq)
                new.append((p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1])))
            if dq >= 0:
                new.append(q)
        poly = new
        if not poly:
            break
    return poly


def _area(poly):
    if len(poly) < 3:
        return 0.0
    o = poly[0]
    return abs(sum(_cross(o, poly[i], poly[i + 1]) for i in range(1, len(poly) - 1))) / 2


def _hulls(rows):
    data = _keep(rows, [BL, BD])
    H = {}
    for s in SPECIES:
        X = _mat(data, s, [BL, BD])
        hull = ConvexHull(X)
        H[s] = (X[hull.vertices], float(hull.volume))
    out = []
    for a, b in PAIRS:
        inter = float(_area(_clip(H[a][0], H[b][0])))
        aa, ab = H[a][1], H[b][1]
        out.append(_pair(a, b, area_a=aa, area_b=ab, intersection_area=inter,
                         jaccard=inter / (aa + ab - inter)))
    return out


def _bhattacharyya(rows):
    data = _keep(rows, [BL, FL])
    M = {s: _mat(data, s, [BL, FL]) for s in SPECIES}
    out = []
    for a, b in PAIRS:
        Sa, Sb = np.cov(M[a].T), np.cov(M[b].T)
        S = (Sa + Sb) / 2
        d = M[a].mean(0) - M[b].mean(0)
        ld = [np.linalg.slogdet(Q)[1] for Q in (S, Sa, Sb)]
        dist = float(d @ np.linalg.solve(S, d) / 8 + 0.5 * (ld[0] - 0.5 * (ld[1] + ld[2])))
        out.append(_pair(a, b, bhattacharyya_distance=dist, affinity=math.exp(-dist)))
    return out


def _seac(rows):
    data = _keep(rows, [BL, BD])
    out = []
    for s in SPECIES:
        X = _mat(data, s, [BL, BD])
        n = len(X)
        C = np.cov(X.T)
        l2, l1 = linalg.eigvalsh(C)
        ang = math.degrees(0.5 * math.atan2(2 * C[0, 1], C[0, 0] - C[1, 1]))
        out.append({"species": s, "seac": float(math.pi * math.sqrt(l1 * l2) * (n - 1) / (n - 2)),
                    "eccentricity": float(math.sqrt(1 - l2 / l1)),
                    "major_axis_angle_deg": ang})
    return out


def _feve(rows):
    data = _keep(rows, FOUR + ["sex"])
    X = np.array([[float(r[c]) for c in FOUR] for r in data])
    Z = (X - X.mean(0)) / X.std(0, ddof=1)
    unit = [(r["species"], r["sex"].lower()) for r in data]
    traits = {u: Z[[v == u for v in unit]].mean(0) for u in set(unit)}
    out = []
    for isl in sorted({r["island"] for r in data}):
        here = [u for u, r in zip(unit, data) if r["island"] == isl]
        units = sorted(set(here))
        S = len(units)
        if S < 3:
            continue
        w = [here.count(u) for u in units]
        D = squareform(pdist(np.array([traits[u] for u in units])))
        tree = minimum_spanning_tree(D).tocoo()
        ew = np.array([d / (w[i] + w[j]) for i, j, d in zip(tree.row, tree.col, tree.data)])
        pew = ew / ew.sum()
        ref = 1 / (S - 1)
        out.append({"island": isl, "units": S,
                    "feve": float((np.minimum(pew, ref).sum() - ref) / (1 - ref))})
    return out


def _van_valen(rows):
    data = _keep(rows, FOUR)
    out = []
    for s in SPECIES:
        X = _mat(data, s, FOUR)
        m, S = X.mean(0), np.cov(X.T)
        mm = float(m @ m)
        out.append({"species": s, "van_valen_cv": float(math.sqrt(np.trace(S) / mm)),
                    "albert_zhang_cv": float(math.sqrt(m @ S @ m / mm**2))})
    return out


def _foote(rows):
    data = _keep(rows, FOUR)
    X = np.array([[float(r[c]) for c in FOUR] for r in data])
    Z = (X - X.mean(0)) / X.std(0, ddof=1)
    sq = ((Z - Z.mean(0)) ** 2).sum(1)
    pd = [float(sq[[r["species"] == s for r in data]].sum() / (len(data) - 1)) for s in SPECIES]
    return [{"species": s, "partial_disparity": p, "proportion": p / sum(pd)}
            for s, p in zip(SPECIES, pd)]


METHODS = {
    "standardized_major_axis_allometry": _sma,
    "warton_weber_common_sma_slope": _common_slope,
    "mosimann_log_shape_ratios": _mosimann,
    "burnaby_size_projection_distances": _burnaby,
    "jolicoeur_multivariate_allometry": _jolicoeur,
    "peig_green_scaled_mass_index": _smi,
    "lovich_gibbons_dimorphism_index": _sdi,
    "chakraborty_majumder_sex_overlap": _overlap_normals,
    "smith_ft_niche_breadth": _smith,
    "pianka_niche_overlap": _pianka,
    "schoener_d_kernel_overlap": _schoener,
    "hurlbert_rarefaction_flipper_morphotypes": _hurlbert,
    "mao_tau_sample_rarefaction": _mao_tau,
    "jost_hill_beta_diversity": _jost,
    "stone_roberts_checkerboard_score": _cscore,
    "wagner_cheverud_integration_index": _integration,
    "escoufier_rv_modularity": _rv,
    "krzanowski_subspace_similarity": _krzanowski,
    "hansen_houle_evolvability": _evolvability,
    "convex_hull_morphospace_overlap": _hulls,
    "bhattacharyya_bivariate_niche_affinity": _bhattacharyya,
    "siber_corrected_standard_ellipse": _seac,
    "villeger_functional_evenness": _feve,
    "van_valen_multivariate_variation": _van_valen,
    "foote_partial_disparity": _foote,
}


def oracle(method, rows):
    return METHODS[method](rows)
