"""Biological morphometrics and ecology tasks on the Palmer penguins data."""
from math import atan2, comb, degrees, erf, exp, fsum, log, log10, pi, sqrt

TRAITS = ["bill_length_mm", "bill_depth_mm", "flipper_length_mm", "body_mass_g"]
SPECIES = ["Adelie", "Chinstrap", "Gentoo"]
PAIRS = [("Adelie", "Chinstrap"), ("Adelie", "Gentoo"), ("Chinstrap", "Gentoo")]
ISLANDS = ["Biscoe", "Dream", "Torgersen"]
CC = " Use only rows in which {} not the string NA."
ALL4 = CC.format("bill_length_mm, bill_depth_mm, flipper_length_mm and body_mass_g are all")
SPO = " Output one row per species in the order Adelie, Chinstrap, Gentoo, with key species (string)"
PRO = (" Output one row per unordered species pair in the order (Adelie, Chinstrap), (Adelie, Gentoo), "
       "(Chinstrap, Gentoo), with keys species_a and species_b (strings, in that order)")


def case(question, why):
    return {"data": "penguins", "question": question, "why": why}


CASES = {
    "standardized_major_axis_allometry": case(
        "Fit the static allometry of body mass on flipper length for each species by standardized major axis (SMA) regression of y=log10(body_mass_g) on x=log10(flipper_length_mm)."
        + CC.format("flipper_length_mm and body_mass_g are both") +
        " slope = sign(r)*s_y/s_x, intercept = mean(y)-slope*mean(x). Confidence limits use B = F*(1-r^2)/(n-2) with the fixed critical value F=3.9: slope_lower = slope*(sqrt(B+1)-sqrt(B)), slope_upper = slope*(sqrt(B+1)+sqrt(B))."
        + SPO + ", n (integer), slope, intercept, slope_lower, slope_upper (numbers).",
        "SMA is the symmetric line-fitting method used for allometric scaling when both variables vary."),
    "warton_weber_common_sma_slope": case(
        "Estimate the common standardized-major-axis slope of y=log10(body_mass_g) on x=log10(flipper_length_mm) shared by the three species (Warton-Weber likelihood ratio method)."
        + CC.format("flipper_length_mm and body_mass_g are both") +
        " For species i and a trial slope b>0, let r_i(b) be the Pearson correlation between u=y-b*x and v=y+b*x within that species. Define S(b) = -sum_i (n_i-2.5)*ln(1-r_i(b)^2). The common slope b_c is the minimizer of S over b>0 (solve S'(b)=0 to full double precision; it lies between the smallest and largest species SMA slopes s_y/s_x). "
        "Output one row with keys common_slope (number), lr_statistic (number, S(b_c)), degrees_of_freedom (integer, number of species minus 1).",
        "Likelihood ratio test of homogeneity of SMA slopes, which differs from ANCOVA slope tests."),
    "mosimann_log_shape_ratios": case(
        "Apply Mosimann's geometric-mean size correction." + ALL4 +
        " Transform body mass to its cube root so all four measurements are linear dimensions. For each individual, size is the geometric mean of bill_length_mm, bill_depth_mm, flipper_length_mm and body_mass_g^(1/3), and each shape variable is ln(measurement/size)."
        + SPO + ", n (integer), mean_size (arithmetic mean of individual sizes), shape_bill_length, shape_bill_depth, shape_flipper, shape_mass (species means of the log shape ratios; numbers).",
        "Log shape ratios separate isometric size from shape without regression."),
    "burnaby_size_projection_distances": case(
        "Perform Burnaby's size correction." + ALL4 +
        " Take natural logs of the four measurements (body mass in g, not transformed otherwise). Compute the pooled within-species covariance matrix (sum of within-species cross-product deviations divided by N-3). Let v be its unit-length leading eigenvector. Project every log observation with P = I - v v^T, then compute the species centroids of the projected data."
        + PRO + " and distance (number, Euclidean distance between projected centroids).",
        "Burnaby projects data orthogonally to the within-group growth vector before comparing groups."),
    "jolicoeur_multivariate_allometry": case(
        "Compute Jolicoeur's multivariate allometry coefficients for each species." + ALL4 +
        " For each species take natural logs of bill_length_mm, bill_depth_mm, flipper_length_mm and body_mass_g^(1/3), form the sample covariance matrix (denominator n-1), and take its unit leading eigenvector v oriented so the sum of its entries is positive. The allometry coefficient of trait j is v_j*sqrt(4) (isometry equals 1). Also report the angle in degrees between v and the isometric vector (1,1,1,1)/2."
        + SPO + ", coef_bill_length, coef_bill_depth, coef_flipper, coef_mass, isometry_angle_deg (numbers).",
        "PC1 of log measurements as a multivariate generalization of allometric exponents."),
    "peig_green_scaled_mass_index": case(
        "Compute the Peig-Green scaled mass index of body condition." + CC.format("flipper_length_mm, body_mass_g and sex are all") +
        " Within each species (both sexes pooled), b_SMA = s(ln mass)/s(ln flipper) (sample standard deviations; the correlation is positive) and L0 is the arithmetic mean flipper length. Each bird's index is mass*(L0/flipper)^b_SMA, in grams. "
        "Output one row per species and sex, species in the order Adelie, Chinstrap, Gentoo and within species female then male, with keys species, sex (strings), exponent (number, b_SMA of the species), mean_smi (number).",
        "Condition index that standardizes mass to a common length using the SMA scaling exponent."),
    "lovich_gibbons_dimorphism_index": case(
        "Compute the Lovich-Gibbons sexual size dimorphism index for each species and each of the four traits." + CC.format("sex and the four measurements are all") +
        " With female mean F and male mean M of a trait, if F >= M then SDI = F/M - 1; otherwise SDI = -(M/F - 1) (positive means female larger)."
        + SPO + ", sdi_bill_length, sdi_bill_depth, sdi_flipper, sdi_mass (numbers).",
        "Symmetric, signed ratio index of sexual size dimorphism."),
    "chakraborty_majumder_sex_overlap": case(
        "Quantify sexual dimorphism of body mass by the Chakraborty-Majumder overlap of fitted normal densities." + CC.format("sex and body_mass_g are both") +
        " For each species fit a normal density to each sex using the sample mean and sample standard deviation (n-1). The overlap O is the exact integral over the real line of min(f_female(x), f_male(x)), obtained from the intersection point(s) of the two densities and normal cumulative distribution functions (unequal variances). The dimorphism index is D = 1 - O."
        + SPO + ", overlap (number), dimorphism (number).",
        "Distribution-overlap measure of dimorphism that accounts for variances, not only means."),
    "smith_ft_niche_breadth": case(
        "Compute Smith's FT niche breadth of each species over body-mass resource classes." + CC.format("body_mass_g is") +
        " The resource class of a bird is floor(body_mass_g/500). p_j is the proportion of the species' birds in class j and a_j is the proportion of all birds (all species) in class j. FT = sum_j sqrt(p_j*a_j) over all classes."
        + SPO + ", ft (number), classes_used (integer, number of classes with p_j>0).",
        "Niche breadth weighted by resource availability, robust to rare resources."),
    "pianka_niche_overlap": case(
        "Compute Pianka's symmetric niche overlap between species using body-mass resource classes." + CC.format("body_mass_g is") +
        " The class is floor(body_mass_g/500) and p_ij is the proportion of species i in class j. O_ik = sum_j p_ij p_kj / sqrt(sum_j p_ij^2 * sum_j p_kj^2)."
        + PRO + " and overlap (number).",
        "Cosine-type resource-use overlap index from community ecology."),
    "schoener_d_kernel_overlap": case(
        "Compute Schoener's D niche overlap on the bill-depth axis from kernel densities." + CC.format("bill_depth_mm is") +
        " For each species build a Gaussian kernel density with bandwidth h = 1.06*s*n^(-1/5) (s sample standard deviation). Evaluate it on the 201 equally spaced points 11.0, 11.065, ..., 24.0 (point k = 11 + 13*k/200, k=0..200) and divide the values by their sum to get probabilities z. D = 1 - 0.5*sum_k |z_ik - z_jk|."
        + PRO + " and schoener_d (number).",
        "Environmental-niche overlap statistic computed from gridded occupancy densities."),
    "hurlbert_rarefaction_flipper_morphotypes": case(
        "Compare morphotype richness among species by Hurlbert's individual-based rarefaction. A morphotype is a distinct flipper_length_mm value."
        + CC.format("flipper_length_mm is") +
        " For a species with N birds and N_i birds of morphotype i, the expected number of morphotypes in a random subsample of m=50 birds without replacement is E = sum_i [1 - C(N-N_i, m)/C(N, m)], with C(a,m)=0 if a<m."
        + SPO + ", n (integer), observed_morphotypes (integer), expected_at_50 (number).",
        "Rarefaction removes the sample-size dependence of richness."),
    "mao_tau_sample_rarefaction": case(
        "Compute the sample-based (Mao Tau, Colwell et al. 2004) rarefaction curve of species richness, where each sampling unit is one flipper-length class floor(flipper_length_mm/3) that contains at least one bird."
        + CC.format("flipper_length_mm is") +
        " With H sampling units and Y_i the number of units in which species i occurs, tau(h) = S_obs - sum_i C(H-Y_i, h)/C(H, h), with C(a,h)=0 if a<h. "
        "Output rows for h = 1, 2, 4, 8 in that order with keys h (integer), total_units (integer, H), expected_species (number).",
        "Analytical incidence-based accumulation curve."),
    "jost_hill_beta_diversity": case(
        "Partition species diversity among the three islands with Jost's multiplicative Hill-number decomposition using equal island weights. Use all rows (species and island are never missing). With p_ij the proportion of species i on island j, gamma diversity of order q is the Hill number of the averaged proportions pbar_i = mean_j p_ij. Alpha diversity is ((1/3) sum_j sum_i p_ij^q)^(1/(1-q)) for q != 1 and exp((1/3) sum_j (-sum_i p_ij ln p_ij)) for q=1. Beta = gamma/alpha. Zero proportions are omitted from all sums. "
        "Output rows for q = 0, 1, 2 in that order with keys q (integer), alpha, gamma, beta (numbers).",
        "True-diversity partition with independent alpha and beta components."),
    "stone_roberts_checkerboard_score": case(
        "Compute the Stone-Roberts checkerboard score (C-score) of species co-occurrence. Sites are the body-mass classes floor(body_mass_g/250) that contain at least one bird; a species is present at a site if at least one of its birds falls in it."
        + CC.format("body_mass_g is") +
        " For species i and j with occurrence totals R_i, R_j and S_ij shared sites, C_ij = (R_i - S_ij)*(R_j - S_ij)."
        + PRO + ", shared_sites (integer), checkerboard_units (integer, C_ij), standardized_units (number, C_ij/(R_i*R_j)).",
        "Null-model co-occurrence metric for mutual exclusion among species."),
    "wagner_cheverud_integration_index": case(
        "Measure phenotypic integration of each species by the variance of correlation-matrix eigenvalues." + ALL4 +
        " For the 4x4 Pearson correlation matrix with eigenvalues lambda_k, V = sum_k (lambda_k-1)^2/4. The sampling-corrected value is V_corr = V - (p-1)/n with p=4 and n the species sample size. The relative integration is V_rel = V_corr/(p-1)."
        + SPO + ", n (integer), eigenvalue_variance, corrected_variance, relative_integration (numbers).",
        "Eigenvalue dispersion as a whole-organism integration index with sampling correction."),
    "escoufier_rv_modularity": case(
        "Compute Escoufier's RV coefficient between the bill module (bill_length_mm, bill_depth_mm) and the body module (flipper_length_mm, body_mass_g) within each species." + ALL4 +
        " With sample covariance blocks S11, S22, S12, RV = trace(S12 S21)/sqrt(trace(S11^2)*trace(S22^2)), using the raw units."
        + SPO + ", rv (number).",
        "Matrix correlation between trait blocks used to test modularity."),
    "krzanowski_subspace_similarity": case(
        "Compare the orientation of phenotypic covariance matrices between species with Krzanowski's common subspace method." + ALL4 +
        " For each species compute the sample covariance of the natural logs of the four measurements and take the two unit eigenvectors with the largest eigenvalues, giving a 4x2 matrix A. For a pair, the similarity is trace(A^T B B^T A) (between 0 and 2). The principal angles have squared cosines equal to the eigenvalues of A^T B B^T A."
        + PRO + ", similarity (number), cos2_first (number, larger eigenvalue), cos2_second (number, smaller eigenvalue).",
        "Principal-angle comparison of covariance matrix subspaces."),
    "hansen_houle_evolvability": case(
        "Compute Hansen-Houle evolvability statistics from the mean-scaled phenotypic covariance matrix of each species." + ALL4 +
        " The matrix P has entries cov(z_i,z_j)/(mean_i*mean_j) with sample covariance (n-1). Mean evolvability over random unit directions is trace(P)/4. For each trait axis, the conditional evolvability is c_i = 1/(P^-1)_ii and the autonomy is c_i/P_ii."
        + SPO + ", mean_evolvability, mean_conditional_evolvability (average of c_i over the four axes), mean_autonomy (average autonomy) (numbers).",
        "Quantifies how trait covariation constrains independent response to selection."),
    "convex_hull_morphospace_overlap": case(
        "Compute convex-hull morphospace overlap in the plane (bill_length_mm, bill_depth_mm), in raw mm." + CC.format("both bill measurements are") +
        " Build each species' convex hull, compute hull areas, and the exact area of the intersection polygon of each pair of hulls (0 if they do not intersect). Jaccard overlap = intersection/(area_a + area_b - intersection)."
        + PRO + ", area_a, area_b, intersection_area, jaccard (numbers).",
        "Geometric niche overlap without distributional assumptions."),
    "bhattacharyya_bivariate_niche_affinity": case(
        "Compute the Bhattacharyya affinity between bivariate normal niches fitted to (bill_length_mm, flipper_length_mm) for each species." + CC.format("both of these measurements are") +
        " Use sample means and sample covariances (n-1). With S=(S_a+S_b)/2 and d the mean difference, distance = d^T S^-1 d/8 + 0.5*ln(det S/sqrt(det S_a det S_b)); affinity = exp(-distance)."
        + PRO + ", bhattacharyya_distance, affinity (numbers).",
        "Closed-form probabilistic overlap of multivariate niches."),
    "siber_corrected_standard_ellipse": case(
        "Compute the small-sample corrected standard ellipse area (SEAc, as in SIBER) in the (bill_length_mm, bill_depth_mm) plane for each species." + CC.format("both bill measurements are") +
        " With sample covariance matrix eigenvalues l1>=l2, SEA = pi*sqrt(l1*l2) and SEAc = SEA*(n-1)/(n-2). Also report eccentricity sqrt(1-l2/l1) and the major-axis angle in degrees from the bill-length axis, in (-90, 90]."
        + SPO + ", seac, eccentricity, major_axis_angle_deg (numbers).",
        "Bivariate ellipse as a bias-corrected measure of niche width."),
    "villeger_functional_evenness": case(
        "Compute the Villeger functional evenness (FEve) of the penguin assemblage on each island. Functional units are the species-by-sex groups." + CC.format("sex and the four measurements are all") +
        " Trait values of a unit are its mean over all islands of each of the four measurements, standardized per trait by subtracting the mean and dividing by the sample standard deviation of all retained birds. On each island, the S units present have abundance weights w equal to their bird counts there. Build the Euclidean minimum spanning tree on those units; for each branch l=(i,j) set EW_l = d_ij/(w_i+w_j) and PEW_l = EW_l/sum EW. FEve = (sum_l min(PEW_l, 1/(S-1)) - 1/(S-1))/(1 - 1/(S-1)). "
        "FEve is undefined for fewer than 3 units, so omit such islands. Output one row per remaining island in alphabetical order with keys island (string), units (integer, S), feve (number).",
        "Abundance-weighted regularity of spacing in trait space via a spanning tree."),
    "van_valen_multivariate_variation": case(
        "Compute Van Valen's multivariate coefficient of variation for each species, together with the Albert-Zhang coefficient." + ALL4 +
        " Use the raw four measurements with mean vector m and sample covariance S (n-1). Van Valen: sqrt(trace(S)/(m^T m)). Albert-Zhang: sqrt(m^T S m/(m^T m)^2)."
        + SPO + ", van_valen_cv, albert_zhang_cv (numbers, as fractions not percentages).",
        "Scale-aware multivariate analogues of the coefficient of variation."),
    "foote_partial_disparity": case(
        "Decompose morphological disparity into Foote's partial disparities by species." + ALL4 +
        " Standardize each of the four measurements by the pooled mean and pooled sample standard deviation (n-1). With grand centroid c (mean of all standardized birds) and N birds, the partial disparity of a species is sum over its birds of ||z - c||^2/(N-1)."
        + SPO + ", partial_disparity (number), proportion (number, share of the total over species).",
        "Additive decomposition of total disparity into group contributions."),
}


def mean(v):
    return fsum(v) / len(v)


def cov(a, b):
    ma, mb = mean(a), mean(b)
    return fsum((x - ma) * (y - mb) for x, y in zip(a, b)) / (len(a) - 1)


def covmat(X):
    cols = list(zip(*X))
    return [[cov(a, b) for b in cols] for a in cols]


def jacobi(M):
    n = len(M)
    A = [row[:] for row in M]
    V = [[float(i == j) for j in range(n)] for i in range(n)]
    for _ in range(60):
        for p in range(n):
            for q in range(p + 1, n):
                if abs(A[p][q]) < 1e-300:
                    continue
                th = (A[q][q] - A[p][p]) / (2 * A[p][q])
                t = (1 if th >= 0 else -1) / (abs(th) + sqrt(th * th + 1))
                c = 1 / sqrt(t * t + 1)
                s = t * c
                for M2 in (A, V):
                    for k in range(n):
                        a, b = M2[k][p], M2[k][q]
                        M2[k][p], M2[k][q] = c * a - s * b, s * a + c * b
                for k in range(n):
                    a, b = A[p][k], A[q][k]
                    A[p][k], A[q][k] = c * a - s * b, s * a + c * b
    order = sorted(range(n), key=lambda i: -A[i][i])
    return [A[i][i] for i in order], [[V[k][i] for k in range(n)] for i in order]


def complete(rows, cols):
    return [r for r in rows if all(r[c] != "NA" for c in cols)]


def groups(rows, cols):
    d = complete(rows, cols)
    return d, {s: [r for r in d if r["species"] == s] for s in SPECIES}


def col(g, c):
    return [float(r[c]) for r in g]


def logs(g, cube=False):
    return [[log(float(r[t])) / (3 if cube and t == "body_mass_g" else 1) for t in TRAITS] for r in g]


def raw(g):
    return [[float(r[t]) for t in TRAITS] for r in g]


def hull(pts):
    pts = sorted(set(pts))

    def half(seq):
        h = []
        for p in seq:
            while len(h) > 1 and (h[-1][0] - h[-2][0]) * (p[1] - h[-2][1]) - (h[-1][1] - h[-2][1]) * (p[0] - h[-2][0]) <= 1e-9:
                h.pop()
            h.append(p)
        return h[:-1]
    return half(pts) + half(pts[::-1])


def area(p):
    return abs(fsum(p[i - 1][0] * p[i][1] - p[i][0] * p[i - 1][1] for i in range(len(p)))) / 2


def clip(poly, win):
    out = poly
    for i in range(len(win)):
        a, b = win[i - 1], win[i]

        def side(p):
            return (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])
        inp, out = out, []
        for j in range(len(inp)):
            p, q = inp[j - 1], inp[j]
            sp, sq = side(p), side(q)
            if (sp >= 0) != (sq >= 0):
                t = sp / (sp - sq)
                out.append((p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1])))
            if sq >= 0:
                out.append(q)
    return out


def solve_inv(M):
    n = len(M)
    A = [row[:] + [float(i == j) for j in range(n)] for i, row in enumerate(M)]
    for c in range(n):
        p = max(range(c, n), key=lambda r: abs(A[r][c]))
        A[c], A[p] = A[p], A[c]
        A[c] = [x / A[c][c] for x in A[c]]
        for r in range(n):
            if r != c:
                f = A[r][c]
                A[r] = [x - f * y for x, y in zip(A[r], A[c])]
    return [row[n:] for row in A]


def reference(method, rows):
    out = []
    if method in ("standardized_major_axis_allometry", "warton_weber_common_sma_slope"):
        _, g = groups(rows, ["flipper_length_mm", "body_mass_g"])
        st = {}
        for s in SPECIES:
            x = [log10(v) for v in col(g[s], "flipper_length_mm")]
            y = [log10(v) for v in col(g[s], "body_mass_g")]
            st[s] = (len(x), mean(x), mean(y), cov(x, x), cov(y, y), cov(x, y))
        if method.startswith("standardized"):
            for s in SPECIES:
                n, mx, my, a, b, c = st[s]
                sl = (1 if c > 0 else -1) * sqrt(b / a)
                B = 3.9 * (1 - c * c / (a * b)) / (n - 2)
                out.append(dict(species=s, n=n, slope=sl, intercept=my - sl * mx,
                                slope_lower=sl * (sqrt(B + 1) - sqrt(B)), slope_upper=sl * (sqrt(B + 1) + sqrt(B))))
            return out

        def deriv(b):
            t = []
            for n, _, _, a, d, c in st.values():
                vu, vv = d - 2 * b * c + b * b * a, d + 2 * b * c + b * b * a
                t.append(-(n - 2.5) * (2 / b - (2 * b * a - 2 * c) / vu - (2 * b * a + 2 * c) / vv))
            return fsum(t)
        sl = [sqrt(v[4] / v[3]) for v in st.values()]
        lo, hi = min(sl), max(sl)
        for _ in range(200):
            m = (lo + hi) / 2
            if deriv(m) > 0:
                hi = m
            else:
                lo = m
        b = (lo + hi) / 2
        S = -fsum((n - 2.5) * log(4 * b * b * (a * d - c * c) / ((d - 2 * b * c + b * b * a) * (d + 2 * b * c + b * b * a)))
                  for n, _, _, a, d, c in st.values())
        return [dict(common_slope=b, lr_statistic=S, degrees_of_freedom=2)]
    if method == "mosimann_log_shape_ratios":
        _, g = groups(rows, TRAITS)
        for s in SPECIES:
            L = logs(g[s], True)
            sh = [[v - mean(r) for v in r] for r in L]
            m = [mean(c) for c in zip(*sh)]
            out.append(dict(species=s, n=len(L), mean_size=mean([exp(mean(r)) for r in L]), shape_bill_length=m[0],
                            shape_bill_depth=m[1], shape_flipper=m[2], shape_mass=m[3]))
        return out
    if method == "burnaby_size_projection_distances":
        d, g = groups(rows, TRAITS)
        C = {s: covmat(logs(g[s])) for s in SPECIES}
        W = [[fsum(C[s][i][j] * (len(g[s]) - 1) for s in SPECIES) / (len(d) - 3) for j in range(4)] for i in range(4)]
        v = jacobi(W)[1][0]
        cen = {}
        for s in SPECIES:
            m = [mean(c) for c in zip(*logs(g[s]))]
            k = fsum(a * b for a, b in zip(m, v))
            cen[s] = [a - k * b for a, b in zip(m, v)]
        return [dict(species_a=a, species_b=b, distance=sqrt(fsum((x - y) ** 2 for x, y in zip(cen[a], cen[b])))) for a, b in PAIRS]
    if method == "jolicoeur_multivariate_allometry":
        _, g = groups(rows, TRAITS)
        for s in SPECIES:
            v = jacobi(covmat(logs(g[s], True)))[1][0]
            if sum(v) < 0:
                v = [-x for x in v]
            from_iso = fsum(v) / 2
            perp = sqrt(fsum((x - from_iso / 2) ** 2 for x in v))
            out.append(dict(species=s, coef_bill_length=2 * v[0], coef_bill_depth=2 * v[1], coef_flipper=2 * v[2],
                            coef_mass=2 * v[3], isometry_angle_deg=degrees(atan2(perp, from_iso))))
        return out
    if method == "peig_green_scaled_mass_index":
        _, g = groups(rows, ["flipper_length_mm", "body_mass_g", "sex"])
        for s in SPECIES:
            L, M = col(g[s], "flipper_length_mm"), col(g[s], "body_mass_g")
            ll, lm = [log(x) for x in L], [log(x) for x in M]
            b = sqrt(cov(lm, lm) / cov(ll, ll))
            for sex in ("female", "male"):
                v = [m * (mean(L) / x) ** b for r, x, m in zip(g[s], L, M) if r["sex"] == sex]
                out.append(dict(species=s, sex=sex, exponent=b, mean_smi=mean(v)))
        return out
    if method == "lovich_gibbons_dimorphism_index":
        _, g = groups(rows, TRAITS + ["sex"])
        for s in SPECIES:
            r = {"species": s}
            for t, key in zip(TRAITS, ["sdi_bill_length", "sdi_bill_depth", "sdi_flipper", "sdi_mass"]):
                F = mean([float(x[t]) for x in g[s] if x["sex"] == "female"])
                M = mean([float(x[t]) for x in g[s] if x["sex"] == "male"])
                r[key] = F / M - 1 if F >= M else -(M / F - 1)
            out.append(r)
        return out
    if method == "chakraborty_majumder_sex_overlap":
        _, g = groups(rows, ["sex", "body_mass_g"])
        for s in SPECIES:
            p = []
            for sex in ("female", "male"):
                v = [float(x["body_mass_g"]) for x in g[s] if x["sex"] == sex]
                p.append((mean(v), sqrt(cov(v, v))))
            (m1, s1), (m2, s2) = p
            a = 1 / (2 * s2 * s2) - 1 / (2 * s1 * s1)
            b = m1 / s1 ** 2 - m2 / s2 ** 2
            c = m2 ** 2 / (2 * s2 ** 2) - m1 ** 2 / (2 * s1 ** 2) + log(s2 / s1)
            disc = sqrt(b * b - 4 * a * c)
            q = -(b + (disc if b >= 0 else -disc)) / 2
            cuts = sorted([q / a, c / q])
            edges = [-1e9] + cuts + [1e9]

            def cdf(x, m, sd):
                return 0.5 * (1 + erf((x - m) / sd / sqrt(2)))

            def pdf(x, m, sd):
                return exp(-0.5 * ((x - m) / sd) ** 2) / sd
            O = 0.0
            for lo, hi in zip(edges, edges[1:]):
                mid = (max(lo, cuts[0] - 100) + min(hi, cuts[1] + 100)) / 2
                m, sd = p[0] if pdf(mid, *p[0]) < pdf(mid, *p[1]) else p[1]
                O += cdf(hi, m, sd) - cdf(lo, m, sd)
            out.append(dict(species=s, overlap=O, dimorphism=1 - O))
        return out
    if method in ("smith_ft_niche_breadth", "pianka_niche_overlap"):
        d, g = groups(rows, ["body_mass_g"])
        cls = sorted({int(float(r["body_mass_g"]) // 500) for r in d})

        def prop(v):
            return [sum(int(float(r["body_mass_g"]) // 500) == k for r in v) / len(v) for k in cls]
        p = {s: prop(g[s]) for s in SPECIES}
        if method.startswith("smith"):
            a = prop(d)
            return [dict(species=s, ft=fsum(sqrt(x * y) for x, y in zip(p[s], a)), classes_used=sum(x > 0 for x in p[s])) for s in SPECIES]
        return [dict(species_a=a, species_b=b, overlap=fsum(x * y for x, y in zip(p[a], p[b])) /
                     sqrt(fsum(x * x for x in p[a]) * fsum(x * x for x in p[b]))) for a, b in PAIRS]
    if method == "schoener_d_kernel_overlap":
        _, g = groups(rows, ["bill_depth_mm"])
        z = {}
        for s in SPECIES:
            v = col(g[s], "bill_depth_mm")
            h = 1.06 * sqrt(cov(v, v)) * len(v) ** -0.2
            f = [fsum(exp(-0.5 * ((11 + 13 * k / 200 - x) / h) ** 2) for x in v) for k in range(201)]
            t = fsum(f)
            z[s] = [x / t for x in f]
        return [dict(species_a=a, species_b=b, schoener_d=1 - 0.5 * fsum(abs(x - y) for x, y in zip(z[a], z[b]))) for a, b in PAIRS]
    if method == "hurlbert_rarefaction_flipper_morphotypes":
        _, g = groups(rows, ["flipper_length_mm"])
        for s in SPECIES:
            v = col(g[s], "flipper_length_mm")
            N = len(v)
            u = sorted(set(v))
            out.append(dict(species=s, n=N, observed_morphotypes=len(u),
                            expected_at_50=fsum(1 - comb(N - v.count(x), 50) / comb(N, 50) for x in u)))
        return out
    if method == "mao_tau_sample_rarefaction":
        d = complete(rows, ["flipper_length_mm"])
        inc = {(r["species"], int(float(r["flipper_length_mm"]) // 3)) for r in d}
        H = len({u for _, u in inc})
        Y = [sum(a == s for a, _ in inc) for s in SPECIES]
        return [dict(h=h, total_units=H, expected_species=3 - fsum(comb(H - y, h) / comb(H, h) for y in Y)) for h in (1, 2, 4, 8)]
    if method == "jost_hill_beta_diversity":
        P = []
        for i in ISLANDS:
            v = [r["species"] for r in rows if r["island"] == i]
            P.append([v.count(s) / len(v) for s in SPECIES])
        pb = [mean(c) for c in zip(*P)]
        for q in (0, 1, 2):
            if q == 1:
                al = exp(mean([-fsum(x * log(x) for x in p if x > 0) for p in P]))
                ga = exp(-fsum(x * log(x) for x in pb if x > 0))
            else:
                al = mean([fsum(x ** q for x in p if x > 0) for p in P]) ** (1 / (1 - q))
                ga = fsum(x ** q for x in pb if x > 0) ** (1 / (1 - q))
            out.append(dict(q=q, alpha=al, gamma=ga, beta=ga / al))
        return out
    if method == "stone_roberts_checkerboard_score":
        _, g = groups(rows, ["body_mass_g"])
        occ = {s: {int(float(r["body_mass_g"]) // 250) for r in g[s]} for s in SPECIES}
        for a, b in PAIRS:
            S = len(occ[a] & occ[b])
            C = (len(occ[a]) - S) * (len(occ[b]) - S)
            out.append(dict(species_a=a, species_b=b, shared_sites=S, checkerboard_units=C,
                            standardized_units=C / (len(occ[a]) * len(occ[b]))))
        return out
    if method in ("wagner_cheverud_integration_index", "escoufier_rv_modularity", "hansen_houle_evolvability",
                  "van_valen_multivariate_variation"):
        _, g = groups(rows, TRAITS)
        for s in SPECIES:
            X = raw(g[s])
            C = covmat(X)
            m = [mean(c) for c in zip(*X)]
            n = len(X)
            if method.startswith("wagner"):
                V = fsum(C[i][j] ** 2 / (C[i][i] * C[j][j]) for i in range(4) for j in range(4) if i != j) / 4
                out.append(dict(species=s, n=n, eigenvalue_variance=V, corrected_variance=V - 3 / n, relative_integration=(V - 3 / n) / 3))
            elif method.startswith("escoufier"):
                def tr(I, J):
                    return fsum(C[i][j] ** 2 for i in I for j in J)
                out.append(dict(species=s, rv=tr((0, 1), (2, 3)) / sqrt(tr((0, 1), (0, 1)) * tr((2, 3), (2, 3)))))
            elif method.startswith("hansen"):
                P = [[C[i][j] / (m[i] * m[j]) for j in range(4)] for i in range(4)]
                Pi = solve_inv(P)
                c = [1 / Pi[i][i] for i in range(4)]
                out.append(dict(species=s, mean_evolvability=fsum(P[i][i] for i in range(4)) / 4,
                                mean_conditional_evolvability=mean(c), mean_autonomy=mean([c[i] / P[i][i] for i in range(4)])))
            else:
                mm = fsum(x * x for x in m)
                q = fsum(m[i] * C[i][j] * m[j] for i in range(4) for j in range(4))
                out.append(dict(species=s, van_valen_cv=sqrt(fsum(C[i][i] for i in range(4)) / mm), albert_zhang_cv=sqrt(q) / mm))
        return out
    if method == "krzanowski_subspace_similarity":
        _, g = groups(rows, TRAITS)
        E = {s: jacobi(covmat(logs(g[s])))[1][:2] for s in SPECIES}
        for a, b in PAIRS:
            M = [[fsum(x * y for x, y in zip(u, v)) for v in E[b]] for u in E[a]]
            G = [[fsum(M[i][k] * M[j][k] for k in range(2)) for j in range(2)] for i in range(2)]
            val = jacobi(G)[0]
            out.append(dict(species_a=a, species_b=b, similarity=G[0][0] + G[1][1], cos2_first=val[0], cos2_second=val[1]))
        return out
    if method == "convex_hull_morphospace_overlap":
        _, g = groups(rows, TRAITS[:2])
        H = {s: hull(list(zip(col(g[s], TRAITS[0]), col(g[s], TRAITS[1])))) for s in SPECIES}
        for a, b in PAIRS:
            x = clip(H[a], H[b])
            i = area(x) if len(x) > 2 else 0.0
            A, B = area(H[a]), area(H[b])
            out.append(dict(species_a=a, species_b=b, area_a=A, area_b=B, intersection_area=i, jaccard=i / (A + B - i)))
        return out
    if method == "bhattacharyya_bivariate_niche_affinity":
        _, g = groups(rows, ["bill_length_mm", "flipper_length_mm"])
        st = {}
        for s in SPECIES:
            X = [col(g[s], "bill_length_mm"), col(g[s], "flipper_length_mm")]
            st[s] = ([mean(v) for v in X], (cov(X[0], X[0]), cov(X[0], X[1]), cov(X[1], X[1])))

        def det(c):
            return c[0] * c[2] - c[1] ** 2
        for a, b in PAIRS:
            (ma, A), (mb, B) = st[a], st[b]
            S = [(x + y) / 2 for x, y in zip(A, B)]
            u, v = ma[0] - mb[0], ma[1] - mb[1]
            D = (S[2] * u * u - 2 * S[1] * u * v + S[0] * v * v) / det(S) / 8 + 0.5 * log(det(S) / sqrt(det(A) * det(B)))
            out.append(dict(species_a=a, species_b=b, bhattacharyya_distance=D, affinity=exp(-D)))
        return out
    if method == "siber_corrected_standard_ellipse":
        _, g = groups(rows, TRAITS[:2])
        for s in SPECIES:
            x, y = col(g[s], TRAITS[0]), col(g[s], TRAITS[1])
            a, b, c = cov(x, x), cov(y, y), cov(x, y)
            r = sqrt(((a - b) / 2) ** 2 + c * c)
            l1, l2 = (a + b) / 2 + r, (a + b) / 2 - r
            n = len(x)
            out.append(dict(species=s, seac=pi * sqrt(l1 * l2) * (n - 1) / (n - 2), eccentricity=sqrt(1 - l2 / l1),
                            major_axis_angle_deg=degrees(0.5 * atan2(2 * c, a - b))))
        return out
    if method in ("villeger_functional_evenness", "foote_partial_disparity"):
        cols = TRAITS + (["sex"] if method.startswith("villeger") else [])
        d, g = groups(rows, cols)
        X = raw(d)
        m = [mean(c) for c in zip(*X)]
        sd = [sqrt(cov(c, c)) for c in zip(*X)]
        Z = [[(v - a) / b for v, a, b in zip(r, m, sd)] for r in X]
        if method.startswith("foote"):
            c = [mean(v) for v in zip(*Z)]
            pd = [fsum((v - a) ** 2 for r, z in zip(d, Z) if r["species"] == s for v, a in zip(z, c)) / (len(d) - 1) for s in SPECIES]
            return [dict(species=s, partial_disparity=v, proportion=v / fsum(pd)) for s, v in zip(SPECIES, pd)]
        keys = [(s, x) for s in SPECIES for x in ("female", "male")]
        cen = {k: [mean(v) for v in zip(*[z for r, z in zip(d, Z) if (r["species"], r["sex"]) == k])] for k in keys}
        for isl in ISLANDS:
            w = {k: sum(r["island"] == isl and (r["species"], r["sex"]) == k for r in d) for k in keys}
            U = [k for k in keys if w[k]]

            def dist(a, b):
                return sqrt(fsum((x - y) ** 2 for x, y in zip(cen[a], cen[b])))
            tree, ew = [U[0]], []
            while len(tree) < len(U):
                dd, a, b = min((dist(a, b), a, b) for a in tree for b in U if b not in tree)
                tree.append(b)
                ew.append(dd / (w[a] + w[b]))
            t, S = fsum(ew), len(U)
            if S < 3:
                continue
            out.append(dict(island=isl, units=S, feve=(fsum(min(e / t, 1 / (S - 1)) for e in ew) - 1 / (S - 1)) / (1 - 1 / (S - 1))))
        return out
    raise KeyError(method)
