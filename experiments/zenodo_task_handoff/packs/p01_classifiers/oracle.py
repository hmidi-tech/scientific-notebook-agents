"""Independent oracle for pack p01_classifiers, written from spec.json only."""

from collections import Counter
from fractions import Fraction
from itertools import combinations
from math import exp, log, log2, sqrt

import numpy as np

F = ["sepal_length", "sepal_width", "petal_length", "petal_width"]
C = ["setosa", "versicolor", "virginica"]


def _data(rows):
    X = np.array([[float(r[f]) for f in F] for r in rows])
    lab = np.array([C.index(r["species"].replace("Iris-", "").lower()) for r in rows])
    return X, lab


def _binary(rows):
    X, lab = _data(rows)
    keep = lab > 0
    return X[keep], np.where(lab[keep] == 2, 1, -1)


def _interleave(lab, classes):
    return [i for group in zip(*[np.flatnonzero(lab == c) for c in classes]) for i in group]


def _binary_order(y):
    return _interleave(y, [-1, 1])


def _mids(values):
    u = np.unique(values)
    return [float((a + b) / 2) for a, b in zip(u[:-1], u[1:])]


def _first_max(v, tol=1e-10):
    top = max(v)
    return next(i for i, x in enumerate(v) if x >= top - tol)


def samme(rows):
    X, lab = _data(rows)
    n = len(lab)
    w = np.full(n, 1 / n)
    votes = np.zeros((n, 3))
    out = []
    onehot = np.eye(3)[lab]
    for rnd in range(1, 6):
        cands = []
        for j in range(4):
            for t in _mids(X[:, j]):
                left = X[:, j] <= t
                lc = _first_max(list(w[left] @ onehot[left]))
                rc = _first_max(list(w[~left] @ onehot[~left]))
                pred = np.where(left, lc, rc)
                cands.append((float(w[pred != lab].sum()), j, t, lc, rc, pred))
        low = min(c[0] for c in cands)
        err, j, t, lc, rc, pred = next(c for c in cands if c[0] <= low + 1e-10)
        alpha = log((1 - err) / err) + log(2)
        w = w * np.where(pred != lab, exp(alpha), 1.0)
        w /= w.sum()
        votes[np.arange(n), pred] += alpha
        ens = np.array([_first_max(list(v)) for v in votes])
        out.append(dict(round=rnd, feature=F[j], threshold=t, left_class=C[lc],
                        right_class=C[rc], weighted_error=err, alpha=alpha,
                        ensemble_training_errors=int((ens != lab).sum())))
    return out


def logitboost(rows):
    X, y = _binary(rows)
    y01 = (y + 1) / 2
    score = np.zeros(len(y))
    p = np.full(len(y), 0.5)
    out = []
    for rnd in range(1, 5):
        w = np.maximum(p * (1 - p), 1e-12)
        z = np.clip((y01 - p) / w, -4, 4)
        cands = []
        for j in range(4):
            for t in _mids(X[:, j]):
                left = X[:, j] <= t
                a = float(np.average(z[left], weights=w[left]))
                b = float(np.average(z[~left], weights=w[~left]))
                fit = np.where(left, a, b)
                cands.append((float(np.sum(w * (z - fit) ** 2)), j, t, a, b, fit))
        low = min(c[0] for c in cands)
        _, j, t, a, b, fit = next(c for c in cands if c[0] <= low + 1e-9)
        score = score + 0.5 * fit
        p = 1 / (1 + np.exp(-2 * score))
        nll = float(np.sum(np.logaddexp(0, -2 * y * score)))
        out.append(dict(round=rnd, feature=F[j], threshold=t, left_value=a, right_value=b,
                        negative_log_likelihood=nll,
                        training_errors=int(((score > 0) != (y > 0)).sum())))
    return out


def pocket(rows):
    X, y = _binary(rows)
    Z = np.column_stack([np.full(len(y), 10), np.rint(10 * X)]).astype(np.int64)
    w = np.zeros(5, np.int64)
    best, best_err, updates = w.copy(), 100, 0
    for _ in range(50):
        for i in _binary_order(y):
            if y[i] * (Z[i] @ w) <= 0:
                w = w + y[i] * Z[i]
                updates += 1
                e = int((y * (Z @ w) <= 0).sum())
                if e < best_err:
                    best, best_err = w.copy(), e
    row = {f"w{k}": int(best[k]) for k in range(5)}
    row.update(pocket_errors=best_err, total_updates=updates,
               final_errors=int((y * (Z @ w) <= 0).sum()))
    return [row]


def passive_aggressive(rows):
    X, y = _binary(rows)
    Z = np.column_stack([np.ones(len(y)), X])
    w = np.zeros(5)
    total, mistakes = 0.0, 0
    for _ in range(3):
        for i in _binary_order(y):
            margin = y[i] * float(w @ Z[i])
            loss = max(0.0, 1 - margin)
            total += loss
            mistakes += int(margin <= 0)
            w = w + min(0.1, loss / float(Z[i] @ Z[i])) * y[i] * Z[i]
    row = {f"w{k}": float(w[k]) for k in range(5)}
    row.update(cumulative_hinge_loss=float(total), online_mistakes=mistakes,
               final_training_errors=int((y * (Z @ w) <= 0).sum()))
    return [row]


def arow(rows):
    X, y = _binary(rows)
    Z = np.column_stack([np.ones(len(y)), X])
    mu, S = np.zeros(5), np.eye(5)
    for _ in range(2):
        for i in _binary_order(y):
            x = Z[i]
            m = mu @ x
            if m * y[i] < 1:
                Sx = S @ x
                beta = 1 / (x @ Sx + 1)
                mu = mu + (1 - y[i] * m) * beta * y[i] * Sx
                S = S - beta * np.outer(Sx, Sx)
    errors = int((y * (Z @ mu) <= 0).sum())
    return [dict(coordinate=k, mean_weight=float(mu[k]), variance=float(S[k, k]),
                 training_errors=errors) for k in range(5)]


def prank(rows):
    X, lab = _data(rows)
    Z = np.rint(10 * X).astype(np.int64)
    rank = lab + 1
    w = np.zeros(4, np.int64)
    b = [0, 0]

    def predict(i):
        s = int(w @ Z[i])
        return next((r for r in (1, 2) if s - b[r - 1] < 0), 3)

    loss = 0
    order = _interleave(lab, [0, 1, 2])
    for _ in range(10):
        for i in order:
            yhat = predict(i)
            loss += abs(yhat - int(rank[i]))
            if yhat != rank[i]:
                s = int(w @ Z[i])
                tau = []
                for r in (1, 2):
                    t = -1 if rank[i] <= r else 1
                    tau.append(t if (s - b[r - 1]) * t <= 0 else 0)
                w = w + sum(tau) * Z[i]
                b = [b[0] - tau[0], b[1] - tau[1]]
    row = {f"w{k + 1}": int(w[k]) for k in range(4)}
    row.update(b1=int(b[0]), b2=int(b[1]), online_rank_loss=int(loss),
               final_absolute_error=sum(abs(predict(i) - int(rank[i])) for i in range(len(lab))))
    return [row]


def lvq1(rows):
    X, lab = _data(rows)
    M = np.array([X[np.flatnonzero(lab == c)[0]] for c in range(3)])
    order = _interleave(lab, [0, 1, 2])
    T = 10 * len(order)
    for t, i in enumerate(order * 10):
        k = int(np.argmin(((M - X[i]) ** 2).sum(1)))
        a = 0.1 * (1 - t / T)
        M[k] += (1 if k == lab[i] else -1) * a * (X[i] - M[k])
    pred = ((X[:, None, :] - M[None]) ** 2).sum(2).argmin(1)
    errors = int((pred != lab).sum())
    return [{"class": C[k], **{f: float(M[k, j]) for j, f in enumerate(F)},
             "training_errors": errors} for k in range(3)]


def shrunken(rows):
    X, lab = _data(rows)
    n = len(lab)
    nk = np.bincount(lab)
    means = np.array([X[lab == k].mean(0) for k in range(3)])
    s = np.sqrt(((X - means[lab]) ** 2).sum(0) / (n - 3))
    sd = s + np.median(s)
    mk = np.sqrt(1 / nk - 1 / n)
    d = (means - X.mean(0)) / (mk[:, None] * sd)
    ds = np.sign(d) * np.maximum(np.abs(d) - 8, 0)
    cent = X.mean(0) + mk[:, None] * sd * ds
    score = (((X[:, None, :] - cent[None]) / sd) ** 2).sum(2) - 2 * np.log(nk / n)
    errors = int((score.argmin(1) != lab).sum())
    return [{"class": C[k], "feature": F[j], "d": float(d[k, j]), "shrunken_d": float(ds[k, j]) + 0.0,
             "shrunken_centroid": float(cent[k, j]), "training_errors": errors}
            for k in range(3) for j in range(4)]


def wilson(rows):
    X, lab = _data(rows)
    Z = np.rint(10 * X).astype(np.int64)
    removed = []
    for i in range(len(lab)):
        near = sorted((int(((Z[i] - Z[j]) ** 2).sum()), j) for j in range(len(lab)) if j != i)[:3]
        votes = [int(lab[j]) for _, j in near]
        top, count = Counter(votes).most_common(1)[0]
        pred = top if count >= 2 else votes[0]
        if pred != lab[i]:
            removed.append((i, pred))
    return [dict(row_number=i + 1, species=C[lab[i]], predicted=C[p],
                 retained_count=len(lab) - len(removed)) for i, p in removed]


def _major(counts):
    return int(np.argmax(counts))


def one_rule(rows):
    X, lab = _data(rows)
    out = []
    for j in range(4):
        values = np.unique(X[:, j])
        groups = [(float(v), np.bincount(lab[X[:, j] == v], minlength=3)) for v in values]
        intervals = []
        i = 0
        while i < len(groups):
            lo = groups[i][0]
            counts = np.zeros(3, int)
            while i < len(groups) and counts.max() < 6:
                counts = counts + groups[i][1]
                hi = groups[i][0]
                i += 1
            if counts.max() >= 6:
                m = _major(counts)
                while i < len(groups) and groups[i][1][m] == groups[i][1].sum():
                    counts = counts + groups[i][1]
                    hi = groups[i][0]
                    i += 1
            intervals.append([lo, hi, counts])
        merged = [intervals[0]]
        for iv in intervals[1:]:
            if _major(iv[2]) == _major(merged[-1][2]):
                merged[-1] = [merged[-1][0], iv[1], merged[-1][2] + iv[2]]
            else:
                merged.append(iv)
        cuts = [(a[1] + b[0]) / 2 for a, b in zip(merged[:-1], merged[1:])]
        out.append(dict(feature=F[j], n_intervals=len(merged),
                        errors=int(sum(iv[2].sum() - iv[2].max() for iv in merged)),
                        first_cut=float(cuts[0]) if cuts else None,
                        last_cut=float(cuts[-1]) if cuts else None, selected=0))
    best = min(range(4), key=lambda k: (out[k]["errors"], k))
    out[best]["selected"] = 1
    return out


def _bins(X):
    T = np.rint(10 * X).astype(np.int64)
    lo, hi = T.min(0), T.max(0)
    return np.minimum(2, (3 * (T - lo)) // (hi - lo))


def prism(rows):
    X, lab = _data(rows)
    B = _bins(X)
    out = []
    for c in range(3):
        E = set(range(len(lab)))
        number = 0
        while any(lab[i] == c for i in E):
            covered = sorted(E)
            conds = []
            while any(lab[i] != c for i in covered) and len(conds) < 4:
                best = None
                used = {j for j, _ in conds}
                for j in range(4):
                    if j in used:
                        continue
                    for v in range(3):
                        match = [i for i in covered if B[i, j] == v]
                        if not match:
                            continue
                        p = sum(int(lab[i] == c) for i in match)
                        key = (Fraction(p, len(match)), p, -j, -v)
                        if best is None or key > best[0]:
                            best = (key, j, v, match)
                _, j, v, covered = best
                conds.append((j, v))
            number += 1
            out.append({"class": C[c], "rule_number": number,
                        "conditions": "&".join(f"{F[j]}={v}" for j, v in conds),
                        "covered": len(covered),
                        "correct": sum(int(lab[i] == c) for i in covered)})
            E -= set(covered)
    return out


def _H(labels):
    p = np.bincount(labels)
    p = p[p > 0] / len(labels)
    return float(-(p * np.log2(p)).sum())


def mdlp(rows):
    X, lab = _data(rows)
    out = []
    for j in range(4):
        found = []

        def recurse(x, y):
            N = len(y)
            cands = [((x <= t).sum() / N * _H(y[x <= t]) + (x > t).sum() / N * _H(y[x > t]), t)
                     for t in _mids(x)]
            if not cands:
                return
            low = min(c[0] for c in cands)
            child, t = next(c for c in cands if c[0] <= low + 1e-12)
            left = x <= t
            y1, y2 = y[left], y[~left]
            k, k1, k2 = (len(set(a.tolist())) for a in (y, y1, y2))
            gain = _H(y) - child
            delta = log2(3 ** k - 2) - (k * _H(y) - k1 * _H(y1) - k2 * _H(y2))
            if gain > (log2(N - 1) + delta) / N:
                found.append((t, float(gain), N))
                recurse(x[left], y1)
                recurse(x[~left], y2)

        recurse(X[:, j], lab)
        out += [dict(feature=F[j], cut=float(t), gain=g, subset_size=int(N))
                for t, g, N in sorted(found)]
    return out


def chimerge(rows):
    from scipy.stats import chi2_contingency

    X, lab = _data(rows)

    def chi(a, b):
        table = np.array([a, b])
        table = table[:, table.sum(0) > 0]
        if table.shape[1] < 2:
            return 0.0
        return float(chi2_contingency(table, correction=False)[0])

    out = []
    for j in range(4):
        iv = [[float(v), float(v), np.bincount(lab[X[:, j] == v], minlength=3)]
              for v in np.unique(X[:, j])]
        while len(iv) > 1:
            stats = [chi(a[2], b[2]) for a, b in zip(iv[:-1], iv[1:])]
            low = min(stats)
            if low > 9.21:
                break
            i = next(k for k, s in enumerate(stats) if s <= low + 1e-9)
            iv[i:i + 2] = [[iv[i][0], iv[i + 1][1], iv[i][2] + iv[i + 1][2]]]
        out += [dict(feature=F[j], lowest_value=a, highest_value=b, setosa=int(c[0]),
                     versicolor=int(c[1]), virginica=int(c[2])) for a, b, c in iv]
    return out


def cart(rows):
    X, lab = _data(rows)
    n = len(lab)

    def gini_mass(idx):
        m = len(idx)
        return m - Fraction(sum(int(c) ** 2 for c in np.bincount(lab[idx])), m)

    def grow(idx):
        node = {"err": len(idx) - int(np.bincount(lab[idx]).max()), "kids": None}
        if len(set(lab[idx].tolist())) == 1:
            return node
        best = None
        for j in range(4):
            for t in _mids(X[idx, j]):
                a, b = idx[X[idx, j] <= t], idx[X[idx, j] > t]
                score = gini_mass(a) + gini_mass(b)
                if best is None or score < best[0]:
                    best = (score, a, b)
        if best is not None:
            node["kids"] = [grow(best[1]), grow(best[2])]
        return node

    def stats(node):
        if node["kids"] is None:
            return 1, node["err"]
        parts = [stats(k) for k in node["kids"]]
        return sum(p[0] for p in parts), sum(p[1] for p in parts)

    def internal(node):
        if node["kids"] is None:
            return []
        leaves, err = stats(node)
        g = Fraction(node["err"] - err, n * (leaves - 1))
        return [(g, node)] + [x for k in node["kids"] for x in internal(k)]

    root = grow(np.arange(n))
    leaves, err = stats(root)
    out = [dict(step=0, alpha=0.0, n_leaves=leaves, training_errors=err)]
    while root["kids"] is not None:
        gs = internal(root)
        low = min(g for g, _ in gs)
        for g, node in gs:
            if g == low:
                node["kids"] = None
        leaves, err = stats(root)
        out.append(dict(step=len(out), alpha=float(low), n_leaves=leaves, training_errors=err))
    return out


def platt(rows):
    from scipy.optimize import root

    X, y = _binary(rows)
    s = X[:, 0]
    npos, nneg = int((y > 0).sum()), int((y < 0).sum())
    t = np.where(y > 0, (npos + 1) / (npos + 2), 1 / (nneg + 2))
    mean = s.mean()
    D = np.column_stack([s - mean, np.ones(len(s))])

    def prob(th):
        return 1 / (1 + np.exp(D @ th))

    def grad(th):
        return D.T @ (t - prob(th))

    def hess(th):
        p = prob(th)
        return (D * (p * (1 - p))[:, None]).T @ D

    th = root(grad, np.zeros(2), jac=hess, tol=1e-14).x
    for _ in range(3):
        th = th - np.linalg.solve(hess(th), grad(th))
    A, B = float(th[0]), float(th[1] - th[0] * mean)
    u = D @ th
    ce = float(np.sum(t * np.logaddexp(0, u) + (1 - t) * np.logaddexp(0, -u)))
    return [dict(A=A, B=B, cross_entropy=ce,
                 probability_at_6=float(1 / (1 + exp(A * 6 + B))), midpoint_score=-B / A)]


def venn_abers(rows):
    from sklearn.isotonic import IsotonicRegression

    X, y = _binary(rows)
    s = X[:, 0]
    lab = (y > 0).astype(float)
    out = []
    for score in (5.5, 5.9, 6.2, 6.5, 7.0):
        p = []
        for v in (0.0, 1.0):
            model = IsotonicRegression(increasing=True, out_of_bounds="clip")
            model.fit(np.append(s, score), np.append(lab, v))
            p.append(float(model.predict([score])[0]))
        out.append(dict(score=score, p0=p[0], p1=p[1],
                        merged_probability=p[1] / (1 - p[0] + p[1])))
    return out


def _entropy(*cols):
    counts = np.array(list(Counter(zip(*[c.tolist() for c in cols])).values()), float)
    p = counts / counts.sum()
    return float(-(p * np.log(p)).sum())


def _mi(a, b):
    return _entropy(a) + _entropy(b) - _entropy(a, b)


def mrmr(rows):
    X, lab = _data(rows)
    B = _bins(X)
    chosen, out = [], []
    while len(chosen) < 4:
        cands = []
        for j in range(4):
            if j in chosen:
                continue
            rel = _mi(B[:, j], lab)
            red = float(np.mean([_mi(B[:, j], B[:, k]) for k in chosen])) if chosen else 0.0
            cands.append((rel - red, j, rel, red))
        top = max(c[0] for c in cands)
        score, j, rel, red = next(c for c in cands if c[0] >= top - 1e-12)
        chosen.append(j)
        out.append(dict(rank=len(chosen), feature=F[j], relevance=rel, redundancy=red, score=score))
    return out


def cfs(rows):
    X, lab = _data(rows)
    B = _bins(X)

    def su(a, b):
        return 2 * _mi(a, b) / (_entropy(a) + _entropy(b))

    found = []
    for k in range(1, 5):
        for sub in combinations(range(4), k):
            rcf = float(np.mean([su(B[:, j], lab) for j in sub]))
            rff = float(np.mean([su(B[:, a], B[:, b]) for a, b in combinations(sub, 2)])) if k > 1 else 0.0
            found.append((k * rcf / sqrt(k + k * (k - 1) * rff), sub, rcf, rff))
    found.sort(key=lambda r: -r[0])
    return [dict(rank=i + 1, subset="+".join(F[j] for j in sub), size=len(sub),
                 mean_class_su=rcf, mean_feature_su=rff, merit=float(m))
            for i, (m, sub, rcf, rff) in enumerate(found[:5])]


def lssvm(rows):
    X, y = _binary(rows)
    n = len(y)
    A = np.zeros((n + 1, n + 1))
    A[0, 1:] = A[1:, 0] = y
    A[1:, 1:] = np.outer(y, y) * (X @ X.T) + np.eye(n)
    sol = np.linalg.solve(A, np.r_[0.0, np.ones(n)])
    b, alpha = sol[0], sol[1:]
    w = X.T @ (alpha * y)
    return [dict(bias=float(b), w1=float(w[0]), w2=float(w[1]), w3=float(w[2]), w4=float(w[3]),
                 min_alpha=float(alpha.min()), max_alpha=float(alpha.max()),
                 training_errors=int(((X @ w + b > 0) != (y > 0)).sum()))]


def hand_till(rows):
    from scipy.special import softmax
    from scipy.stats import mannwhitneyu

    X, lab = _data(rows)
    Z = X[:, :2]
    means = np.array([Z[lab == k].mean(0) for k in range(3)])
    P = softmax(-((Z[:, None, :] - means[None]) ** 2).sum(2) / 0.5, axis=1)

    def auc(i, j):
        a, b = P[lab == i, i], P[lab == j, i]
        return float(mannwhitneyu(a, b, method="asymptotic").statistic / (len(a) * len(b)))

    out = []
    for i, j in combinations(range(3), 2):
        a, b = auc(i, j), auc(j, i)
        out.append(dict(class_i=C[i], class_j=C[j], auc_i_given_j=a, auc_j_given_i=b,
                        pair_auc=(a + b) / 2))
    m = float(np.mean([r["pair_auc"] for r in out]))
    for r in out:
        r["m_measure"] = m
    return out


_METHODS = {
    "samme_multiclass_adaboost_stumps": samme,
    "logitboost_regression_stumps": logitboost,
    "pocket_perceptron_integer": pocket,
    "passive_aggressive_one_online": passive_aggressive,
    "arow_confidence_weighted_learning": arow,
    "prank_ordinal_perceptron": prank,
    "lvq1_prototype_learning": lvq1,
    "nearest_shrunken_centroids": shrunken,
    "wilson_edited_nearest_neighbor": wilson,
    "holte_one_rule_induction": one_rule,
    "prism_covering_rules": prism,
    "fayyad_irani_mdlp_discretization": mdlp,
    "chimerge_discretization": chimerge,
    "cart_cost_complexity_pruning_path": cart,
    "platt_sigmoid_score_calibration": platt,
    "venn_abers_multiprobability": venn_abers,
    "mrmr_mutual_information_selection": mrmr,
    "correlation_based_feature_subset_merit": cfs,
    "least_squares_support_vector_machine": lssvm,
    "hand_till_multiclass_auc": hand_till,
}


def oracle(method, rows):
    return _METHODS[method](rows)
