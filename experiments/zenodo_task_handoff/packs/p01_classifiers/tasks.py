"""Supervised classification algorithms and diagnostics on the iris data."""
from fractions import Fraction
from itertools import combinations
from math import exp, fsum, log, sqrt

F = ["sepal_length", "sepal_width", "petal_length", "petal_width"]
S = ["setosa", "versicolor", "virginica"]

BASE = ("Use the 150 iris rows in the given order (no missing values). Feature order is "
        "sepal_length, sepal_width, petal_length, petal_width; class order is setosa, "
        "versicolor, virginica. ")
TWO = ("Use only the versicolor and virginica rows, with y=+1 for virginica and y=-1 for "
       "versicolor. Feature order is sepal_length, sepal_width, petal_length, petal_width. ")
INTER2 = ("Presentation order in every epoch: 1st versicolor row, 1st virginica row, 2nd "
          "versicolor row, 2nd virginica row, and so on (within-class file order). ")
INTER3 = ("Presentation order in every epoch: 1st setosa, 1st versicolor, 1st virginica, 2nd "
          "setosa, 2nd versicolor, 2nd virginica, and so on (within-class file order). ")
BINS = ("Discretize each feature into 3 equal-width bins using integer arithmetic: let t be the "
        "value times 10 rounded to an integer, lo and hi the minimum and maximum of t over all "
        "rows; bin = min(2, (3*(t-lo)) // (hi-lo)), giving bins 0,1,2. ")


def case(question, why):
    return {"data": "iris", "question": question, "why": why}


CASES = {
    "samme_multiclass_adaboost_stumps": case(
        BASE + "Run SAMME multiclass AdaBoost (Zhu et al.) for 5 rounds with K=3 and decision "
        "stumps. Initial weights 1/150. A stump is (feature, threshold) with threshold the "
        "midpoint of two consecutive distinct observed values of that feature; rows with value "
        "<= threshold go left. Each side predicts the class with largest total weight on that side "
        "(ties within 1e-10: earlier class). Choose the stump with smallest weighted error err "
        "(sum of weights of misclassified rows, weights summing to 1); errors within 1e-10 are "
        "tied, resolved by earlier feature then smaller threshold. alpha=ln((1-err)/err)+ln(2). "
        "Multiply weights of misclassified rows by exp(alpha), then renormalize to sum 1. The "
        "ensemble predicts the class with largest sum of alpha over rounds voting for it (ties: "
        "earlier class). Return one row per round, in order, with keys round (integer), feature "
        "(string), threshold (number), left_class (string), right_class (string), weighted_error "
        "(number), alpha (number), ensemble_training_errors (integer).",
        "Stagewise multiclass exponential-loss boosting with the log(K-1) correction."),
    "logitboost_regression_stumps": case(
        TWO + "Run two-class LogitBoost (Friedman, Hastie, Tibshirani 2000) for 4 rounds. Let "
        "y01=(y+1)/2, F=0 and p=0.5 initially. Each round: w=max(p(1-p),1e-12), working response "
        "z=(y01-p)/w clipped to [-4,4]. Fit a regression stump f by weighted least squares: "
        "threshold is a midpoint of consecutive distinct values of a feature, value<=threshold "
        "goes left, each side predicts the w-weighted mean of z. Choose the smallest weighted sum "
        "of squared errors; values within 1e-9 are tied (earlier feature, then smaller "
        "threshold). Update F=F+0.5*f(x), p=1/(1+exp(-2F)). Return one row per round with keys "
        "round (integer), feature (string), threshold, left_value, right_value, "
        "negative_log_likelihood (natural log, summed over the 100 rows, after the update; all "
        "numbers), training_errors (integer; predict virginica if F>0).",
        "Boosting as Newton steps on the binomial log-likelihood."),
    "pocket_perceptron_integer": case(
        TWO + "Run Gallant's pocket algorithm (without ratchet) on integer inputs x=(10, "
        "10*sepal_length, 10*sepal_width, 10*petal_length, 10*petal_width), each rounded to an "
        "integer. Start w=0. " + INTER2 + "Run exactly 50 epochs. When y*(w.x)<=0, set w=w+y*x; "
        "immediately count training errors of the new w over all 100 rows (error if "
        "y*(w.x)<=0), and if strictly smaller than the pocket's error count (initially 100, "
        "pocket w=0), store this w in the pocket. Return one row with keys w0,w1,w2,w3,w4 (pocket "
        "weights, integers), pocket_errors (integer), total_updates (integer), final_errors "
        "(integer, errors of the last w).",
        "Perceptron learning on non-separable data retaining the best visited hyperplane."),
    "passive_aggressive_one_online": case(
        TWO + "Run the online Passive-Aggressive PA-I classifier (Crammer et al. 2006) with "
        "C=0.1, x=(1, four raw features), w=0 initially. " + INTER2 + "Run exactly 3 epochs. For "
        "each example: loss=max(0,1-y*(w.x)); tau=min(C, loss/||x||^2) (squared norm includes the "
        "constant 1); w=w+tau*y*x. Return one row with keys w0,w1,w2,w3,w4 (numbers), "
        "cumulative_hinge_loss (number, sum of losses measured before each update), "
        "online_mistakes (integer, count of y*(w.x)<=0 before update), final_training_errors "
        "(integer, y*(w.x)<=0).",
        "Margin-based online learning with a capped closed-form projection step."),
    "arow_confidence_weighted_learning": case(
        TWO + "Run AROW (Adaptive Regularization of Weights, Crammer, Kulesza, Dredze 2009) with "
        "full covariance, r=1, x=(1, four raw features), mu=0 and Sigma=identity initially. " +
        INTER2 + "Run exactly 2 epochs. For each example: m=mu.x, v=x'Sigma x. Only if m*y<1: "
        "beta=1/(v+r), alpha=(1-y*m)*beta, mu=mu+alpha*y*Sigma x, Sigma=Sigma-beta*(Sigma x)(Sigma "
        "x)' (use the old Sigma in both). Return 5 rows in coordinate order with keys coordinate "
        "(integer 0..4, 0 is the constant), mean_weight (number), variance (number, diagonal of "
        "final Sigma), training_errors (integer, same value on all rows; error if y*(mu.x)<=0).",
        "Second-order online learning maintaining a Gaussian distribution over weights."),
    "prank_ordinal_perceptron": case(
        BASE + "Treat species as ordinal ranks setosa=1, versicolor=2, virginica=3 and run the "
        "PRank algorithm (Crammer and Singer 2001) with integer x = the four features times 10 "
        "rounded to integers (no constant). Start w=0, thresholds b1=b2=0. " + INTER3 + "Run "
        "exactly 10 epochs. Predicted rank is the smallest r in {1,2} with w.x-b_r<0, else 3. On "
        "a wrong prediction: for r=1,2 let t_r=-1 if true rank<=r else +1; tau_r=t_r if "
        "(w.x-b_r)*t_r<=0 else 0 (all computed with the old w,b); then w=w+(tau_1+tau_2)*x and "
        "b_r=b_r-tau_r. Return one row with keys w1,w2,w3,w4,b1,b2 (integers), online_rank_loss "
        "(integer, sum of |predicted-true| before each update), final_absolute_error (integer, "
        "sum of |predicted-true| over all rows with final w,b).",
        "Ordinal regression by an online perceptron with ordered thresholds."),
    "lvq1_prototype_learning": case(
        BASE + "Run Kohonen's LVQ1 with one prototype per class, initialized at the first row of "
        "each class. " + INTER3 + "Run 10 epochs (T=1500 presentations). At presentation "
        "t=0..T-1 use rate a=0.1*(1-t/T); find the nearest prototype in squared Euclidean "
        "distance on raw features (ties: earlier class); move it m=m+a*(x-m) if its class equals "
        "the row's class, else m=m-a*(x-m). Return 3 rows in class order with keys class "
        "(string), sepal_length, sepal_width, petal_length, petal_width (final prototype, "
        "numbers), training_errors (integer, same on all rows, nearest-prototype rule).",
        "Supervised competitive learning of class prototypes."),
    "nearest_shrunken_centroids": case(
        BASE + "Fit nearest shrunken centroids (Tibshirani et al. 2002) with n=150, K=3. For "
        "feature j, s_j is the pooled within-class standard deviation (denominator n-K), s0 the "
        "median of the four s_j (mean of two middle values), m_k=sqrt(1/n_k-1/n), "
        "d_kj=(classmean_kj-overallmean_j)/(m_k*(s_j+s0)). Soft-threshold "
        "d'=sign(d)*max(|d|-8,0) and shrunken centroid=overallmean_j+m_k*(s_j+s0)*d'. Classify "
        "each row by the smallest sum_j (x_j-shrunken_kj)^2/(s_j+s0)^2 - 2 ln(n_k/n). Return 12 "
        "rows ordered by class then feature with keys class (string), feature (string), d, "
        "shrunken_d, shrunken_centroid (numbers), training_errors (integer, same on all rows).",
        "Soft-thresholded standardized centroid differences giving embedded feature selection."),
    "wilson_edited_nearest_neighbor": case(
        BASE + "Apply Wilson's Edited Nearest Neighbor rule with k=3. Compute squared Euclidean "
        "distances exactly on integers (features times 10, rounded). For each row find its 3 "
        "nearest other rows (distance ties: smaller row number); predict the majority class, or "
        "if all three differ the class of the nearest. All rows are judged against the full "
        "original set, then all misclassified rows are removed. Return one row per removed "
        "observation in increasing row number with keys row_number (integer, 1-based data row), "
        "species (string), predicted (string), retained_count (integer, 150 minus removals).",
        "Noise-filtering prototype editing by neighbourhood disagreement."),
    "holte_one_rule_induction": case(
        BASE + "Run Holte's 1R with minimum bucket size 6. For each feature, group rows by "
        "distinct value in increasing order. Build intervals greedily: add whole value groups to "
        "the current interval until its most frequent class has at least 6 rows; then keep adding "
        "the next value group while all its rows belong to that majority class (majority ties: "
        "earlier class); close the interval and start a new one. A leftover final interval is "
        "kept as its own interval. Each interval predicts its majority class (ties: earlier "
        "class); merge adjacent intervals predicting the same class. Cut points are midpoints "
        "between the largest value of one interval and the smallest of the next. Return 4 rows in "
        "feature order with keys feature (string), n_intervals (integer), errors (integer), "
        "first_cut, last_cut (numbers), selected (integer 1 for the feature with fewest errors, "
        "ties earlier feature, else 0).",
        "One-level rule induction with Holte's small-bucket discretization."),
    "prism_covering_rules": case(
        BASE + BINS + "Induce rules with Cendrowska's PRISM. For each class in class order, "
        "start with E = all 150 rows. While E contains rows of the class: start an empty rule "
        "covering E; repeatedly add the condition feature=bin (feature not yet used in the rule) "
        "maximizing p/t among rows of E currently covered (t = rows matching, p = those of the "
        "target class; ties: larger p, then earlier feature, then lower bin), until the covered "
        "rows are all of the class or all four features are used. Record the rule and remove "
        "every row it covers from E. Return one row per rule in induction order with keys class "
        "(string), rule_number (integer, 1-based within class), conditions (string such as "
        "'petal_length=0&petal_width=1' in the order added), covered (integer, rows of E covered "
        "when recorded), correct (integer).",
        "Separate-and-conquer modular rule induction."),
    "fayyad_irani_mdlp_discretization": case(
        BASE + "Apply Fayyad and Irani's recursive entropy discretization with the MDL stopping "
        "criterion to each feature separately. Entropy uses log base 2. In a set S of N rows, "
        "candidate cuts are midpoints of consecutive distinct values; choose the cut minimizing "
        "the size-weighted child entropy (ties within 1e-12: smaller cut). Accept if gain > "
        "(log2(N-1) + log2(3^k-2) - (k*Ent(S)-k1*Ent(S1)-k2*Ent(S2)))/N, where k,k1,k2 are the "
        "numbers of classes present in S,S1,S2; recurse on both sides of accepted cuts. Return one "
        "row per accepted cut, ordered by feature then cut value, with keys feature (string), cut "
        "(number), gain (number, within its own subset), subset_size (integer, N).",
        "Description-length-controlled supervised discretization."),
    "chimerge_discretization": case(
        BASE + "Apply Kerber's ChiMerge to each feature separately: start with one interval per "
        "distinct value; for each adjacent pair compute the Pearson chi-square of the 2x3 "
        "interval-by-class table, omitting classes with zero total in the pair (a pair with only "
        "one class has chi-square 0). Merge the single pair with the smallest chi-square (ties "
        "within 1e-9: lowest-valued pair), recompute, and stop when the smallest chi-square is "
        "greater than 9.21 or one interval remains. Return one row per final interval, ordered by "
        "feature then value, with keys feature (string), lowest_value, highest_value (observed "
        "values, numbers), setosa, versicolor, virginica (integer counts).",
        "Bottom-up chi-square-based supervised discretization."),
    "cart_cost_complexity_pruning_path": case(
        BASE + "Grow a CART classification tree with Gini impurity on all four features until "
        "each node is pure or has no split (all feature vectors equal). Candidate thresholds are "
        "midpoints of consecutive distinct values in the node, value<=threshold goes left; choose "
        "the smallest size-weighted child Gini using exact rational comparison (ties: earlier "
        "feature, then smaller threshold). Then compute Breiman's weakest-link pruning path with "
        "R(node)=misclassified rows in node if a leaf / 150: repeatedly compute "
        "g(t)=(R(t)-R(subtree leaves))/(leaves-1) for every internal node, and collapse all nodes "
        "attaining the minimum g (exactly; this is one step). Return one row per tree, starting "
        "with the full tree (step 0, alpha 0) and ending with the root only, with keys step "
        "(integer), alpha (number, the minimum g that produced the tree), n_leaves (integer), "
        "training_errors (integer).",
        "Nested subtree sequence from cost-complexity pruning."),
    "platt_sigmoid_score_calibration": case(
        TWO + "Calibrate the score s=sepal_length with Platt scaling: model P(virginica|s)="
        "1/(1+exp(A*s+B)) and minimize cross-entropy (natural log) against Platt's smoothed "
        "targets t+=(N+ + 1)/(N+ + 2) for virginica and t-=1/(N- + 2) for versicolor, summed over "
        "rows, to full convergence (unique minimum, no regularization). Return one row with keys "
        "A, B, cross_entropy, probability_at_6 (P at s=6.0), midpoint_score (s where P=0.5); all "
        "numbers.",
        "Parametric probability calibration with Bayesian-motivated target smoothing."),
    "venn_abers_multiprobability": case(
        TWO + "Use s=sepal_length as the scoring function and all 100 rows as the calibration set "
        "of an inductive Venn-Abers predictor (positive label virginica). For each test score "
        "5.5, 5.9, 6.2, 6.5, 7.0: for label v in {0,1}, add the point (test score, v) to the "
        "calibration set, fit non-decreasing isotonic least-squares regression of label on score "
        "(tied scores pooled with their multiplicity), and let p_v be the fitted value at the test "
        "score. Return 5 rows in that order with keys score, p0, p1, merged_probability "
        "(=p1/(1-p0+p1)); all numbers.",
        "Validity-guaranteed multiprobability calibration from two isotonic fits."),
    "mrmr_mutual_information_selection": case(
        BASE + BINS + "Rank all four features by greedy mRMR (Peng et al. 2005), difference form "
        "(MID). Mutual information is the plug-in estimate with natural log. The first feature "
        "maximizes I(feature;species); each later one maximizes I(feature;species) minus the mean "
        "of I(feature;selected) over selected features (ties: earlier feature). Return 4 rows in "
        "selection order with keys rank (integer), feature (string), relevance, redundancy (0 for "
        "the first), score (numbers).",
        "Minimum-redundancy maximum-relevance information criterion."),
    "correlation_based_feature_subset_merit": case(
        BASE + BINS + "Evaluate Hall's CFS merit for all 15 non-empty feature subsets using "
        "symmetrical uncertainty SU(a,b)=2*I(a;b)/(H(a)+H(b)) (plug-in, any common log base). "
        "Merit=k*rcf/sqrt(k+k*(k-1)*rff), k=subset size, rcf=mean SU(feature,species), rff=mean "
        "SU over feature pairs in the subset (0 if k=1). Return the 5 best subsets by decreasing "
        "merit with keys rank (integer), subset (string, feature names in feature order joined by "
        "'+'), size (integer), mean_class_su, mean_feature_su, merit (numbers).",
        "Subset-level relevance versus inter-feature redundancy heuristic."),
    "least_squares_support_vector_machine": case(
        TWO + "Fit a Suykens least-squares SVM classifier with linear kernel K(a,b)=a.b on raw "
        "features and gamma=1: solve [[0, y'],[y, Omega + I/gamma]] [b; alpha] = [0; 1], with "
        "Omega_ij=y_i*y_j*K(x_i,x_j). The weight vector is w=sum alpha_i*y_i*x_i and the "
        "decision is virginica if w.x+b>0. Return one row with keys bias, w1, w2, w3, w4, "
        "min_alpha, max_alpha (numbers), training_errors (integer).",
        "SVM with equality constraints and squared slack solved as one linear system."),
    "hand_till_multiclass_auc": case(
        BASE + "Using only sepal_length and sepal_width, compute class means from all rows and "
        "membership probabilities p_k(x) proportional to exp(-||x-mean_k||^2/(2*0.25)), "
        "normalized over the 3 classes. Then compute Hand and Till's multiclass M measure: for "
        "each unordered class pair (i,j), A(i|j) is the Mann-Whitney probability that p_i of a "
        "random class-i row exceeds p_i of a random class-j row (ties count 0.5); similarly "
        "A(j|i) using p_j; A_ij=(A(i|j)+A(j|i))/2. M is the mean of the three A_ij. Return 3 rows "
        "ordered (setosa,versicolor), (setosa,virginica), (versicolor,virginica) with keys "
        "class_i, class_j (strings), auc_i_given_j, auc_j_given_i, pair_auc, m_measure (numbers; "
        "m_measure same on all rows).",
        "Prior-independent multiclass generalization of ROC area."),
}
INPUTS = {}


def _data(rows):
    return [[float(r[f]) for f in F] for r in rows], [S.index(r["species"]) for r in rows]


def _two(rows):
    X, c = _data(rows)
    idx = [i for i in range(len(X)) if c[i] > 0]
    return [X[i] for i in idx], [1 if c[i] == 2 else -1 for i in idx]


def _dot(a, b):
    return fsum(p * q for p, q in zip(a, b))


def _mids(values):
    v = sorted(set(values))
    return [(a + b) / 2 for a, b in zip(v, v[1:])]


def _solve(A, b):
    n = len(b)
    M = [row[:] + [v] for row, v in zip(A, b)]
    for c in range(n):
        p = max(range(c, n), key=lambda r: abs(M[r][c]))
        M[c], M[p] = M[p], M[c]
        for r in range(c + 1, n):
            f = M[r][c] / M[c][c]
            if f:
                M[r] = [x - f * y for x, y in zip(M[r], M[c])]
    x = [0.0] * n
    for r in range(n - 1, -1, -1):
        x[r] = (M[r][n] - fsum(M[r][k] * x[k] for k in range(r + 1, n))) / M[r][r]
    return x


def _bins(X):
    cols = []
    for j in range(4):
        t = [round(10 * x[j]) for x in X]
        lo, hi = min(t), max(t)
        cols.append([min(2, 3 * (v - lo) // (hi - lo)) for v in t])
    return cols


def _H(a):
    n = len(a)
    return -fsum(a.count(v) / n * log(a.count(v) / n) for v in sorted(set(a)))


def _I(a, b):
    return _H(a) + _H(b) - _H(list(zip(a, b)))


def _samme(rows):
    X, c = _data(rows)
    n = len(c)
    w = [1 / n] * n
    votes = [[0.0] * 3 for _ in c]
    out = []
    for m in range(1, 6):
        best = None
        for j in range(4):
            for t in _mids([x[j] for x in X]):
                side = [x[j] > t for x in X]
                tot = [[0.0] * 3, [0.0] * 3]
                for s, k, wi in zip(side, c, w):
                    tot[s][k] += wi
                lab = [next(k for k in range(3) if T[k] >= max(T) - 1e-10) for T in tot]
                err = fsum(wi for s, k, wi in zip(side, c, w) if lab[s] != k)
                if best is None or err < best[0] - 1e-10:
                    best = (err, j, t, lab)
        err, j, t, lab = best
        a = log((1 - err) / err) + log(2)
        for i in range(n):
            p = lab[X[i][j] > t]
            votes[i][p] += a
            if p != c[i]:
                w[i] *= exp(a)
        z = fsum(w)
        w = [v / z for v in w]
        out.append(dict(round=m, feature=F[j], threshold=t, left_class=S[lab[0]],
                        right_class=S[lab[1]], weighted_error=err, alpha=a,
                        ensemble_training_errors=sum(v.index(max(v)) != k
                                                     for v, k in zip(votes, c))))
    return out


def _logitboost(rows):
    X, y = _two(rows)
    G = [0.0] * len(y)
    p = [0.5] * len(y)
    out = []
    for m in range(1, 5):
        w = [max(q * (1 - q), 1e-12) for q in p]
        z = [max(-4, min(4, ((v + 1) / 2 - q) / u)) for v, q, u in zip(y, p, w)]
        best = None
        for j in range(4):
            for t in _mids([x[j] for x in X]):
                vals, sse = [], []
                for side in (False, True):
                    ids = [i for i in range(len(y)) if (X[i][j] > t) == side]
                    mu = fsum(w[i] * z[i] for i in ids) / fsum(w[i] for i in ids)
                    vals.append(mu)
                    sse.extend(w[i] * (z[i] - mu) ** 2 for i in ids)
                e = fsum(sse)
                if best is None or e < best[0] - 1e-9:
                    best = (e, j, t, vals)
        _, j, t, vals = best
        G = [g + 0.5 * vals[x[j] > t] for g, x in zip(G, X)]
        p = [1 / (1 + exp(-2 * g)) for g in G]
        out.append(dict(round=m, feature=F[j], threshold=t, left_value=vals[0],
                        right_value=vals[1],
                        negative_log_likelihood=fsum(log(1 + exp(-2 * v * g))
                                                     for v, g in zip(y, G)),
                        training_errors=sum((g > 0) != (v > 0) for v, g in zip(y, G))))
    return out


def _inter(n_class, k):
    return [c * n_class + i for i in range(n_class) for c in range(k)]


def _online(method, rows):
    X, y = _two(rows)
    order = _inter(50, 2)
    if method.startswith("pocket"):
        Z = [[10] + [round(10 * v) for v in x] for x in X]
        w = [0] * 5
        pw, pe, up = w, 100, 0

        def errs(u):
            return sum(v * sum(a * b for a, b in zip(u, x)) <= 0 for x, v in zip(Z, y))
        for _ in range(50):
            for i in order:
                if y[i] * sum(a * b for a, b in zip(w, Z[i])) <= 0:
                    w = [a + y[i] * b for a, b in zip(w, Z[i])]
                    up += 1
                    e = errs(w)
                    if e < pe:
                        pw, pe = w, e
        r = {f"w{k}": pw[k] for k in range(5)}
        r.update(pocket_errors=pe, total_updates=up, final_errors=errs(w))
        return [r]
    Z = [[1.0] + x for x in X]
    if method.startswith("passive"):
        w = [0.0] * 5
        total, mist = [], 0
        for _ in range(3):
            for i in order:
                m = y[i] * _dot(w, Z[i])
                loss = max(0, 1 - m)
                total.append(loss)
                mist += m <= 0
                tau = min(0.1, loss / _dot(Z[i], Z[i]))
                w = [a + tau * y[i] * b for a, b in zip(w, Z[i])]
        r = {f"w{k}": w[k] for k in range(5)}
        r.update(cumulative_hinge_loss=fsum(total), online_mistakes=mist,
                 final_training_errors=sum(v * _dot(w, x) <= 0 for x, v in zip(Z, y)))
        return [r]
    mu = [0.0] * 5
    C = [[float(i == j) for j in range(5)] for i in range(5)]
    for _ in range(2):
        for i in order:
            x = Z[i]
            m = _dot(mu, x)
            if m * y[i] < 1:
                g = [_dot(row, x) for row in C]
                beta = 1 / (_dot(x, g) + 1)
                a = (1 - y[i] * m) * beta
                mu = [u + a * y[i] * h for u, h in zip(mu, g)]
                C = [[C[p][q] - beta * g[p] * g[q] for q in range(5)] for p in range(5)]
    e = sum(v * _dot(mu, x) <= 0 for x, v in zip(Z, y))
    return [dict(coordinate=k, mean_weight=mu[k], variance=C[k][k], training_errors=e)
            for k in range(5)]


def _prank(rows):
    X, c = _data(rows)
    Z = [[round(10 * v) for v in x] for x in X]
    w, b = [0] * 4, [0, 0]

    def score(x):
        return sum(p * q for p, q in zip(w, x))

    def pred(x):
        return next((r + 1 for r in range(2) if score(x) - b[r] < 0), 3)
    loss = 0
    for _ in range(10):
        for i in _inter(50, 3):
            yhat, y = pred(Z[i]), c[i] + 1
            loss += abs(yhat - y)
            if yhat != y:
                s = score(Z[i])
                tau = []
                for r in range(2):
                    t = -1 if y <= r + 1 else 1
                    tau.append(t if (s - b[r]) * t <= 0 else 0)
                w = [p + sum(tau) * q for p, q in zip(w, Z[i])]
                b = [p - q for p, q in zip(b, tau)]
    return [dict(w1=w[0], w2=w[1], w3=w[2], w4=w[3], b1=b[0], b2=b[1], online_rank_loss=loss,
                 final_absolute_error=sum(abs(pred(x) - k - 1) for x, k in zip(Z, c)))]


def _lvq(rows):
    X, c = _data(rows)
    M = [list(X[c.index(k)]) for k in range(3)]

    def near(x):
        return min(range(3), key=lambda k: (fsum((a - b) ** 2 for a, b in zip(x, M[k])), k))
    order = _inter(50, 3)
    for t in range(1500):
        i = order[t % 150]
        a = 0.1 * (1 - t / 1500)
        k = near(X[i])
        s = a if k == c[i] else -a
        M[k] = [m + s * (x - m) for m, x in zip(M[k], X[i])]
    e = sum(near(x) != k for x, k in zip(X, c))
    return [dict({"class": S[k]}, **dict(zip(F, M[k])), training_errors=e) for k in range(3)]


def _nsc(rows):
    X, c = _data(rows)
    n = len(c)
    overall = [fsum(x[j] for x in X) / n for j in range(4)]
    nk = [c.count(k) for k in range(3)]
    mean = [[fsum(x[j] for x, q in zip(X, c) if q == k) / nk[k] for j in range(4)]
            for k in range(3)]
    s = [sqrt(fsum((x[j] - mean[q][j]) ** 2 for x, q in zip(X, c)) / (n - 3)) for j in range(4)]
    s0 = (sorted(s)[1] + sorted(s)[2]) / 2
    res, cent = [], []
    for k in range(3):
        m = sqrt(1 / nk[k] - 1 / n)
        cent.append([])
        for j in range(4):
            d = (mean[k][j] - overall[j]) / (m * (s[j] + s0))
            ds = max(abs(d) - 8, 0) * (1 if d > 0 else -1) + 0.0
            cent[k].append(overall[j] + m * (s[j] + s0) * ds)
            res.append({"class": S[k], "feature": F[j], "d": d, "shrunken_d": ds,
                        "shrunken_centroid": cent[k][j]})
    e = sum(min(range(3), key=lambda k: fsum((x[j] - cent[k][j]) ** 2 / (s[j] + s0) ** 2
                for j in range(4)) - 2 * log(nk[k] / n)) != q for x, q in zip(X, c))
    return [dict(r, training_errors=e) for r in res]


def _enn(rows):
    X, c = _data(rows)
    Z = [[round(10 * v) for v in x] for x in X]
    bad = []
    for i, x in enumerate(Z):
        nb = sorted((sum((a - b) ** 2 for a, b in zip(x, z)), j)
                    for j, z in enumerate(Z) if j != i)[:3]
        lab = [c[j] for _, j in nb]
        p = next((k for k in lab if lab.count(k) >= 2), lab[0])
        if p != c[i]:
            bad.append((i, p))
    return [dict(row_number=i + 1, species=S[c[i]], predicted=S[p],
                 retained_count=150 - len(bad)) for i, p in bad]


def _oner(rows):
    X, c = _data(rows)
    out = []
    for j in range(4):
        vals = sorted({x[j] for x in X})
        groups = [(v, [sum(x[j] == v and q == k for x, q in zip(X, c)) for k in range(3)])
                  for v in vals]
        iv, i = [], 0
        while i < len(groups):
            lo, cnt = groups[i][0], [0] * 3
            hi = lo
            while i < len(groups) and max(cnt) < 6:
                hi = groups[i][0]
                cnt = [a + b for a, b in zip(cnt, groups[i][1])]
                i += 1
            if max(cnt) >= 6:
                m = cnt.index(max(cnt))
                while i < len(groups) and sum(groups[i][1]) == groups[i][1][m]:
                    hi = groups[i][0]
                    cnt = [a + b for a, b in zip(cnt, groups[i][1])]
                    i += 1
            iv.append([lo, hi, cnt])
        merged = [iv[0]]
        for lo, hi, cnt in iv[1:]:
            prev = merged[-1]
            if cnt.index(max(cnt)) == prev[2].index(max(prev[2])):
                prev[1] = hi
                prev[2] = [a + b for a, b in zip(prev[2], cnt)]
            else:
                merged.append([lo, hi, cnt])
        cuts = [(a[1] + b[0]) / 2 for a, b in zip(merged, merged[1:])]
        out.append(dict(feature=F[j], n_intervals=len(merged),
                        errors=sum(sum(m[2]) - max(m[2]) for m in merged),
                        first_cut=cuts[0], last_cut=cuts[-1]))
    best = min(range(4), key=lambda j: out[j]["errors"])
    return [dict(r, selected=int(j == best)) for j, r in enumerate(out)]


def _prism(rows):
    X, c = _data(rows)
    B = _bins(X)
    out = []
    for k in range(3):
        E = list(range(150))
        num = 0
        while any(c[i] == k for i in E):
            cov, used = E, []
            while len(used) < 4 and any(c[i] != k for i in cov):
                best = None
                for j in range(4):
                    if j in [u for u, _ in used]:
                        continue
                    for v in range(3):
                        m = [i for i in cov if B[j][i] == v]
                        if m:
                            p = sum(c[i] == k for i in m)
                            key = (Fraction(p, len(m)), p, -j, -v)
                            if best is None or key > best[0]:
                                best = (key, j, v, m)
                _, j, v, cov = best
                used.append((j, v))
            num += 1
            out.append({"class": S[k], "rule_number": num,
                        "conditions": "&".join(f"{F[j]}={v}" for j, v in used),
                        "covered": len(cov), "correct": sum(c[i] == k for i in cov)})
            E = [i for i in E if i not in set(cov)]
    return out


def _ent(labels):
    n = len(labels)
    return -fsum(labels.count(k) / n * log(labels.count(k) / n, 2) for k in sorted(set(labels)))


def _mdlp(rows):
    X, c = _data(rows)
    out = []

    def rec(j, data):
        n = len(data)
        best = None
        for t in _mids([v for v, _ in data]):
            a = [k for v, k in data if v <= t]
            b = [k for v, k in data if v > t]
            e = (len(a) * _ent(a) + len(b) * _ent(b)) / n
            if best is None or e < best[0] - 1e-12:
                best = (e, t, a, b)
        if best is None:
            return
        e, t, a, b = best
        S0 = [k for _, k in data]
        gain = _ent(S0) - e
        kk, k1, k2 = len(set(S0)), len(set(a)), len(set(b))
        thr = (log(n - 1, 2) + log(3 ** kk - 2, 2)
               - (kk * _ent(S0) - k1 * _ent(a) - k2 * _ent(b))) / n
        if gain > thr:
            out.append(dict(feature=F[j], cut=t, gain=gain, subset_size=n))
            rec(j, [d for d in data if d[0] <= t])
            rec(j, [d for d in data if d[0] > t])
    for j in range(4):
        rec(j, [(x[j], k) for x, k in zip(X, c)])
    return sorted(out, key=lambda r: (F.index(r["feature"]), r["cut"]))


def _chimerge(rows):
    X, c = _data(rows)
    out = []

    def chi(a, b):
        tot = [p + q for p, q in zip(a, b)]
        n = sum(tot)
        res = []
        for row in (a, b):
            for k in range(3):
                if tot[k]:
                    e = sum(row) * tot[k] / n
                    res.append((row[k] - e) ** 2 / e)
        return fsum(res)
    for j in range(4):
        iv = [[v, v, [sum(x[j] == v and q == k for x, q in zip(X, c)) for k in range(3)]]
              for v in sorted({x[j] for x in X})]
        while len(iv) > 1:
            vals = [chi(a[2], b[2]) for a, b in zip(iv, iv[1:])]
            m = min(vals)
            if m > 9.21:
                break
            i = next(i for i, v in enumerate(vals) if v <= m + 1e-9)
            iv[i:i + 2] = [[iv[i][0], iv[i + 1][1],
                            [p + q for p, q in zip(iv[i][2], iv[i + 1][2])]]]
        out += [dict(feature=F[j], lowest_value=lo, highest_value=hi, **dict(zip(S, cnt)))
                for lo, hi, cnt in iv]
    return out


def _cart(rows):
    X, c = _data(rows)

    def gini(ids):
        return len(ids) - Fraction(sum(sum(c[i] == k for i in ids) ** 2 for k in range(3)),
                                   len(ids))

    def grow(ids):
        node = {"err": len(ids) - max(sum(c[i] == k for i in ids) for k in range(3)),
                "kids": None}
        if len({c[i] for i in ids}) == 1:
            return node
        best = None
        for j in range(4):
            for t in _mids([X[i][j] for i in ids]):
                a = [i for i in ids if X[i][j] <= t]
                b = [i for i in ids if X[i][j] > t]
                v = gini(a) + gini(b)
                if best is None or v < best[0]:
                    best = (v, a, b)
        if best:
            node["kids"] = [grow(best[1]), grow(best[2])]
        return node

    def stats(t):
        if not t["kids"]:
            return 1, t["err"]
        a, b = stats(t["kids"][0]), stats(t["kids"][1])
        return a[0] + b[0], a[1] + b[1]

    def internal(t):
        if t["kids"]:
            leaves, err = stats(t)
            yield Fraction(t["err"] - err, 150 * (leaves - 1)), t
            for k in t["kids"]:
                yield from internal(k)
    root = grow(list(range(150)))
    out = [dict(step=0, alpha=0.0, n_leaves=stats(root)[0], training_errors=stats(root)[1])]
    while root["kids"]:
        g = list(internal(root))
        m = min(v for v, _ in g)
        for v, t in g:
            if v == m:
                t["kids"] = None
        out.append(dict(step=len(out), alpha=float(m), n_leaves=stats(root)[0],
                        training_errors=stats(root)[1]))
    return out


def _platt(rows):
    X, y = _two(rows)
    s = [x[0] for x in X]
    npos = y.count(1)
    t = [(npos + 1) / (npos + 2) if v > 0 else 1 / (len(y) - npos + 2) for v in y]
    center = fsum(s) / len(s)
    d = [v - center for v in s]
    a = b = 0.0
    for _ in range(40):
        p = [1 / (1 + exp(-(a * v + b))) for v in d]
        g = [fsum((q - u) * v for q, u, v in zip(p, t, d)), fsum(q - u for q, u in zip(p, t))]
        w = [q * (1 - q) for q in p]
        h01 = fsum(u * v for u, v in zip(w, d))
        step = _solve([[fsum(u * v * v for u, v in zip(w, d)), h01], [h01, fsum(w)]], g)
        a, b = a - step[0], b - step[1]
    A, B = -a, -(b - a * center)

    def prob(v):
        return 1 / (1 + exp(A * v + B))
    return [dict(A=A, B=B, cross_entropy=-fsum(u * log(prob(v)) + (1 - u) * log(1 - prob(v))
                 for u, v in zip(t, s)), probability_at_6=prob(6.0), midpoint_score=-B / A)]


def _venn(rows):
    X, y = _two(rows)
    cal = [(x[0], int(v > 0)) for x, v in zip(X, y)]
    out = []
    for s in (5.5, 5.9, 6.2, 6.5, 7.0):
        p = []
        for v in (0, 1):
            data = cal + [(s, v)]
            blocks = []
            for x in sorted({a for a, _ in data}):
                lab = [b for a, b in data if a == x]
                blocks.append([sum(lab), len(lab), [x]])
                while (len(blocks) > 1 and blocks[-2][0] * blocks[-1][1]
                       >= blocks[-1][0] * blocks[-2][1]):
                    q = blocks.pop()
                    blocks[-1] = [blocks[-1][0] + q[0], blocks[-1][1] + q[1],
                                  blocks[-1][2] + q[2]]
            p.append(next(b[0] / b[1] for b in blocks if s in b[2]))
        out.append(dict(score=s, p0=p[0], p1=p[1], merged_probability=p[1] / (1 - p[0] + p[1])))
    return out


def _mrmr(rows):
    X, c = _data(rows)
    B = _bins(X)
    chosen, out = [], []
    while len(chosen) < 4:
        cand = []
        for j in range(4):
            if j not in chosen:
                rel = _I(B[j], c)
                red = fsum(_I(B[j], B[k]) for k in chosen) / len(chosen) if chosen else 0.0
                cand.append((rel - red, -j, rel, red))
        score, j, rel, red = max(cand)
        chosen.append(-j)
        out.append(dict(rank=len(chosen), feature=F[-j], relevance=rel, redundancy=red,
                        score=score))
    return out


def _cfs(rows):
    X, c = _data(rows)
    B = _bins(X)

    def su(a, b):
        return 2 * _I(a, b) / (_H(a) + _H(b))
    res = []
    for k in range(1, 5):
        for sub in combinations(range(4), k):
            rcf = fsum(su(B[j], c) for j in sub) / k
            pairs = list(combinations(sub, 2))
            rff = fsum(su(B[a], B[b]) for a, b in pairs) / len(pairs) if pairs else 0.0
            res.append(dict(subset="+".join(F[j] for j in sub), size=k, mean_class_su=rcf,
                            mean_feature_su=rff, merit=k * rcf / sqrt(k + k * (k - 1) * rff)))
    res.sort(key=lambda r: -r["merit"])
    return [dict(rank=i + 1, **r) for i, r in enumerate(res[:5])]


def _lssvm(rows):
    X, y = _two(rows)
    n = len(y)
    A = [[0.0] + [float(v) for v in y]]
    for i in range(n):
        A.append([float(y[i])] + [y[i] * y[j] * _dot(X[i], X[j]) + (i == j) for j in range(n)])
    sol = _solve(A, [0.0] + [1.0] * n)
    b, al = sol[0], sol[1:]
    w = [fsum(a * v * x[j] for a, v, x in zip(al, y, X)) for j in range(4)]
    return [dict(bias=b, w1=w[0], w2=w[1], w3=w[2], w4=w[3], min_alpha=min(al),
                 max_alpha=max(al),
                 training_errors=sum((_dot(w, x) + b > 0) != (v > 0) for x, v in zip(X, y)))]


def _handtill(rows):
    X, c = _data(rows)
    mean = [[fsum(x[j] for x, q in zip(X, c) if q == k) / c.count(k) for j in range(2)]
            for k in range(3)]
    P = []
    for x in X:
        e = [exp(-((x[0] - m[0]) ** 2 + (x[1] - m[1]) ** 2) / 0.5) for m in mean]
        P.append([v / fsum(e) for v in e])

    def auc(i, j):
        a = [p[i] for p, q in zip(P, c) if q == i]
        b = [p[i] for p, q in zip(P, c) if q == j]
        return fsum((u > v) + 0.5 * (u == v) for u in a for v in b) / (len(a) * len(b))
    out = [dict(class_i=S[i], class_j=S[j], auc_i_given_j=auc(i, j), auc_j_given_i=auc(j, i),
                pair_auc=(auc(i, j) + auc(j, i)) / 2) for i, j in combinations(range(3), 2)]
    m = fsum(r["pair_auc"] for r in out) / 3
    return [dict(r, m_measure=m) for r in out]


def reference(method, rows):
    if method in ("pocket_perceptron_integer", "passive_aggressive_one_online",
                  "arow_confidence_weighted_learning"):
        return _online(method, rows)
    return {
        "samme_multiclass_adaboost_stumps": _samme,
        "logitboost_regression_stumps": _logitboost,
        "prank_ordinal_perceptron": _prank,
        "lvq1_prototype_learning": _lvq,
        "nearest_shrunken_centroids": _nsc,
        "wilson_edited_nearest_neighbor": _enn,
        "holte_one_rule_induction": _oner,
        "prism_covering_rules": _prism,
        "fayyad_irani_mdlp_discretization": _mdlp,
        "chimerge_discretization": _chimerge,
        "cart_cost_complexity_pruning_path": _cart,
        "platt_sigmoid_score_calibration": _platt,
        "venn_abers_multiprobability": _venn,
        "mrmr_mutual_information_selection": _mrmr,
        "correlation_based_feature_subset_merit": _cfs,
        "least_squares_support_vector_machine": _lssvm,
        "hand_till_multiclass_auc": _handtill,
    }[method](rows)
