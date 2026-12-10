"""Independent oracle for pack p02_geometry, written from spec.json only."""

import math
from fractions import Fraction
from itertools import combinations

import numpy as np

COLS = ["sepal_length", "sepal_width", "petal_length", "petal_width"]
SPECIES = ["setosa", "versicolor", "virginica"]


def _tenths(rows):
    return np.array([[int(round(10 * float(r[c]))) for c in COLS] for r in rows], dtype=np.int64)


def _species_index(rows):
    out = []
    for name in SPECIES:
        idx = [i for i, r in enumerate(rows) if r["species"] in (name, "Iris-" + name)]
        out.append((name, idx))
    return out


def _distinct(array):
    return np.unique(array, axis=0)


def _sqdist(a):
    return ((a[:, None, :] - a[None, :, :]) ** 2).sum(axis=2)


def _cross(o, a, b):
    return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])


def _corners(points):
    pts = sorted(set(points))
    if len(pts) <= 2:
        return pts

    def chain(seq):
        out = []
        for p in seq:
            while len(out) > 1 and _cross(out[-2], out[-1], p) <= 0:
                out.pop()
            out.append(p)
        return out[:-1]

    return chain(pts) + chain(pts[::-1])


def _on_segment(p, a, b):
    return (_cross(a, b, p) == 0 and min(a[0], b[0]) <= p[0] <= max(a[0], b[0])
            and min(a[1], b[1]) <= p[1] <= max(a[1], b[1]))


def _onion(rows, X):
    allp = [(int(a), int(b)) for a, b in X[:, [0, 1]]]
    remaining = set(allp)
    out = []
    while remaining:
        h = _corners(remaining)
        edges = list(zip(h, h[1:] + h[:1]))
        boundary = {p for p in remaining if any(_on_segment(p, a, b) for a, b in edges)}
        twice = sum(a[0] * b[1] - a[1] * b[0] for a, b in edges) if len(h) > 2 else 0
        out.append({"layer": len(out) + 1, "distinct_points": len(boundary),
                    "observations": sum(p in boundary for p in allp),
                    "hull_area": abs(twice) / 200.0})
        remaining -= boundary
    return out


def _gabriel(rows, X):
    P = _distinct(X[:, [2, 3]])
    n = len(P)
    degree = [0] * n
    lengths = []
    for i, j in combinations(range(n), 2):
        dot = ((P[i] - P) * (P[j] - P)).sum(axis=1)
        dot[[i, j]] = 1
        if (dot > 0).all():
            degree[i] += 1
            degree[j] += 1
            lengths.append(math.hypot(*(P[i] - P[j]).tolist()) / 10)
    return [{"vertices": n, "edges": len(lengths), "total_length": math.fsum(lengths),
             "max_degree": max(degree), "leaves": degree.count(1)}]


def _rng(rows, X):
    P = _distinct(X[:, [0, 2]])
    D = _sqdist(P)
    n = len(P)
    A = np.zeros((n, n), dtype=np.int64)
    lengths = []
    for i, j in combinations(range(n), 2):
        if not (np.maximum(D[i], D[j]) < D[i, j]).any():
            A[i, j] = A[j, i] = 1
            lengths.append(math.sqrt(int(D[i, j])) / 10)
    return [{"vertices": n, "edges": len(lengths), "total_length": math.fsum(lengths),
             "triangles": int(np.trace(A @ A @ A)) // 6,
             "mean_degree": 2 * len(lengths) / n}]


def _tukey(rows, X):
    P = X[:, [0, 1]]
    depth = []
    for p in P:
        V = P - p
        V = V[(V != 0).any(axis=1)]
        zero = len(P) - len(V)
        best = len(V)
        for v in V:
            for n in ((-v[1], v[0]), (v[1], -v[0])):
                s = V[:, 0] * n[0] + V[:, 1] * n[1]
                for t in ((-n[1], n[0]), (n[1], -n[0])):
                    side = V[:, 0] * t[0] + V[:, 1] * t[1]
                    best = min(best, int(((s > 0) | ((s == 0) & (side > 0))).sum()))
        depth.append(zero + best)
    depth = np.array(depth)
    deep = depth == depth.max()
    return [{"max_depth": int(depth.max()), "deepest_observations": int(deep.sum()),
             "deepest_mean_sepal_length": float(P[deep, 0].mean() / 10),
             "deepest_mean_sepal_width": float(P[deep, 1].mean() / 10),
             "depth_one_observations": int((depth == 1).sum()),
             "mean_depth": float(depth.mean())}]


def _liu(rows, X):
    out = []
    n = len(X)
    for name, idx in _species_index(rows):
        m = len(idx)
        # Scale by the species size so that the centroid is the integer origin.
        Q = m * X[:, [0, 1]] - X[idx][:, [0, 1]].sum(axis=0)
        x, y = Q[:, 0], Q[:, 1]
        C = np.outer(x, y) - np.outer(y, x)
        count = 0
        for i in range(n - 2):
            j, k = np.triu_indices(n - i - 1, 1)
            j = j + i + 1
            k = k + i + 1
            d1, d2, d3 = C[i, j], C[j, k], C[k, i]
            area = d1 + d2 + d3
            same = ((d1 >= 0) & (d2 >= 0) & (d3 >= 0)) | ((d1 <= 0) & (d2 <= 0) & (d3 <= 0))
            count += int((same & (area != 0)).sum())
            flat = (d1 == 0) & (d2 == 0) & (d3 == 0)
            for axis in (x, y):
                flat &= np.minimum(np.minimum(axis[j], axis[k]), axis[i]) <= 0
                flat &= np.maximum(np.maximum(axis[j], axis[k]), axis[i]) >= 0
            count += int(flat.sum())
        out.append({"species": name, "containing_triples": count,
                    "depth": count / math.comb(n, 3)})
    return out


def _spatial_depth(rows, X):
    F = np.array([[float(r[c]) for c in COLS] for r in rows])
    out = []
    for name, idx in _species_index(rows):
        P = F[idx]
        V = P[:, None, :] - P[None, :, :]
        norm = np.linalg.norm(V, axis=2)
        U = np.divide(V, norm[..., None], out=np.zeros_like(V), where=norm[..., None] > 0)
        d = 1 - np.linalg.norm(U.sum(axis=1) / len(idx), axis=1)
        first = int(np.flatnonzero(d >= d.max() - 1e-12)[0])
        out.append({"species": name, "deepest_row": int(idx[first]), "max_depth": float(d.max()),
                    "min_depth": float(d.min()), "mean_depth": float(d.mean())})
    return out


def _median(rows, X):
    F = np.array([[float(r[c]) for c in COLS] for r in rows])
    out = []
    for name, idx in _species_index(rows):
        P = F[idx]

        def total(z, P=P):
            return float(np.linalg.norm(P - z, axis=1).sum())

        best = None
        for p in P:
            V = P - p
            r = np.linalg.norm(V, axis=1)
            pull = (V[r > 0] / r[r > 0, None]).sum(axis=0)
            if np.linalg.norm(pull) <= (r == 0).sum():
                best = p.copy()
                break
        if best is None:
            z = P.mean(axis=0) + 1e-7
            for _ in range(500):
                V = z - P
                r = np.linalg.norm(V, axis=1)
                U = V / r[:, None]
                grad = U.sum(axis=0)
                hess = np.eye(4) * (1 / r).sum() - (U / r[:, None]).T @ U
                step = np.linalg.solve(hess, grad)
                scale = 1.0
                while total(z - scale * step) > total(z) + 1e-12 and scale > 1e-8:
                    scale /= 2
                z = z - scale * step
                if np.abs(scale * step).max() < 1e-13:
                    break
            best = z
        row = {"species": name}
        row.update({c: float(v) for c, v in zip(COLS, best)})
        row["total_distance"] = total(best)
        out.append(row)
    return out


def _circle(rows, X):
    out = []
    for name, idx in _species_index(rows):
        obs = [(int(a), int(b)) for a, b in X[idx][:, [2, 3]]]
        pts = sorted(set(obs))
        candidates = []
        if len(pts) == 1:
            candidates.append((Fraction(pts[0][0]), Fraction(pts[0][1]), Fraction(0)))
        for a, b in combinations(pts, 2):
            cx, cy = Fraction(a[0] + b[0], 2), Fraction(a[1] + b[1], 2)
            candidates.append((cx, cy, (a[0] - cx) ** 2 + (a[1] - cy) ** 2))
        for a, b, c in combinations(pts, 3):
            d = 2 * _cross(a, b, c)
            if d == 0:
                continue
            bx, by, qx, qy = b[0] - a[0], b[1] - a[1], c[0] - a[0], c[1] - a[1]
            ux = Fraction(qy * (bx * bx + by * by) - by * (qx * qx + qy * qy), d)
            uy = Fraction(bx * (qx * qx + qy * qy) - qx * (bx * bx + by * by), d)
            candidates.append((a[0] + ux, a[1] + uy, ux * ux + uy * uy))
        candidates.sort(key=lambda t: t[2])
        for cx, cy, r2 in candidates:
            if all((p[0] - cx) ** 2 + (p[1] - cy) ** 2 <= r2 for p in pts):
                break
        out.append({"species": name, "center_petal_length": float(cx) / 10,
                    "center_petal_width": float(cy) / 10, "radius": math.sqrt(r2) / 10,
                    "boundary_observations": sum((p[0] - cx) ** 2 + (p[1] - cy) ** 2 == r2
                                                 for p in obs)})
    return out


def _rectangle(rows, X):
    out = []
    for name, idx in _species_index(rows):
        h = _corners([(int(a), int(b)) for a, b in X[idx][:, [0, 1]]])
        options = []
        for a, b in zip(h, h[1:] + h[:1]):
            ex, ey = b[0] - a[0], b[1] - a[1]
            e2 = ex * ex + ey * ey
            along = [p[0] * ex + p[1] * ey for p in h]
            across = [-p[0] * ey + p[1] * ex for p in h]
            u, v = max(along) - min(along), max(across) - min(across)
            options.append((Fraction(u * v, e2), Fraction(max(u, v) ** 2, e2),
                            Fraction(min(u, v) ** 2, e2)))
        area, long2, short2 = min(options)
        out.append({"species": name, "area": float(area) / 100,
                    "long_side": math.sqrt(long2) / 10, "short_side": math.sqrt(short2) / 10,
                    "hull_vertices": len(h)})
    return out


def _rips(rows, X):
    from scipy.cluster.hierarchy import linkage

    P = _distinct(X)
    heights = np.sort(linkage(P.astype(float), method="single")[:, 2])[::-1] / 10
    p = heights / heights.sum()
    return [{"finite_bars": len(heights), "total_persistence": float(heights.sum()),
             "longest_bar": float(heights[0]), "second_longest_bar": float(heights[1]),
             "persistent_entropy": float(-(p * np.log(p)).sum())}]


def _superlevel(rows, X):
    counts = {}
    for L, W in X[:, [0, 1]]:
        key = (int(L - 43) // 3, int(W - 20) // 3)
        counts[key] = counts.get(key, 0) + 1
    parent, birth, bars = {}, {}, []

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    for key in sorted(counts, key=lambda k: (-counts[k], k)):
        level = counts[key]
        parent[key] = key
        birth[key] = level
        for di in (-1, 0, 1):
            for dj in (-1, 0, 1):
                other = (key[0] + di, key[1] + dj)
                if other == key or other not in parent:
                    continue
                a, b = find(key), find(other)
                if a == b:
                    continue
                if birth[a] < birth[b]:
                    a, b = b, a
                parent[b] = a
                if birth[b] > level:
                    bars.append((birth[b], level))
    bars += [(birth[r], 0) for r in {find(k) for k in counts}]
    bars.sort(key=lambda t: (-(t[0] - t[1]), -t[0]))
    return [{"birth": b, "death": d, "persistence": b - d} for b, d in bars if b > d]


def _mapper(rows, X):
    import networkx as nx

    f = X[:, 2]
    lo, span = int(f.min()), int(f.max() - f.min())
    D = _sqdist(X)
    nodes = []
    for k in range(8):
        members = [i for i in range(len(X))
                   if (4 * k - 1) * span <= 32 * (int(f[i]) - lo) <= (4 * k + 5) * span]
        g = nx.Graph()
        g.add_nodes_from(members)
        g.add_edges_from((i, j) for i, j in combinations(members, 2) if D[i, j] <= 25)
        nodes += [set(c) for c in nx.connected_components(g)]
    m = nx.Graph()
    m.add_nodes_from(range(len(nodes)))
    m.add_edges_from((i, j) for i, j in combinations(range(len(nodes)), 2) if nodes[i] & nodes[j])
    c = nx.number_connected_components(m)
    return [{"nodes": len(nodes), "edges": m.number_of_edges(), "connected_components": c,
             "cycle_rank": m.number_of_edges() - len(nodes) + c,
             "largest_node_size": max(len(s) for s in nodes)}]


def _kl(rows, X):
    from scipy.special import digamma

    P = _distinct(X)
    n = len(P)
    r = np.sqrt(np.sort(_sqdist(P), axis=1)[:, 3]) / 10
    mean_log = float(np.log(r).mean())
    h = digamma(n) - digamma(3) + math.log(math.pi ** 2 / 2) + 4 * mean_log
    return [{"points": n, "entropy_nats": float(h), "mean_log_radius": mean_log}]


def _ksg(rows, X):
    from scipy.special import digamma

    n = len(X)
    dx = np.abs(X[:, 2][:, None] - X[:, 2][None, :])
    dy = np.abs(X[:, 3][:, None] - X[:, 3][None, :])
    big = np.maximum(dx, dy)
    eps = np.array([np.sort(np.delete(big[i], i))[4] for i in range(n)])
    # The row itself counts only when the radius is positive; remove it.
    nx_ = (dx < eps[:, None]).sum(axis=1) - (eps > 0)
    ny_ = (dy < eps[:, None]).sum(axis=1) - (eps > 0)
    mi = digamma(5) + digamma(n) - np.mean(digamma(nx_ + 1) + digamma(ny_ + 1))
    return [{"mutual_information_nats": float(mi), "mean_n_x": float(nx_.mean()),
             "mean_n_y": float(ny_.mean()), "zero_radius_rows": int((eps == 0).sum())}]


def _correlation(rows, X):
    from scipy.spatial.distance import pdist
    from scipy.stats import linregress

    d2 = np.rint(pdist(X.astype(float), "sqeuclidean")).astype(np.int64)
    radii = [3, 4, 6, 8, 12]
    pairs = [int((d2 <= r * r).sum()) for r in radii]
    c = [p / len(d2) for p in pairs]
    slope = float(linregress(np.log([r / 10 for r in radii]), np.log(c)).slope)
    return [{"radius": r / 10, "pairs": p, "correlation_sum": v, "correlation_dimension": slope}
            for r, p, v in zip(radii, pairs, c)]


def _ripley(rows, X):
    P = X[:, [0, 1]]
    n = len(P)
    low, high = P.min(axis=0), P.max(axis=0)
    area = float(np.prod(high - low)) / 100
    border = np.minimum(P - low, high - P).min(axis=1)
    D = _sqdist(P)
    out = []
    for r in (2, 3, 5):
        eligible = border >= r
        pairs = int((D[eligible] <= r * r).sum() - eligible.sum())
        k = area / n * pairs / int(eligible.sum())
        out.append({"radius": r / 10, "eligible_points": int(eligible.sum()),
                    "neighbor_pairs": pairs, "k_value": k,
                    "l_minus_r": math.sqrt(k / math.pi) - r / 10})
    return out


def _trust(rows, X):
    n, k = len(X), 10

    def ranking(D):
        order, rank = [], np.zeros((n, n), dtype=int)
        for i in range(n):
            seq = sorted((j for j in range(n) if j != i), key=lambda j: (D[i, j], j))
            order.append(set(seq[:k]))
            rank[i, seq] = np.arange(1, n)
        return order, rank

    high, rank_high = ranking(_sqdist(X))
    low, rank_low = ranking(_sqdist(X[:, [2, 3]]))
    factor = 2 / (n * k * (2 * n - 3 * k - 1))
    t = 1 - factor * sum(int(rank_high[i, j]) - k for i in range(n) for j in low[i] - high[i])
    c = 1 - factor * sum(int(rank_low[i, j]) - k for i in range(n) for j in high[i] - low[i])
    overlap = float(np.mean([len(low[i] & high[i]) / k for i in range(n)]))
    return [{"trustworthiness": float(t), "continuity": float(c),
             "mean_neighbor_overlap": overlap}]


def _levina(rows, X):
    P = _distinct(X)
    T = np.sqrt(np.sort(_sqdist(P), axis=1)[:, 1:11])
    inverse = np.log(T[:, 9:10] / T[:, :9]).sum(axis=1) / 9
    m = 1 / inverse
    return [{"points": len(P), "dimension_mean": float(m.mean()),
             "dimension_inverse_average": float(1 / inverse.mean()),
             "minimum_local": float(m.min()), "maximum_local": float(m.max())}]


def _chow_liu(rows, X):
    import networkx as nx
    from sklearn.metrics import mutual_info_score

    names = COLS + ["species"]
    variables = []
    for j in range(4):
        v = X[:, j]
        lo, span = v.min(), v.max() - v.min()
        variables.append([int(min(2, 3 * (x - lo) // span)) for x in v])
    variables.append([r["species"] for r in rows])
    g = nx.Graph()
    for a, b in combinations(range(5), 2):
        g.add_edge(a, b, weight=float(mutual_info_score(variables[a], variables[b])))
    tree = nx.maximum_spanning_tree(g)
    edges = sorted((tuple(sorted((a, b))) for a, b in tree.edges()),
                   key=lambda e: (-g[e[0]][e[1]]["weight"], e))
    return [{"node_a": names[a], "node_b": names[b], "mutual_information": g[a][b]["weight"]}
            for a, b in edges]


def _oja(rows, X):
    out = []
    for name, idx in _species_index(rows):
        P = X[idx][:, [2, 0]]
        i, j = np.triu_indices(len(P), 1)
        totals = []
        for p in P:
            V = P - p
            totals.append(int(np.abs(V[i, 0] * V[j, 1] - V[i, 1] * V[j, 0]).sum()))
        best = totals.index(min(totals))
        out.append({"species": name, "median_row": int(idx[best]),
                    "petal_length": float(P[best, 0]) / 10,
                    "sepal_length": float(P[best, 1]) / 10, "objective": totals[best] / 200})
    return out


def _band(rows, X):
    out = []
    for name, idx in _species_index(rows):
        P = X[idx]
        m = len(P)
        # Count pairs not covering each value: both strictly below or both strictly above.
        below = (P[None, :, :] < P[:, None, :]).sum(axis=1)
        above = (P[None, :, :] > P[:, None, :]).sum(axis=1)
        pairs = math.comb(m, 2)
        score = (pairs - below * (below - 1) // 2 - above * (above - 1) // 2).sum(axis=1)
        depth = score / (4 * pairs)
        best = int(np.argmax(score))
        out.append({"species": name, "deepest_row": int(idx[best]),
                    "max_depth": float(depth.max()), "min_depth": float(depth.min())})
    return out


def _stahel(rows, X):
    P = np.array([[float(r["petal_length"]), float(r["petal_width"])] for r in rows])
    angles = np.deg2rad(np.arange(180))
    Z = P @ np.vstack([np.cos(angles), np.sin(angles)])
    med = np.median(Z, axis=0)
    mad = np.median(np.abs(Z - med), axis=0)
    keep = mad >= 1e-9
    o = (np.abs(Z - med)[:, keep] / mad[keep]).max(axis=1)
    left = list(range(len(P)))
    out = []
    for _ in range(5):
        top = max(o[i] for i in left)
        pick = min(i for i in left if o[i] >= top - 1e-9)
        left.remove(pick)
        out.append({"row": pick, "outlyingness": float(o[pick]),
                    "projection_depth": float(1 / (1 + o[pick]))})
    return out


METHODS = {
    "convex_layer_onion_peeling": _onion,
    "gabriel_proximity_graph": _gabriel,
    "relative_neighborhood_graph": _rng,
    "tukey_halfspace_depth_median": _tukey,
    "liu_simplicial_depth_of_species_centroids": _liu,
    "spatial_depth_deepest_flower": _spatial_depth,
    "weiszfeld_spatial_median": _median,
    "smallest_enclosing_circle": _circle,
    "minimum_area_bounding_rectangle": _rectangle,
    "vietoris_rips_zeroth_persistence_entropy": _rips,
    "superlevel_density_peak_persistence": _superlevel,
    "mapper_graph_of_flower_shape": _mapper,
    "kozachenko_leonenko_differential_entropy": _kl,
    "kraskov_mutual_information": _ksg,
    "grassberger_procaccia_correlation_dimension": _correlation,
    "ripley_k_border_corrected": _ripley,
    "trustworthiness_continuity_of_petal_projection": _trust,
    "levina_bickel_intrinsic_dimension": _levina,
    "chow_liu_dependence_tree": _chow_liu,
    "oja_simplex_volume_median": _oja,
    "modified_band_depth_flower_profiles": _band,
    "stahel_donoho_projection_outlyingness": _stahel,
}


def oracle(method, rows):
    return METHODS[method](rows, _tenths(rows))
