"""Unsupervised learning, anomaly detection, transport and imputation on penguins."""
from math import atan, cos, dist, erf, exp, fsum, lgamma, log, pi, sin, sqrt, tanh

COLS = ["bill_length_mm", "bill_depth_mm", "flipper_length_mm", "body_mass_g"]
SPECIES = ["Adelie", "Chinstrap", "Gentoo"]

BASE = ("Use the penguins table. Keep only rows where all four of bill_length_mm, bill_depth_mm, "
        "flipper_length_mm and body_mass_g are not NA (missing is the string NA; other columns are not filtered). "
        "A row's id is its 1-based position among all data rows of the table before filtering. ")
STD = ("Standardize each of the four variables (in the order listed) over the kept rows: z = (x - mean) / sd, "
       "sd with denominator n-1. Distances are Euclidean. ")
INT = ("Define for each kept row the integer vector a = (150*bill_length_mm, 450*bill_depth_mm, "
       "60*flipper_length_mm, body_mass_g), each entry rounded to the nearest integer, and the coordinates u = a/1000. "
       "Distances are Euclidean in u; every neighbour ranking or distance comparison must use the exact integer "
       "squared distance between the a vectors, ties broken by smaller id. ")
MASK = ("Create artificial missingness: number the kept rows i = 0,1,2,... in table order; whenever i is divisible "
        "by 5, hide the single value in variable number (i/5) mod 4 (0=bill_length_mm, 1=bill_depth_mm, "
        "2=flipper_length_mm, 3=body_mass_g). ")

CASES = {}


def add(name, question, why):
    CASES[name] = {"data": "penguins", "question": BASE + question, "why": why}


add("calinski_harabasz_index", STD +
    "Treat species as a fixed partition into k=3 clusters. Compute B = sum over clusters of n_c*||centroid_c - grand centroid||^2, "
    "W = sum over rows of ||z - own centroid||^2, and the Calinski-Harabasz index (B/(k-1))/(W/(n-k)). "
    "Return one row with keys n (integer), between_ss (number), within_ss (number), calinski_harabasz (number).",
    "Variance-ratio cluster validity criterion.")
add("davies_bouldin_index", STD +
    "Treat species as clusters. S_c = mean Euclidean distance of the cluster's rows to its centroid; "
    "R_cd = (S_c + S_d)/||centroid_c - centroid_d||; D_c = max over d != c of R_cd. The Davies-Bouldin index is the mean of D_c. "
    "Return three rows ordered by species name with keys species (string), scatter (number, S_c), worst_ratio (number, D_c), "
    "davies_bouldin (number, same overall value on every row).",
    "Centroid-based worst-case scatter/separation validity index.")
add("dunn_separation_index", STD +
    "Treat species as clusters. Compute the original Dunn index: the minimum over pairs of different clusters of the single-linkage "
    "distance (smallest distance between a row of one and a row of the other), divided by the maximum cluster diameter "
    "(largest distance between two rows of the same cluster). Return one row with keys min_between_distance (number), "
    "max_diameter (number), dunn_index (number).",
    "Extremal-distance compactness/separation index.")
add("hubert_levin_c_index", STD +
    "Treat species as clusters. Let S be the sum of distances over all unordered within-species pairs and N_w their number. "
    "Let S_min and S_max be the sums of the N_w smallest and N_w largest distances among all unordered pairs of rows. "
    "The C-index is (S - S_min)/(S_max - S_min). Return one row with keys within_pairs (integer), within_sum (number), "
    "min_sum (number), max_sum (number), c_index (number).",
    "Rank-bounded pairwise-distance validity index.")
add("fuzzy_c_means_partition", STD +
    "Run fuzzy c-means with c=3 and fuzzifier m=2. Initial centres are the z vectors of the first kept row (table order) of "
    "Adelie, Chinstrap and Gentoo respectively (clusters 1,2,3). Alternate membership update u_ik = (1/d_ik^2)/sum_j(1/d_ij^2) "
    "(if a distance is zero give that cluster membership 1) and centre update v_k = sum_i u_ik^2 z_i / sum_i u_ik^2 until the "
    "centres reach the fixed point (largest coordinate change below 1e-12), then recompute memberships. Return three rows in cluster "
    "order with keys cluster (integer), center_bill_length, center_bill_depth, center_flipper, center_mass (numbers, z units), "
    "membership_sum (number, sum_i u_ik), partition_coefficient (number, sum_ik u_ik^2 / n, same on every row).",
    "Soft partitional clustering with fuzzy memberships.")
add("density_peaks_clustering", INT +
    "Apply Rodriguez-Laio density peaks. Density rho_i = sum over j != i of exp(-(d_ij/0.5)^2). Order points by decreasing rho "
    "(ties by smaller id). For each point except the first, its parent is the nearest point among those earlier in this order and "
    "delta_i is that distance; for the first point delta is its largest distance to any point. Centres are the 3 points with the "
    "largest rho*delta (ties by smaller id). Processing points in density order, each non-centre takes the cluster of its parent "
    "(the first point is necessarily a centre). Return three rows ordered by decreasing rho*delta with keys center_id (integer), "
    "rho (number), delta (number), cluster_size (integer).",
    "Mode seeking via the density/separation decision graph.")
add("jarvis_patrick_shared_neighbors", INT +
    "Apply Jarvis-Patrick clustering: take each row's k=12 nearest other rows. Join two rows when each is in the other's list and "
    "their two lists have at least 6 rows in common. Clusters are the connected components. Return one row per cluster with at "
    "least 5 members, ordered by decreasing size then smallest member id, with keys smallest_id (integer), size (integer), "
    "total_clusters (integer, all components including small ones), points_in_small_clusters (integer, rows in components with "
    "fewer than 5 members).",
    "Shared-nearest-neighbour graph clustering.")
add("upgma_cophenetic_correlation", INT +
    "Take every 6th kept row (kept-row positions 0,6,12,... in table order). Run average-linkage (UPGMA) agglomeration where the "
    "cluster distance is the unweighted mean of all point-pair distances in u; at each step merge the closest pair, ties broken by "
    "the smaller of the two clusters' minimum ids, then the other minimum id. The cophenetic distance of two points is the height "
    "at which they first join. Compute the Pearson correlation between original and cophenetic distances over all unordered pairs. "
    "Return one row with keys points (integer), final_merge_height (number), second_last_merge_height (number), "
    "cophenetic_correlation (number).",
    "Measures how faithfully a dendrogram preserves dissimilarities.")
add("histogram_based_outlier_score",
    "Apply the histogram-based outlier score (HBOS) with 10 equal-width bins per variable between its minimum and maximum. "
    "To bin exactly, express bills in integer tenths of mm (flipper and mass are already integers); bin = min(9, floor(10*(v-min)/(max-min))) "
    "in integer arithmetic. The score of a row is sum over the four variables of -ln(count of its bin / n). Rank rows by "
    "decreasing score, which equals increasing product of the four bin counts; ties by smaller id. Return the top 6 rows with keys "
    "rank (integer), id (integer), score (number).",
    "Independence-assuming histogram density anomaly score.")
add("ecod_tail_probability_outliers",
    "Apply the ECOD anomaly detector to the four raw variables. For variable j, left_ij = #{x_j <= x_ij}/n and "
    "right_ij = #{x_j >= x_ij}/n. Skewness g_j = m3/m2^1.5 with central moments using denominator n. The automatic tail takes "
    "left if g_j < 0, else right. For each row compute three sums over variables of -ln(probability): left, right, automatic; "
    "the ECOD score is the largest of the three. Return the 6 highest-scoring rows (ties by smaller id) with keys rank (integer), "
    "id (integer), left_sum, right_sum, auto_sum, score (numbers).",
    "Parameter-free empirical-CDF tail anomaly detection.")
add("fast_angle_based_outlier_factor", INT +
    "Apply FastABOD with k=15. For row A take its 15 nearest other rows, excluding any at zero distance. For every unordered pair "
    "(B,C) of them let AB = u_B - u_A, AC = u_C - u_A, value v = <AB,AC>/(|AB|^2 |AC|^2) and weight w = 1/(|AB| |AC|). "
    "ABOF = sum(w v^2)/sum(w) - (sum(w v)/sum(w))^2. Small ABOF means outlying. Return the 6 rows with smallest ABOF (ties by "
    "smaller id) with keys rank (integer), id (integer), abof (number).",
    "Angle-variance outlier detection.")
add("pca_residual_q_statistic_control", STD +
    "Fit PCA to the correlation matrix and retain the 2 leading components. Q_i is the squared norm of the residual of z_i after "
    "projection onto them. With theta_r = sum of the r-th powers of the two discarded eigenvalues (r=1,2,3), "
    "h0 = 1 - 2 theta1 theta3/(3 theta2^2), compute the Jackson-Mudholkar limit "
    "Qlim = theta1*(c*sqrt(2 theta2 h0^2)/theta1 + 1 + theta2 h0 (h0-1)/theta1^2)^(1/h0) with c = 2.3263478740408408. "
    "Return one row with keys q_limit (number), exceedances (integer, count Q_i > Qlim), max_q (number), max_q_id (integer), "
    "mean_q (number).",
    "Squared prediction error monitoring with an analytic control limit.")
add("stahel_donoho_outlyingness",
    "Use only bill_length_mm and bill_depth_mm, each standardized (mean, sd with n-1) over the kept rows. Approximate "
    "Stahel-Donoho outlyingness with the 360 directions (cos t, sin t), t = pi*k/360, k=0..359. In each direction compute the "
    "projections p_i, their median M and MAD = median|p_i - M| (no consistency factor; median of an even count is the mean of the two "
    "middle values). The outlyingness of a row is the maximum over directions of |p_i - M|/MAD. Return the 6 most outlying rows "
    "(ties by smaller id) with keys rank (integer), id (integer), outlyingness (number).",
    "Projection-pursuit robust multivariate outlyingness.")
add("entropic_perplexity_affinities", STD +
    "Compute the t-SNE input affinities with perplexity 30: p(j|i) proportional to exp(-beta_i ||z_i-z_j||^2) for j != i, with "
    "beta_i > 0 solved to full precision so that the Shannon entropy (natural log) of p(.|i) equals ln 30. "
    "sigma_i = 1/sqrt(2 beta_i). Then P_ij = (p(j|i)+p(i|j))/(2n). Return three rows ordered by species with keys species (string), "
    "mean_sigma (number, average over rows of that species), same_species_mass (number, sum of P_ij over i of that species and j of "
    "the same species), total_mass (number, sum of P_ij over i of that species and all j).",
    "Adaptive-bandwidth neighbourhood affinities underlying stochastic neighbour embedding.")
add("fastica_tanh_component", STD +
    "Whiten with the symmetric (ZCA) inverse square root of the correlation matrix: y = R^(-1/2) z. Extract one independent "
    "component by FastICA fixed-point iteration with g=tanh: w_new = mean(y*g(w'y)) - mean(1 - g(w'y)^2) * w, normalized to unit "
    "length, starting at w=(1,0,0,0), iterating until 1-|w_new'w| < 1e-14 (running further iterations does not change the fixed point). Flip the sign so that the "
    "entry of w largest in absolute value is positive. For s = w'y return one row with keys w1, w2, w3, w4 (numbers), "
    "excess_kurtosis (number, mean(s^4)/mean(s^2)^2 - 3), skewness (number, mean(s^3)/mean(s^2)^1.5).",
    "Non-Gaussianity-maximizing independent component analysis.")
add("velicer_minimum_average_partial", STD +
    "Apply Velicer's original minimum average partial (MAP) test to the 4x4 correlation matrix R. For m = 0,1,2,3: let L hold the "
    "first m principal loadings (eigenvector times sqrt(eigenvalue), eigenvalues decreasing), C = R - L L', "
    "P = D^(-1/2) C D^(-1/2) with D = diag(C), and f_m = average of the squared off-diagonal entries of P. Return four rows ordered by "
    "m with keys components (integer, m), average_squared_partial (number), selected_components (integer, the m minimizing f_m).",
    "Partial-correlation rule for choosing the number of components.")
add("least_squares_cross_validation_bandwidth",
    "Choose a Gaussian KDE bandwidth for bill_length_mm by least-squares (unbiased) cross-validation: "
    "LSCV(h) = integral fhat_h^2 - (2/n) sum_i fhat_(-i,h)(x_i), computed exactly: the first term is "
    "(1/n^2) sum_i sum_j N(x_i - x_j; 0, 2h^2) including i=j, and fhat_(-i) averages N(x_i - x_j; 0, h^2) over the n-1 other rows. "
    "Evaluate h = k/20 for k = 10..80 and take the minimizer (smallest h on ties). Return one row with keys n (integer), "
    "best_h (number), best_lscv (number), lscv_at_h1 (number), lscv_at_h3 (number).",
    "Data-driven density bandwidth selection by unbiased risk estimation.")
add("knuth_optimal_bin_number",
    "Choose the number M of equal-width histogram bins for bill_length_mm (all species together, expressed as integer tenths of mm) by Knuth's Bayesian rule over "
    "M = 1..40. Bin = min(M-1, floor(M*(x-min)/(max-min))) in integer arithmetic. Log posterior = n ln M + lnGamma(M/2) - "
    "M lnGamma(1/2) - lnGamma(n + M/2) + sum_k lnGamma(n_k + 1/2). Return the 3 best M ordered by decreasing log posterior (ties by "
    "smaller M) with keys rank (integer), bins (integer), log_posterior (number), occupied_bins (integer).",
    "Marginal-likelihood selection of histogram resolution.")
add("kozachenko_leonenko_entropy", STD +
    "Estimate the differential entropy (nats) of the 4-dimensional standardized sample with the Kozachenko-Leonenko estimator with "
    "k=5: H = psi(n) - psi(k) + ln(V_4) + (4/n) sum_i ln(r_i), where r_i is the distance from row i to its 5th nearest other row, "
    "V_4 = pi^2/2 is the unit-ball volume and psi is the digamma function. Return one row with keys n (integer), entropy (number), "
    "gaussian_entropy (number, 0.5 ln((2 pi e)^4 det R) with R the correlation matrix), negentropy (number, gaussian_entropy - entropy).",
    "Nearest-neighbour nonparametric entropy estimation.")
add("sinkhorn_entropic_transport",
    "Standardize bill_length_mm and bill_depth_mm over all kept rows (sd with n-1). Compute entropy-regularized optimal transport "
    "from the Adelie points to the Chinstrap points, uniform weights, cost C = squared Euclidean distance, regularization eps = 1: "
    "the plan is P = diag(u) K diag(v), K = exp(-C/eps), with both marginals matched exactly (iterate Sinkhorn to convergence, "
    "marginal error below 1e-13). Return one row with keys transport_cost (number, sum P*C), plan_entropy (number, -sum P ln P), "
    "regularized_objective (number, transport_cost - eps*plan_entropy), max_plan_entry (number).",
    "Entropically regularized Kantorovich transport.")
add("bures_wasserstein_gaussian_distance", STD +
    "Model each species as a Gaussian with its mean and sample covariance (n_c-1) of z. For every species pair compute the "
    "2-Wasserstein distance: W2^2 = ||m1-m2||^2 + trace(S1 + S2 - 2 (S1^(1/2) S2 S1^(1/2))^(1/2)). Return three rows ordered by "
    "(first, second) species names alphabetically, first < second, with keys first (string), second (string), mean_part (number, "
    "||m1-m2||^2), covariance_part (number, the trace term), w2 (number, square root of the sum).",
    "Closed-form optimal transport metric between Gaussians.")
add("soft_impute_nuclear_norm", MASK +
    "Standardize each column using only its observed values (mean, sd with count-1). Solve the SoftImpute problem "
    "min_M 0.5*sum over observed (X-M)^2 + 5*nuclear_norm(M) by iterating: fill hidden entries with the current M (initially 0), "
    "take the SVD of the filled n x 4 matrix, subtract 5 from each singular value, truncate at 0, and rebuild M; iterate to the fixed "
    "point (largest change below 1e-12). Return one row with keys hidden (integer), rank (integer, singular values of M above 1e-6), "
    "nuclear_norm (number), hidden_rmse (number, between M and the true standardized values, using the same column mean and sd, over "
    "hidden entries).",
    "Convex low-rank matrix completion.")
add("gaussian_em_missing_data", MASK +
    "Assume the four raw variables are jointly multivariate normal and compute the maximum-likelihood mean and covariance from the "
    "incomplete data by the EM algorithm (E-step includes the conditional covariance of hidden values; M-step divides by n), "
    "iterated to convergence (relative change of all parameters below 1e-13). Return four rows in variable order with keys variable "
    "(string), mean (number), variance (number), imputation_rmse (number, between the conditional means at convergence and the true "
    "values for that variable's hidden entries).",
    "Likelihood-based inference with ignorable missingness.")
add("knn_gower_distance_imputation", MASK +
    "Impute each hidden value by weighted k-nearest-neighbour imputation with the Gower distance. Donors are rows with no hidden "
    "value. For a recipient, d = average over its three observed variables of |difference|/range, where range is max-min of the "
    "observed values of that variable. Take the 7 nearest donors (compare d rounded to 12 decimals, ties by smaller id) and impute "
    "sum(w x)/sum(w) with w = 1/(d + 0.001). Return four rows in variable order with keys variable (string), hidden (integer), "
    "mean_imputed (number), mae (number, mean absolute error against the true values).",
    "Donor-based nonparametric imputation under a range-normalized dissimilarity.")


def jacobi(A):
    n = len(A)
    A = [r[:] for r in A]
    V = [[float(i == j) for j in range(n)] for i in range(n)]
    for _ in range(60):
        if sum(A[i][j] ** 2 for i in range(n) for j in range(n) if i != j) < 1e-28 * sum(A[i][i] ** 2 for i in range(n)):
            break
        for p in range(n):
            for q in range(p + 1, n):
                if A[p][q] == 0:
                    continue
                th = 0.5 * (A[q][q] - A[p][p]) / A[p][q]
                t = (1 if th >= 0 else -1) / (abs(th) + sqrt(th * th + 1))
                c = 1 / sqrt(t * t + 1)
                s = t * c
                for M in (A, V):
                    for r in M:
                        a, b = r[p], r[q]
                        r[p], r[q] = c * a - s * b, s * a + c * b
                a, b = A[p], A[q]
                A[p], A[q] = [c * x - s * y for x, y in zip(a, b)], [s * x + c * y for x, y in zip(a, b)]
    order = sorted(range(n), key=lambda i: -A[i][i])
    return [A[i][i] for i in order], [[V[r][i] for r in range(n)] for i in order]


def fun(A, f):
    w, V = jacobi(A)
    n = len(A)
    return [[sum(f(w[k]) * V[k][i] * V[k][j] for k in range(n)) for j in range(n)] for i in range(n)]


def mul(A, B):
    return [[sum(a * b for a, b in zip(r, c)) for c in zip(*B)] for r in A]


def mean(x):
    return fsum(x) / len(x)


def sd(x):
    m = mean(x)
    return sqrt(fsum((v - m) ** 2 for v in x) / (len(x) - 1))


def cov(X, div=1):
    m = [mean(c) for c in zip(*X)]
    p = len(m)
    return [[fsum((r[i] - m[i]) * (r[j] - m[j]) for r in X) / (len(X) - div) for j in range(p)] for i in range(p)]


def standardize(X):
    cols = list(zip(*X))
    m = [mean(c) for c in cols]
    s = [sd(c) for c in cols]
    return [[(v - a) / b for v, a, b in zip(r, m, s)] for r in X]


def median(x):
    s = sorted(x)
    n = len(s)
    return (s[(n - 1) // 2] + s[n // 2]) / 2


def solve(A, B):
    n = len(A)
    M = [A[i][:] + B[i][:] for i in range(n)]
    for c in range(n):
        for r in range(n):
            if r != c:
                f = M[r][c] / M[c][c]
                M[r] = [a - f * b for a, b in zip(M[r], M[c])]
    return [[v / M[i][i] for v in M[i][n:]] for i in range(n)]


def digamma_int(n):
    return -0.5772156649015328606 + fsum(1 / k for k in range(1, n))


def reference(method, rows):
    kept = [(i + 1, r) for i, r in enumerate(rows) if all(r[c] != "NA" for c in COLS)]
    ids = [i for i, _ in kept]
    sp = [r["species"] for _, r in kept]
    X = [[float(r[c]) for c in COLS] for _, r in kept]
    n = len(X)
    Z = standardize(X)
    A = [[round(150 * x[0]), round(450 * x[1]), round(60 * x[2]), round(x[3])] for x in X]
    U = [[v / 1000 for v in a] for a in A]
    groups = {s: [i for i in range(n) if sp[i] == s] for s in SPECIES}
    cents = {s: [mean(c) for c in zip(*(Z[i] for i in groups[s]))] for s in SPECIES}

    def q(i, j):
        return sum((a - b) ** 2 for a, b in zip(A[i], A[j]))

    def neighbours(i, k, nonzero=False):
        c = sorted((q(i, j), ids[j], j) for j in range(n) if j != i and (not nonzero or q(i, j) > 0))
        return [t[2] for t in c[:k]]

    if method == "calinski_harabasz_index":
        g = [mean(c) for c in zip(*Z)]
        B = fsum(len(groups[s]) * dist(cents[s], g) ** 2 for s in SPECIES)
        W = fsum(dist(Z[i], cents[sp[i]]) ** 2 for i in range(n))
        return [{"n": n, "between_ss": B, "within_ss": W, "calinski_harabasz": (B / 2) / (W / (n - 3))}]
    if method == "davies_bouldin_index":
        S = {s: mean([dist(Z[i], cents[s]) for i in groups[s]]) for s in SPECIES}
        D = {s: max((S[s] + S[t]) / dist(cents[s], cents[t]) for t in SPECIES if t != s) for s in SPECIES}
        return [{"species": s, "scatter": S[s], "worst_ratio": D[s], "davies_bouldin": mean(list(D.values()))} for s in SPECIES]
    if method in ("dunn_separation_index", "hubert_levin_c_index"):
        pairs = [(dist(Z[i], Z[j]), sp[i] == sp[j]) for i in range(n) for j in range(i + 1, n)]
        if method == "dunn_separation_index":
            a = min(d for d, s in pairs if not s)
            b = max(d for d, s in pairs if s)
            return [{"min_between_distance": a, "max_diameter": b, "dunn_index": a / b}]
        w = [d for d, s in pairs if s]
        alld = sorted(d for d, _ in pairs)
        S, lo, hi = fsum(w), fsum(alld[:len(w)]), fsum(alld[-len(w):])
        return [{"within_pairs": len(w), "within_sum": S, "min_sum": lo, "max_sum": hi, "c_index": (S - lo) / (hi - lo)}]
    if method == "fuzzy_c_means_partition":
        V = [Z[groups[s][0]][:] for s in SPECIES]

        def memb():
            out = []
            for z in Z:
                d = [sum((a - b) ** 2 for a, b in zip(z, v)) for v in V]
                if min(d) == 0:
                    out.append([float(x == 0) for x in d])
                else:
                    t = sum(1 / x for x in d)
                    out.append([1 / x / t for x in d])
            return out
        for _ in range(1000):
            M = memb()
            new = []
            for k in range(3):
                w = [m[k] ** 2 for m in M]
                t = fsum(w)
                new.append([fsum(a * z[j] for a, z in zip(w, Z)) / t for j in range(4)])
            change = max(abs(a - b) for r, s in zip(new, V) for a, b in zip(r, s))
            V = new
            if change < 1e-12:
                break
        M = memb()
        pc = fsum(v * v for m in M for v in m) / n
        return [{"cluster": k + 1, "center_bill_length": V[k][0], "center_bill_depth": V[k][1], "center_flipper": V[k][2],
                 "center_mass": V[k][3], "membership_sum": fsum(m[k] for m in M), "partition_coefficient": pc} for k in range(3)]
    if method == "density_peaks_clustering":
        D = [[sqrt(q(i, j)) / 1000 for j in range(n)] for i in range(n)]
        rho = [fsum(exp(-(D[i][j] / 0.5) ** 2) for j in range(n) if j != i) for i in range(n)]
        order = sorted(range(n), key=lambda i: (-rho[i], ids[i]))
        delta = [0.0] * n
        parent = [None] * n
        delta[order[0]] = max(D[order[0]])
        for t, i in enumerate(order[1:], 1):
            j = min(order[:t], key=lambda j: (q(i, j), ids[j]))
            parent[i], delta[i] = j, D[i][j]
        centres = sorted(range(n), key=lambda i: (-rho[i] * delta[i], ids[i]))[:3]
        lab = {c: c for c in centres}
        for i in order:
            if i not in lab:
                lab[i] = lab[parent[i]]
        return [{"center_id": ids[c], "rho": rho[c], "delta": delta[c], "cluster_size": sum(v == c for v in lab.values())} for c in centres]
    if method == "jarvis_patrick_shared_neighbors":
        N = [set(neighbours(i, 12)) for i in range(n)]
        root = list(range(n))

        def find(i):
            while root[i] != i:
                root[i] = root[root[i]]
                i = root[i]
            return i
        for i in range(n):
            for j in N[i]:
                if i in N[j] and len(N[i] & N[j]) >= 6:
                    root[find(i)] = find(j)
        comp = {}
        for i in range(n):
            comp.setdefault(find(i), []).append(ids[i])
        c = list(comp.values())
        small = sum(len(v) for v in c if len(v) < 5)
        return [{"smallest_id": min(v), "size": len(v), "total_clusters": len(c), "points_in_small_clusters": small}
                for v in sorted(c, key=lambda v: (-len(v), min(v))) if len(v) >= 5]
    if method == "upgma_cophenetic_correlation":
        S = list(range(0, n, 6))
        m = len(S)
        D = [[sqrt(q(i, j)) / 1000 for j in S] for i in S]
        cl = {i: [i] for i in range(m)}
        dd = {(i, j): D[i][j] for i in range(m) for j in range(i + 1, m)}
        coph = {}
        heights = []
        while len(cl) > 1:
            (a, b), h = min(dd.items(), key=lambda t: (t[1], t[0]))
            heights.append(h)
            for i in cl[a]:
                for j in cl[b]:
                    coph[tuple(sorted((i, j)))] = h
            cl[a] = cl[a] + cl.pop(b)
            dd = {k: v for k, v in dd.items() if b not in k and a not in k} | {
                tuple(sorted((a, c))): fsum(D[i][j] for i in cl[a] for j in cl[c]) / (len(cl[a]) * len(cl[c]))
                for c in cl if c != a}
        keys = sorted(coph)
        x = [D[i][j] for i, j in keys]
        y = [coph[k] for k in keys]
        mx, my = mean(x), mean(y)
        r = fsum((a - mx) * (b - my) for a, b in zip(x, y)) / sqrt(fsum((a - mx) ** 2 for a in x) * fsum((b - my) ** 2 for b in y))
        return [{"points": m, "final_merge_height": heights[-1], "second_last_merge_height": heights[-2], "cophenetic_correlation": r}]
    if method == "histogram_based_outlier_score":
        cols = [[round(x[j] * (10 if j < 2 else 1)) for x in X] for j in range(4)]
        prod = [1] * n
        sc = [[] for _ in range(n)]
        for c in cols:
            lo, hi = min(c), max(c)
            b = [min(9, 10 * (v - lo) // (hi - lo)) for v in c]
            for i in range(n):
                k = b.count(b[i])
                prod[i] *= k
                sc[i].append(-log(k / n))
        top = sorted(range(n), key=lambda i: (prod[i], ids[i]))[:6]
        return [{"rank": r + 1, "id": ids[i], "score": fsum(sc[i])} for r, i in enumerate(top)]
    if method == "ecod_tail_probability_outliers":
        L = [[] for _ in range(n)]
        R = [[] for _ in range(n)]
        Au = [[] for _ in range(n)]
        for c in zip(*X):
            m = mean(c)
            g = mean([(v - m) ** 3 for v in c]) / mean([(v - m) ** 2 for v in c]) ** 1.5
            for i, v in enumerate(c):
                a = -log(sum(w <= v for w in c) / n)
                b = -log(sum(w >= v for w in c) / n)
                L[i].append(a)
                R[i].append(b)
                Au[i].append(a if g < 0 else b)
        S = [(fsum(L[i]), fsum(R[i]), fsum(Au[i])) for i in range(n)]
        top = sorted(range(n), key=lambda i: (-round(max(S[i]), 10), ids[i]))[:6]
        return [{"rank": r + 1, "id": ids[i], "left_sum": S[i][0], "right_sum": S[i][1], "auto_sum": S[i][2], "score": max(S[i])}
                for r, i in enumerate(top)]
    if method == "fast_angle_based_outlier_factor":
        out = []
        for i in range(n):
            V = [[(a - b) / 1000 for a, b in zip(A[j], A[i])] for j in neighbours(i, 15, True)]
            S = [sum(a * a for a in v) for v in V]
            ws, wv, wv2 = [], [], []
            for a in range(15):
                for b in range(a + 1, 15):
                    v = sum(x * y for x, y in zip(V[a], V[b])) / (S[a] * S[b])
                    w = 1 / sqrt(S[a] * S[b])
                    ws.append(w)
                    wv.append(w * v)
                    wv2.append(w * v * v)
            t = fsum(ws)
            out.append((fsum(wv2) / t - (fsum(wv) / t) ** 2, ids[i]))
        return [{"rank": r + 1, "id": i, "abof": v} for r, (v, i) in enumerate(sorted(out)[:6])]
    if method == "pca_residual_q_statistic_control":
        w, V = jacobi(cov(Z))
        Q = [fsum(sum(a * b for a, b in zip(z, V[k])) ** 2 for k in (2, 3)) for z in Z]
        t1, t2, t3 = (w[2] ** r + w[3] ** r for r in (1, 2, 3))
        h = 1 - 2 * t1 * t3 / (3 * t2 * t2)
        lim = t1 * (2.3263478740408408 * sqrt(2 * t2 * h * h) / t1 + 1 + t2 * h * (h - 1) / t1 ** 2) ** (1 / h)
        i = max(range(n), key=Q.__getitem__)
        return [{"q_limit": lim, "exceedances": sum(v > lim for v in Q), "max_q": Q[i], "max_q_id": ids[i], "mean_q": mean(Q)}]
    if method == "stahel_donoho_outlyingness":
        Y = standardize([x[:2] for x in X])
        out = [0.0] * n
        for k in range(360):
            c, s = cos(pi * k / 360), sin(pi * k / 360)
            p = [c * a + s * b for a, b in Y]
            M = median(p)
            mad = median([abs(v - M) for v in p])
            out = [max(o, abs(v - M) / mad) for o, v in zip(out, p)]
        top = sorted(range(n), key=lambda i: (-out[i], ids[i]))[:6]
        return [{"rank": r + 1, "id": ids[i], "outlyingness": out[i]} for r, i in enumerate(top)]
    if method == "entropic_perplexity_affinities":
        P = []
        sig = []
        target = log(30)
        for i in range(n):
            d = [sum((a - b) ** 2 for a, b in zip(Z[i], Z[j])) for j in range(n) if j != i]
            m = min(d)
            d = [v - m for v in d]
            lo, hi, beta = 0.0, None, 1.0
            for _ in range(100):
                e = [exp(-beta * v) for v in d]
                t = sum(e)
                H = log(t) + beta * sum(a * b for a, b in zip(d, e)) / t
                if abs(H - target) < 1e-13:
                    break
                if H > target:
                    lo = beta
                    beta = beta * 2 if hi is None else (lo + hi) / 2
                else:
                    hi = beta
                    beta = (lo + hi) / 2
            e = [exp(-beta * v) for v in d]
            t = fsum(e)
            row = [v / t for v in e]
            row.insert(i, 0.0)
            P.append(row)
            sig.append(1 / sqrt(2 * beta))
        out = []
        for s in SPECIES:
            g = groups[s]
            out.append({"species": s, "mean_sigma": mean([sig[i] for i in g]),
                        "same_species_mass": fsum((P[i][j] + P[j][i]) / (2 * n) for i in g for j in g),
                        "total_mass": fsum((P[i][j] + P[j][i]) / (2 * n) for i in g for j in range(n))})
        return out
    if method == "fastica_tanh_component":
        W = fun(cov(Z), lambda v: 1 / sqrt(v))
        Y = mul(Z, W)
        w = [1.0, 0, 0, 0]
        extra = 0
        for _ in range(2000):
            s = [sum(a * b for a, b in zip(w, y)) for y in Y]
            g = [tanh(v) for v in s]
            d = fsum(1 - v * v for v in g) / n
            new = [fsum(y[j] * v for y, v in zip(Y, g)) / n - d * w[j] for j in range(4)]
            nm = sqrt(sum(v * v for v in new))
            new = [v / nm for v in new]
            conv = 1 - abs(sum(a * b for a, b in zip(new, w))) < 1e-14
            w = new
            extra += conv
            if extra > 25:
                break
        if max(w, key=abs) < 0:
            w = [-v for v in w]
        s = [sum(a * b for a, b in zip(w, y)) for y in Y]
        m2, m3, m4 = (fsum(v ** r for v in s) / n for r in (2, 3, 4))
        return [{"w1": w[0], "w2": w[1], "w3": w[2], "w4": w[3], "excess_kurtosis": m4 / m2 ** 2 - 3, "skewness": m3 / m2 ** 1.5}]
    if method == "velicer_minimum_average_partial":
        R = cov(Z)
        w, V = jacobi(R)
        f = []
        for m in range(4):
            C = [[R[i][j] - sum(w[k] * V[k][i] * V[k][j] for k in range(m)) for j in range(4)] for i in range(4)]
            f.append(fsum(C[i][j] ** 2 / (C[i][i] * C[j][j]) for i in range(4) for j in range(4) if i != j) / 12)
        best = f.index(min(f))
        return [{"components": m, "average_squared_partial": f[m], "selected_components": best} for m in range(4)]
    if method == "least_squares_cross_validation_bandwidth":
        x = [r[0] for r in X]
        counts = {}
        for a in x:
            for b in x:
                d = round(abs(a - b) * 10)
                counts[d] = counts.get(d, 0) + 1

        def score(h):
            def tot(s):
                return fsum(c * exp(-0.5 * (d / 10 / s) ** 2) for d, c in counts.items()) / (s * sqrt(2 * pi))
            return tot(h * sqrt(2)) / n ** 2 - 2 * (tot(h) - n / (h * sqrt(2 * pi))) / (n * (n - 1))
        best = min(range(10, 81), key=lambda k: score(k / 20))
        return [{"n": n, "best_h": best / 20, "best_lscv": score(best / 20), "lscv_at_h1": score(1.0), "lscv_at_h3": score(3.0)}]
    if method == "knuth_optimal_bin_number":
        x = [round(10 * r[0]) for r in X]
        lo, hi = min(x), max(x)
        out = []
        for M in range(1, 41):
            c = [0] * M
            for v in x:
                c[min(M - 1, M * (v - lo) // (hi - lo))] += 1
            lp = n * log(M) + lgamma(M / 2) - M * lgamma(0.5) - lgamma(n + M / 2) + fsum(lgamma(k + 0.5) for k in c)
            out.append((-lp, M, sum(k > 0 for k in c)))
        return [{"rank": r + 1, "bins": M, "log_posterior": -v, "occupied_bins": o} for r, (v, M, o) in enumerate(sorted(out)[:3])]
    if method == "kozachenko_leonenko_entropy":
        s = fsum(log(sorted(dist(Z[i], Z[j]) for j in range(n) if j != i)[4]) for i in range(n))
        H = digamma_int(n) - digamma_int(5) + log(pi ** 2 / 2) + 4 * s / n
        w, _ = jacobi(cov(Z))
        G = 0.5 * (4 * (log(2 * pi) + 1) + fsum(log(v) for v in w))
        return [{"n": n, "entropy": H, "gaussian_entropy": G, "negentropy": G - H}]
    if method == "sinkhorn_entropic_transport":
        Y = standardize([x[:2] for x in X])
        P1 = [Y[i] for i in groups["Adelie"]]
        P2 = [Y[i] for i in groups["Chinstrap"]]
        a, b = 1 / len(P1), 1 / len(P2)
        C = [[dist(p, r) ** 2 for r in P2] for p in P1]
        K = [[exp(-c) for c in r] for r in C]
        KT = list(zip(*K))
        v = [1.0] * len(P2)
        for it in range(20000):
            u = [a / sum(k * w for k, w in zip(r, v)) for r in K]
            col = [sum(k * w for k, w in zip(r, u)) for r in KT]
            err = max(abs(x * y - b) for x, y in zip(v, col))
            v = [b / y for y in col]
            if err < 1e-14:
                break
        P = [[u[i] * K[i][j] * v[j] for j in range(len(P2))] for i in range(len(P1))]
        cost = fsum(P[i][j] * C[i][j] for i in range(len(P1)) for j in range(len(P2)))
        H = -fsum(p * log(p) for r in P for p in r if p > 0)
        return [{"transport_cost": cost, "plan_entropy": H, "regularized_objective": cost - H, "max_plan_entry": max(map(max, P))}]
    if method == "bures_wasserstein_gaussian_distance":
        out = []
        for a, b in (("Adelie", "Chinstrap"), ("Adelie", "Gentoo"), ("Chinstrap", "Gentoo")):
            S1, S2 = (cov([Z[i] for i in groups[s]]) for s in (a, b))
            r = fun(S1, sqrt)
            w, _ = jacobi(mul(mul(r, S2), r))
            m = dist(cents[a], cents[b]) ** 2
            t = fsum(S1[i][i] + S2[i][i] for i in range(4)) - 2 * fsum(sqrt(v) for v in w)
            out.append({"first": a, "second": b, "mean_part": m, "covariance_part": t, "w2": sqrt(m + t)})
        return out
    hidden = {i: (i // 5) % 4 for i in range(0, n, 5)}
    obs = [[X[i][j] for i in range(n) if hidden.get(i) != j] for j in range(4)]
    if method == "soft_impute_nuclear_norm":
        m = [mean(c) for c in obs]
        s = [sd(c) for c in obs]
        T = [[(x[j] - m[j]) / s[j] for j in range(4)] for x in X]
        M = [[0.0] * 4 for _ in range(n)]
        for _ in range(1000):
            F = [[M[i][j] if hidden.get(i) == j else T[i][j] for j in range(4)] for i in range(n)]
            FT = list(zip(*F))
            G = [[fsum(a * b for a, b in zip(c, d)) for d in FT] for c in FT]
            w, V = jacobi(G)
            sv = [sqrt(v) for v in w]
            H = [[sum(max(sv[k] - 5, 0) / sv[k] * V[k][i] * V[k][j] for k in range(4)) for j in range(4)] for i in range(4)]
            new = mul(F, H)
            ch = max(abs(a - b) for r, t in zip(new, M) for a, b in zip(r, t))
            M = new
            if ch < 1e-12:
                break
        sh = [max(v - 5, 0) for v in sv]
        return [{"hidden": len(hidden), "rank": sum(v > 1e-6 for v in sh), "nuclear_norm": fsum(sh),
                 "hidden_rmse": sqrt(mean([(M[i][j] - T[i][j]) ** 2 for i, j in hidden.items()]))}]
    if method == "gaussian_em_missing_data":
        mu = [mean(c) for c in obs]
        S = [[sd(obs[i]) ** 2 if i == j else 0.0 for j in range(4)] for i in range(4)]
        for _ in range(2000):
            reg = {}
            for j in range(4):
                o = [k for k in range(4) if k != j]
                b = [r[0] for r in solve([[S[a][c] for c in o] for a in o], [[S[a][j]] for a in o])]
                reg[j] = (o, b, S[j][j] - sum(v * S[a][j] for v, a in zip(b, o)))
            F = [x[:] for x in X]
            extra = [0.0] * 4
            for i, j in hidden.items():
                o, b, rv = reg[j]
                F[i][j] = mu[j] + sum(v * (X[i][a] - mu[a]) for v, a in zip(b, o))
                extra[j] += rv
            new_mu = [mean(c) for c in zip(*F)]
            new = cov(F, 0)
            for j in range(4):
                new[j][j] += extra[j] / n
            ch = max([abs(a - b) / abs(a) for a, b in zip(new_mu, mu)] +
                     [abs(new[i][j] - S[i][j]) / sqrt(new[i][i] * new[j][j]) for i in range(4) for j in range(4)])
            mu, S = new_mu, new
            if ch < 1e-13:
                break
        return [{"variable": COLS[j], "mean": mu[j], "variance": S[j][j],
                 "imputation_rmse": sqrt(mean([(F[i][k] - X[i][k]) ** 2 for i, k in hidden.items() if k == j]))} for j in range(4)]
    if method == "knn_gower_distance_imputation":
        rng = [max(c) - min(c) for c in obs]
        imp = {}
        for i, j in hidden.items():
            c = []
            for k in range(n):
                if k not in hidden:
                    d = sum(abs(X[i][a] - X[k][a]) / rng[a] for a in range(4) if a != j) / 3
                    c.append((round(d, 12), ids[k], d, X[k][j]))
            top = sorted(c)[:7]
            imp[i] = fsum(t[3] / (t[2] + 0.001) for t in top) / fsum(1 / (t[2] + 0.001) for t in top)
        out = []
        for j in range(4):
            h = [i for i, k in hidden.items() if k == j]
            out.append({"variable": COLS[j], "hidden": len(h), "mean_imputed": mean([imp[i] for i in h]),
                        "mae": mean([abs(imp[i] - X[i][j]) for i in h])})
        return out
    raise ValueError(method)
