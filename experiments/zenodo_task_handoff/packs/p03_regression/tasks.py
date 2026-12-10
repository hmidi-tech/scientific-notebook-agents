"""Regression modelling methods on the Auto MPG table."""
from math import erf, exp, expm1, fsum, lgamma, log, pi, sqrt

STD = (" Standardize each named predictor over all rows as z = (x - mean) / sd, with the"
       " sample sd (divisor n - 1).")
ALL = " Use all rows in file order."
MLE = " Report the fully converged solution (coefficient changes below 1e-12)."
TERMS = (" Return one row per term, in the order listed, with keys term (string) and"
         " estimate (number).")


def case(question, why):
    return {"data": "autompg", "question": question, "why": why}


CASES = {
    "complementary_loglog_regression": case(
        "Fit a binomial GLM with complementary log-log link by maximum likelihood for y = 1 if"
        " mpg >= 25, else 0: P(y=1) = 1 - exp(-exp(b0 + b1*z_weight + b2*z_hp))." + STD + ALL
        + MLE + " Return rows for terms intercept, z_weight, z_hp, then deviance (-2 times the"
        " natural log likelihood)." + TERMS,
        "Asymmetric link arising from a grouped proportional-hazards model."),
    "inverse_gaussian_log_link_glm": case(
        "Fit an inverse Gaussian GLM (variance function V(mu) = mu^3) with log link,"
        " log mu = b0 + b1*z_weight + b2*z_hp, for response mpg, by solving the likelihood score"
        " equations." + STD + ALL + MLE + " Return rows for terms intercept, z_weight, z_hp,"
        " then pearson_dispersion = sum((y - mu)^2 / mu^3) / (n - 3)." + TERMS,
        "Heavy-right-tail GLM family with cubic variance function."),
    "proportional_odds_ordinal_logit": case(
        "Fit McCullagh's proportional-odds model by maximum likelihood. The ordinal outcome is"
        " class 1 if mpg < 20, class 2 if 20 <= mpg < 28, class 3 if mpg >= 28. Model:"
        " P(Y <= k) = 1 / (1 + exp(-(theta_k - beta*z_weight))), k = 1, 2." + STD + ALL + MLE
        + " Return rows for terms theta_1, theta_2, beta, then log_likelihood (natural log)."
        + TERMS,
        "Cumulative-link model for ordered categories."),
    "multinomial_baseline_category_logit": case(
        "Fit a multinomial (baseline-category) logit by unpenalized maximum likelihood for the"
        " three origin codes with origin 1 as reference: log(P(origin=k)/P(origin=1)) ="
        " a_k + b_k*z_weight + c_k*z_accel for k = 2, 3." + STD + ALL + MLE + " Return rows for"
        " terms a_2, b_2, c_2, a_3, b_3, c_3, then log_likelihood (natural log)." + TERMS,
        "Joint likelihood for nominal outcomes with more than two categories."),
    "firth_bias_reduced_logistic": case(
        "Fit Firth's bias-reduced logistic regression for y = 1 if origin equals 3, else 0, with"
        " logit p = b0 + b1*z_weight + b2*z_hp: maximize loglik + 0.5*log det(X' W X),"
        " W = diag(p(1-p)). Equivalently solve X'(y - p + h*(0.5 - p)) = 0, h the diagonal of"
        " the weighted hat matrix." + STD + ALL + MLE + " Return rows for terms intercept,"
        " z_weight, z_hp, then penalized_log_likelihood (natural log)." + TERMS,
        "Jeffreys-prior penalty that removes first-order maximum likelihood bias."),
    "tobit_right_censored_regression": case(
        "Fit a Type I Tobit model by maximum likelihood. Treat mpg values >= 34 as right-censored"
        " at 34 (latent y* >= 34); other values are observed. Latent model y* = b0 + b1*z_weight"
        " + b2*z_yr + e, e ~ N(0, sigma^2)." + STD + ALL + MLE + " Return rows for terms"
        " intercept, z_weight, z_yr, sigma, then censored_count (number of censored rows, given"
        " as a number)." + TERMS,
        "Likelihood combining densities and survival probabilities for censored responses."),
    "huber_m_estimator_regression": case(
        "Fit mpg = b0 + b1*z_weight + b2*z_hp by Huber's M-estimator with tuning constant"
        " c = 1.345 using iteratively reweighted least squares started from ordinary least"
        " squares. At each iteration set s = median(|r_i - median(r)|) / 0.6745 from current"
        " residuals r (median of an even count = mean of the two middle values), weights"
        " w_i = min(1, c*s/|r_i|) (1 if r_i = 0), and refit by weighted least squares. Iterate"
        " to the fixed point." + STD + ALL + MLE + " Return rows for terms intercept, z_weight,"
        " z_hp, scale (s at the final residuals), then downweighted_count (number of final"
        " weights below 1, as a number)." + TERMS,
        "Bounded-influence residual loss with a re-estimated robust scale."),
    "siegel_repeated_median_line": case(
        "Fit mpg versus weight with Siegel's repeated median estimator. For each observation i"
        " take the median of slopes (mpg_j - mpg_i)/(weight_j - weight_i) over all j with"
        " weight_j != weight_i; the slope is the median of these n values. The intercept is the"
        " median of mpg_i - slope*weight_i. Every median of an even count is the mean of the two"
        " middle values." + ALL + " Return rows for terms slope, intercept." + TERMS,
        "Nested-median line with 50 percent breakdown point."),
    "jaeckel_wilcoxon_rank_regression": case(
        "Fit the simple rank-based (R) regression of mpg on hp that minimizes Jaeckel's"
        " dispersion with Wilcoxon scores, i.e. sum over pairs i<j of |(y_j - y_i) -"
        " b*(x_j - x_i)|. The exact minimizer is the weighted median of the pairwise slopes"
        " (pairs with x_i != x_j) with weights |x_j - x_i|: sort slopes ascending and take the"
        " first whose cumulative weight reaches half the total weight; if the cumulative weight"
        " there equals exactly half, average it with the next slope. The intercept is the median"
        " of y - b*x (even count: mean of the two middle values). Also report dispersion = sum"
        " over pairs i<j of |e_j - e_i| divided by n(n-1)/2, where e = y - b*x." + ALL
        + " Return rows for terms slope, intercept, dispersion." + TERMS,
        "Rank-score dispersion minimization, efficient and robust to response outliers."),
    "passing_bablok_method_comparison": case(
        "Apply Passing-Bablok regression with x = hp and y = displ. For every pair i<j compute"
        " S = (y_j - y_i)/(x_j - x_i); omit pairs with both differences zero; if only the x"
        " difference is zero set S = +infinity; "
        "omit slopes exactly equal to -1. Let N be the number of kept slopes, K the"
        " number below -1, and S_(1..N) the ascending order. Slope b = S_((N+1)/2 + K) if N is"
        " odd, else the arithmetic mean of S_(N/2 + K) and S_(N/2 + 1 + K). Intercept a ="
        " median(y - b*x). For the 95 percent slope interval use C = 1.959963984540054 *"
        " sqrt(n(n-1)(2n+5)/18), M1 = round((N - C)/2) to the nearest integer, M2 = N - M1 + 1,"
        " lower = S_(M1 + K), upper = S_(M2 + K)." + ALL + " Return rows for terms slope,"
        " intercept, slope_lower, slope_upper." + TERMS,
        "Shifted-median slope estimator symmetric in measurement-error method comparison."),
    "box_tidwell_power_transformation": case(
        "Estimate the Box-Tidwell power alpha in mpg = b0 + b1*u^alpha + e with"
        " u = weight/1000. Start at alpha = 1. Each iteration: regress mpg on (1, u^alpha) to get"
        " b1; regress mpg on (1, u^alpha, u^alpha*ln u) to get the coefficient g of the last"
        " term; update alpha <- alpha + g/b1. Iterate until |g/b1| < 1e-12, then refit the"
        " two-parameter model." + ALL + " Return rows for terms alpha, intercept, slope,"
        " residual_sum_squares." + TERMS,
        "Constructed-variable iteration that estimates a predictor power transformation."),
    "duan_smearing_retransformation": case(
        "Fit by ordinary least squares ln(mpg) = b0 + b1*(weight/1000) + b2*(hp/100). Apply"
        " Duan's smearing estimator to retransform: smearing factor = mean(exp(residual));"
        " smeared prediction = exp(linear predictor) * factor." + ALL + " Return rows for terms"
        " smearing_factor, prediction_3000_100 (smeared prediction at weight 3000 and hp 100),"
        " mean_smeared_prediction (average over the rows), mean_bias_vs_observed (mean smeared"
        " prediction minus mean mpg)." + TERMS,
        "Distribution-free correction of retransformation bias after a log-linear fit."),
    "ramsey_reset_specification_test": case(
        "Run Ramsey's RESET test on the linear model mpg ~ 1 + weight + hp. Augment it with the"
        " squared and cubed fitted values and compute F = ((RSS_r - RSS_u)/2) /"
        " (RSS_u/(n - 5))." + ALL + " Return rows for terms rss_restricted, rss_augmented,"
        " f_statistic." + TERMS,
        "Omitted-nonlinearity specification test using powers of fitted values."),
    "harvey_collier_recursive_residuals": case(
        "Run the Harvey-Collier linearity test for mpg ~ 1 + weight/1000. Sort rows by weight"
        " ascending (stable, ties keep file order). For t = 3..n compute the recursive residual"
        " w_t = (y_t - x_t'b_(t-1)) / sqrt(1 + x_t'(X_(t-1)'X_(t-1))^(-1) x_t), where b_(t-1) is"
        " OLS on the first t-1 sorted rows. t statistic = mean(w) / (sd(w)/sqrt(m)), m = n - 2,"
        " sd with divisor m - 1. Return rows for terms mean_recursive_residual,"
        " sum_squared_recursive_residuals, t_statistic." + TERMS,
        "Recursive-residual test for curvature along an ordering variable."),
    "davidson_mackinnon_j_test": case(
        "Compare the non-nested linear models A: mpg ~ 1 + weight + accel and B: mpg ~ 1 + displ"
        " + hp with the Davidson-MacKinnon J test. To test A, add B's fitted values to A and"
        " report their OLS coefficient and its t statistic (classical standard error, residual"
        " variance with divisor n - number of columns); do the reverse to test B." + ALL
        + " Return rows for terms coefficient_test_a, t_test_a, coefficient_test_b, t_test_b."
        + TERMS,
        "Artificial nesting test between rival non-nested regressions."),
    "belsley_collinearity_decomposition": case(
        "Perform the Belsley-Kuh-Welsch collinearity diagnostics on the design matrix with"
        " columns intercept, displ, hp, weight, accel (not centered). Scale every column to unit"
        " Euclidean length, take eigenvalues l_j and unit eigenvectors v_j of the scaled X'X,"
        " condition index eta_j = sqrt(l_max/l_j), and variance-decomposition proportion of"
        " coefficient k on component j: (v_kj^2/l_j) / sum_m(v_km^2/l_m)." + ALL + " Return one"
        " row per component ordered by condition index ascending, with keys component (integer,"
        " from 1), condition_index, prop_intercept, prop_displ, prop_hp, prop_weight,"
        " prop_accel (numbers).",
        "Singular-value diagnosis of which coefficients are degraded by near dependencies."),
    "restricted_natural_cubic_spline": case(
        "Fit by ordinary least squares a natural cubic regression spline (cubic between knots,"
        " linear beyond the boundary knots, with intercept) of mpg on u = weight/1000 with the"
        " five knots 2.0, 2.4, 2.8, 3.5, 4.4." + ALL + " Return rows for terms fit_1.8,"
        " fit_2.2, fit_3.0, fit_4.0, fit_4.8 (fitted mpg at those u values), then"
        " residual_sum_squares." + TERMS,
        "Regression spline with linearity constraints in the tails."),
    "eilers_marx_pspline_gcv": case(
        "Fit an Eilers-Marx P-spline of mpg on hp. Use cubic B-splines on equally spaced knots"
        " with 20 intervals between min(hp) and max(hp), extended by 3 equal steps on each side"
        " (23 basis functions), and penalty lambda*||D2 a||^2 with D2 the second-difference"
        " matrix. For lambda in {0.01, 0.1, 1, 10, 100, 1000, 10000} minimize ||y - B a||^2 +"
        " penalty, compute edf = trace(B (B'B + lambda D2'D2)^(-1) B') and GCV ="
        " n*RSS/(n - edf)^2, and keep the lambda with smallest GCV." + ALL + " Return rows for"
        " terms lambda, edf, gcv, fit_75, fit_100, fit_150, fit_200 (fitted mpg at those hp)."
        + TERMS,
        "Penalized B-spline smoother with difference penalty and GCV smoothing selection."),
    "gasser_muller_kernel_regression": case(
        "Estimate E[mpg | weight] with the Gasser-Muller convolution kernel estimator, Gaussian"
        " kernel, bandwidth h = 150. First average mpg over rows sharing a weight, giving"
        " distinct sorted x_1<...<x_m with means ybar_i. Set interval ends s_0 = -infinity, s_i ="
        " (x_i + x_(i+1))/2, s_m = +infinity. Estimate fhat(t) = sum_i ybar_i *"
        " (Phi((t - s_(i-1))/h) - Phi((t - s_i)/h)). Return one row for each t in 2000, 2500,"
        " 3000, 3500, 4000, 4500 in that order, with keys weight (integer) and estimate"
        " (number).",
        "Kernel smoother that integrates the kernel over design intervals."),
    "normal_inverse_gamma_bayesian_regression": case(
        "Do conjugate Bayesian linear regression of mpg on X = (1, z_weight, z_hp, z_accel) with"
        " prior beta | s2 ~ N(0, s2*100*I) (all four coefficients) and s2 ~ Inverse-Gamma(shape"
        " 2, scale 10)." + STD + ALL + " Compute the Normal-Inverse-Gamma posterior. Return rows"
        " for terms mean_intercept, mean_z_weight, mean_z_hp, mean_z_accel (posterior means),"
        " sd_intercept, sd_z_weight, sd_z_hp, sd_z_accel (marginal Student-t posterior standard"
        " deviations), posterior_shape, posterior_scale, log_marginal_likelihood (natural log,"
        " all constants included)." + TERMS,
        "Closed-form conjugate posterior and model evidence for linear regression."),
    "mackay_evidence_approximation_regression": case(
        "Run MacKay's evidence approximation for Bayesian linear regression of centered mpg on"
        " the standardized predictors cyl, displ, hp, weight, accel, yr (no intercept): prior"
        " w ~ N(0, I/alpha), noise precision beta." + STD + ALL + " Iterate from alpha = 1,"
        " beta = 1: S = (alpha I + beta X'X)^(-1), m = beta S X'y, gamma = 6 - alpha*trace(S),"
        " alpha <- gamma/(m'm), beta <- (n - gamma)/||y - X m||^2, until both relative changes"
        " are below 1e-13. Return rows for terms alpha, beta, effective_parameters (gamma),"
        " w_cyl, w_displ, w_hp, w_weight, w_accel, w_yr (posterior mean at the converged alpha"
        " and beta)." + TERMS,
        "Type-II maximum likelihood estimation of regularization and noise precisions."),
    "hajek_inverse_probability_weighting": case(
        "Estimate the average effect on mpg of treatment T = 1 if origin differs from 1, else 0,"
        " by normalized (Hajek) inverse probability weighting. The propensity e(x) is an"
        " unpenalized maximum-likelihood logistic regression of T on 1, z_weight, z_accel, z_yr."
        + STD + ALL + MLE + " mu1 = sum(T y/e)/sum(T/e), mu0 = sum((1-T) y/(1-e)) /"
        " sum((1-T)/(1-e)). Effective sample size per arm = (sum w)^2 / sum w^2. No trimming."
        " Return rows for terms mu1, mu0, ate (mu1 - mu0), ess_treated, ess_control." + TERMS,
        "Propensity-weighted causal contrast under ignorability."),
    "augmented_ipw_doubly_robust": case(
        "Estimate the average effect on mpg of T = 1 if origin differs from 1, else 0, with the"
        " augmented inverse probability weighted (doubly robust) estimator. Propensity e:"
        " unpenalized logistic regression of T on 1, z_weight, z_accel, z_yr. Outcome models"
        " m1, m0: separate OLS of mpg on the same four columns within treated and control rows,"
        " predicted for all rows." + STD + ALL + MLE + " psi_i = m1 - m0 + T(y - m1)/e -"
        " (1-T)(y - m0)/(1-e). ate = mean(psi); standard_error = sqrt(sum((psi - ate)^2) /"
        " (n(n-1))). Also report regression_only = mean(m1 - m0). Return rows for terms ate,"
        " standard_error, regression_only." + TERMS,
        "Influence-function estimator consistent if either nuisance model is correct."),
    "limited_information_maximum_likelihood": case(
        "Estimate mpg = b0 + b1*(weight/1000) + b2*yr + e by limited information maximum"
        " likelihood (LIML), treating weight as endogenous, with intercept and yr exogenous and"
        " excluded instruments displ and cyl. With W = [mpg, weight/1000], M1 the residual maker"
        " of (1, yr) and M the residual maker of (1, yr, displ, cyl), kappa is the smallest root"
        " of det(W'M1 W - kappa W'M W) = 0; the estimator is the k-class estimator"
        " (X'(I - kappa M)X)^(-1) X'(I - kappa M) y with X = (1, weight/1000, yr)." + ALL
        + " Return rows for terms kappa, intercept, weight_thousands, yr." + TERMS,
        "k-class instrumental-variable estimator with an eigenvalue-chosen kappa."),
    "zellner_seemingly_unrelated_regressions": case(
        "Fit Zellner's two-equation SUR system by one-step feasible GLS: equation 1: mpg ~ 1 +"
        " weight/1000; equation 2: accel ~ 1 + hp/100. Estimate the 2x2 error covariance from"
        " equation-by-equation OLS residuals with divisor n, then apply GLS to the stacked"
        " system with covariance Sigma kron I." + ALL + " Return rows for terms mpg_intercept,"
        " mpg_weight, accel_intercept, accel_hp, residual_correlation (from the OLS residual"
        " covariance)." + TERMS,
        "Joint GLS exploiting cross-equation error correlation."),
}
INPUTS = {}


def solve(a, b):
    n = len(b)
    m = [list(r) + [v] for r, v in zip(a, b)]
    for c in range(n):
        p = max(range(c, n), key=lambda i: abs(m[i][c]))
        m[c], m[p] = m[p], m[c]
        for i in range(n):
            if i != c:
                f = m[i][c] / m[c][c]
                m[i] = [u - f * v for u, v in zip(m[i], m[c])]
    return [m[i][n] / m[i][i] for i in range(n)]


def inverse(a):
    n = len(a)
    cols = [solve(a, [float(i == j) for i in range(n)]) for j in range(n)]
    return [[cols[j][i] for j in range(n)] for i in range(n)]


def dot(a, b):
    return fsum(u * v for u, v in zip(a, b))


def gram(X, w=None):
    k = len(X[0])
    w = w or [1.0] * len(X)
    return [[fsum(v * r[i] * r[j] for r, v in zip(X, w)) for j in range(k)] for i in range(k)]


def xty(X, y, w=None):
    w = w or [1.0] * len(X)
    return [fsum(v * r[i] * t for r, t, v in zip(X, y, w)) for i in range(len(X[0]))]


def ols(X, y, w=None):
    return solve(gram(X, w), xty(X, y, w))


def resid(X, y, b):
    return [t - dot(r, b) for r, t in zip(X, y)]


def median(v):
    s = sorted(v)
    n = len(s)
    return s[n // 2] if n % 2 else 0.5 * (s[n // 2 - 1] + s[n // 2])


def standard(v):
    n = len(v)
    m = fsum(v) / n
    s = sqrt(fsum((x - m) ** 2 for x in v) / (n - 1))
    return [(x - m) / s for x in v]


def Phi(x):
    return 0.5 * (1 + erf(x / sqrt(2)))


def phi(x):
    return exp(-0.5 * x * x) / sqrt(2 * pi)


def newton(score, start):
    """Damped Newton root search with a central-difference Jacobian."""
    b = list(start)
    k = len(b)
    g = score(b)
    for _ in range(60):
        cols = []
        for j in range(k):
            up, dn = list(b), list(b)
            up[j] += 1e-5
            dn[j] -= 1e-5
            cols.append([(u - v) / 2e-5 for u, v in zip(score(up), score(dn))])
        step = solve([[cols[j][i] for j in range(k)] for i in range(k)], g)
        t = 1.0
        while True:
            new = [u - t * s for u, s in zip(b, step)]
            try:
                gn = score(new)
                ok = dot(gn, gn) <= dot(g, g)
            except (ValueError, OverflowError, ZeroDivisionError):
                ok = False
            if ok or t < 1e-3:
                break
            t /= 2
        change = max(abs(u - v) for u, v in zip(new, b))
        if not ok:
            break
        b, g = new, gn
        if change < 1e-12:
            break
    return b


def logistic(e):
    return 1 / (1 + exp(-e))


def logit_fit(X, y):
    return newton(lambda b: xty(X, [t - logistic(dot(r, b)) for r, t in zip(X, y)]),
                  [0.0] * len(X[0]))


def jacobi(a):
    n = len(a)
    a = [r[:] for r in a]
    v = [[float(i == j) for j in range(n)] for i in range(n)]
    for _ in range(60):
        for p in range(n):
            for q in range(p + 1, n):
                if abs(a[p][q]) < 1e-300:
                    continue
                th = (a[q][q] - a[p][p]) / (2 * a[p][q])
                t = (1 if th >= 0 else -1) / (abs(th) + sqrt(th * th + 1))
                c = 1 / sqrt(t * t + 1)
                s = t * c
                for m in (a, v):
                    for r in m:
                        r[p], r[q] = c * r[p] - s * r[q], s * r[p] + c * r[q]
                a[p], a[q] = ([c * x - s * y for x, y in zip(a[p], a[q])],
                              [s * x + c * y for x, y in zip(a[p], a[q])])
    return [a[i][i] for i in range(n)], v


def terms(*pairs):
    return [{"term": k, "estimate": float(v)} for k, v in pairs]


def named(names, values, *extra):
    return terms(*zip(names.split(), values), *extra)


def reference(method, rows):
    n = len(rows)
    col = {k: [float(r[k]) for r in rows]
           for k in ("mpg", "cyl", "displ", "hp", "weight", "accel", "yr", "origin")}
    mpg, hp, wt = col["mpg"], col["hp"], col["weight"]
    z = {k: standard(v) for k, v in col.items()}

    def Z(*names):
        return [[1.0] + [z[k][i] for k in names] for i in range(n)]

    def D(*columns):
        return [[1.0] + [c[i] for c in columns] for i in range(n)]

    u = [w / 1000 for w in wt]

    if method == "complementary_loglog_regression":
        X = Z("weight", "hp")
        y = [1 if t >= 25 else 0 for t in mpg]

        def score(b):
            out = []
            for r, t in zip(X, y):
                a = exp(min(dot(r, b), 30))
                p = -expm1(-a)
                out.append(a * exp(-a) / p if t else -a)
            return xty(X, out)
        b = newton(score, [0, 0, 0])
        dev = 0.0
        for r, t in zip(X, y):
            a = exp(dot(r, b))
            dev += -2 * (log(-expm1(-a)) if t else -a)
        return named("intercept z_weight z_hp", b, ("deviance", dev))
    if method == "inverse_gaussian_log_link_glm":
        X = Z("weight", "hp")
        b = [log(fsum(mpg) / n), 0.0, 0.0]
        for _ in range(300):
            mu = [exp(dot(r, b)) for r in X]
            working = [dot(r, b) + (t - m) / m for r, t, m in zip(X, mpg, mu)]
            new = ols(X, working, [1 / m for m in mu])
            done = max(abs(a - c) for a, c in zip(new, b)) < 1e-13
            b = new
            if done:
                break
        mu = [exp(dot(r, b)) for r in X]
        return named("intercept z_weight z_hp", b, ("pearson_dispersion", fsum(
            (t - m) ** 2 / m ** 3 for t, m in zip(mpg, mu)) / (n - 3)))
    if method == "proportional_odds_ordinal_logit":
        y = [1 if t < 20 else 2 if t < 28 else 3 for t in mpg]
        x = z["weight"]

        def prob(p, k, v):
            hi = 1.0 if k == 3 else logistic(p[k - 1] - p[2] * v)
            lo = 0.0 if k == 1 else logistic(p[k - 2] - p[2] * v)
            return hi, lo

        def score(p):
            g = [0.0, 0.0, 0.0]
            for k, v in zip(y, x):
                hi, lo = prob(p, k, v)
                q = hi - lo
                dh, dl = hi * (1 - hi), lo * (1 - lo)
                if k < 3:
                    g[k - 1] += dh / q
                if k > 1:
                    g[k - 2] -= dl / q
                g[2] -= v * (dh - dl) / q
            return g
        p = newton(score, [-1.0, 1.0, 0.0])
        ll = fsum(log(prob(p, k, v)[0] - prob(p, k, v)[1]) for k, v in zip(y, x))
        return named("theta_1 theta_2 beta", p, ("log_likelihood", ll))
    if method == "multinomial_baseline_category_logit":
        X = Z("weight", "accel")
        y = [int(o) for o in col["origin"]]

        def probs(p, r):
            e = [1.0, exp(dot(r, p[:3])), exp(dot(r, p[3:]))]
            s = sum(e)
            return [v / s for v in e]

        def score(p):
            P = [probs(p, r) for r in X]
            return [v for k in (2, 3)
                    for v in xty(X, [(t == k) - q[k - 1] for t, q in zip(y, P)])]
        p = newton(score, [0.0] * 6)
        ll = fsum(log(probs(p, r)[t - 1]) for r, t in zip(X, y))
        return named("a_2 b_2 c_2 a_3 b_3 c_3", p, ("log_likelihood", ll))
    if method == "firth_bias_reduced_logistic":
        X = Z("weight", "hp")
        y = [1 if o == 3 else 0 for o in col["origin"]]

        def score(b):
            p = [logistic(dot(r, b)) for r in X]
            w = [v * (1 - v) for v in p]
            inv = inverse(gram(X, w))
            adj = []
            for r, t, v, ww in zip(X, y, p, w):
                h = ww * dot(r, [dot(row, r) for row in inv])
                adj.append(t - v + h * (0.5 - v))
            return xty(X, adj)
        b = newton(score, [0, 0, 0])
        p = [logistic(dot(r, b)) for r in X]
        A = gram(X, [v * (1 - v) for v in p])
        det = (A[0][0] * (A[1][1] * A[2][2] - A[1][2] ** 2)
               - A[0][1] * (A[0][1] * A[2][2] - A[1][2] * A[0][2])
               + A[0][2] * (A[0][1] * A[1][2] - A[1][1] * A[0][2]))
        ll = fsum(log(v if t else 1 - v) for v, t in zip(p, y)) + 0.5 * log(det)
        return named("intercept z_weight z_hp", b, ("penalized_log_likelihood", ll))
    if method == "tobit_right_censored_regression":
        X = Z("weight", "yr")
        cens = [t >= 34 for t in mpg]
        y = [min(t, 34.0) / 10 for t in mpg]

        def score(p):
            d, th = p[:3], p[3]
            a, g_th = [], []
            for r, t, c in zip(X, y, cens):
                e = th * t - dot(r, d)
                if c:
                    m = phi(e) / Phi(-e)
                    a.append(m)
                    g_th.append(-m * t)
                else:
                    a.append(e)
                    g_th.append(1 / th - e * t)
            return xty(X, a) + [fsum(g_th)]
        b0 = ols(X, y)
        s0 = sqrt(fsum(e * e for e in resid(X, y, b0)) / n)
        p = newton(score, [v / s0 for v in b0] + [1 / s0])
        sigma = 10 / p[3]
        return named("intercept z_weight z_yr", [v * sigma for v in p[:3]],
                     ("sigma", sigma), ("censored_count", sum(cens)))
    if method == "huber_m_estimator_regression":
        X = Z("weight", "hp")
        b = ols(X, mpg)
        for _ in range(1000):
            r = resid(X, mpg, b)
            m = median(r)
            s = median([abs(e - m) for e in r]) / 0.6745
            w = [min(1.0, 1.345 * s / abs(e)) if e else 1.0 for e in r]
            new = ols(X, mpg, w)
            done = max(abs(a - c) for a, c in zip(new, b)) < 1e-13
            b = new
            if done:
                break
        r = resid(X, mpg, b)
        m = median(r)
        s = median([abs(e - m) for e in r]) / 0.6745
        return named("intercept z_weight z_hp", b, ("scale", s),
                     ("downweighted_count", sum(abs(e) > 1.345 * s for e in r)))
    if method == "siegel_repeated_median_line":
        inner = [median([(mpg[j] - mpg[i]) / (wt[j] - wt[i]) for j in range(n)
                         if wt[j] != wt[i]]) for i in range(n)]
        s = median(inner)
        return terms(("slope", s), ("intercept", median([t - s * x for t, x in zip(mpg, wt)])))
    if method == "jaeckel_wilcoxon_rank_regression":
        pairs = sorted(((mpg[j] - mpg[i]) / (hp[j] - hp[i]), abs(hp[j] - hp[i]))
                       for i in range(n) for j in range(i + 1, n) if hp[i] != hp[j])
        half = fsum(w for _, w in pairs) / 2
        acc = 0.0
        for i, (s, w) in enumerate(pairs):
            acc += w
            if acc >= half:
                b = s if acc > half else 0.5 * (s + pairs[i + 1][0])
                break
        e = sorted(t - b * x for t, x in zip(mpg, hp))
        disp = fsum((2 * i - n + 1) * v for i, v in enumerate(e)) / (n * (n - 1) / 2)
        return terms(("slope", b), ("intercept", median(e)), ("dispersion", disp))
    if method == "passing_bablok_method_comparison":
        y = col["displ"]
        S = []
        for i in range(n):
            for j in range(i + 1, n):
                dx, dy = hp[j] - hp[i], y[j] - y[i]
                if dx == 0:
                    if dy != 0:
                        S.append(float("inf"))
                elif dy / dx != -1:
                    S.append(dy / dx)
        S.sort()
        N, K = len(S), sum(s < -1 for s in S)
        b = (S[(N + 1) // 2 + K - 1] if N % 2
             else 0.5 * (S[N // 2 + K - 1] + S[N // 2 + K]))
        C = 1.959963984540054 * sqrt(n * (n - 1) * (2 * n + 5) / 18)
        M1 = int((N - C) / 2 + 0.5)
        M2 = N - M1 + 1
        return terms(("slope", b), ("intercept", median([t - b * x for t, x in zip(y, hp)])),
                     ("slope_lower", S[M1 + K - 1]), ("slope_upper", S[M2 + K - 1]))
    if method == "box_tidwell_power_transformation":
        a = 1.0
        for _ in range(100):
            b = ols([[1.0, v ** a] for v in u], mpg)
            g = ols([[1.0, v ** a, v ** a * log(v)] for v in u], mpg)[2]
            a += g / b[1]
            if abs(g / b[1]) < 1e-12:
                break
        X = [[1.0, v ** a] for v in u]
        b = ols(X, mpg)
        return terms(("alpha", a), ("intercept", b[0]), ("slope", b[1]),
                     ("residual_sum_squares", fsum(e * e for e in resid(X, mpg, b))))
    if method == "duan_smearing_retransformation":
        X = D(u, [v / 100 for v in hp])
        y = [log(t) for t in mpg]
        b = ols(X, y)
        f = fsum(exp(e) for e in resid(X, y, b)) / n
        pred = [exp(dot(r, b)) * f for r in X]
        return terms(("smearing_factor", f), ("prediction_3000_100", exp(dot([1, 3, 1], b)) * f),
                     ("mean_smeared_prediction", fsum(pred) / n),
                     ("mean_bias_vs_observed", (fsum(pred) - fsum(mpg)) / n))
    if method == "ramsey_reset_specification_test":
        X = D(u, [v / 100 for v in hp])
        b = ols(X, mpg)
        r0 = fsum(e * e for e in resid(X, mpg, b))
        fit = standard([dot(r, b) for r in X])
        A = [r + [f * f, f ** 3] for r, f in zip(X, fit)]
        r1 = fsum(e * e for e in resid(A, mpg, ols(A, mpg)))
        return terms(("rss_restricted", r0), ("rss_augmented", r1),
                     ("f_statistic", (r0 - r1) / 2 / (r1 / (n - 5))))
    if method == "harvey_collier_recursive_residuals":
        data = sorted(zip(u, mpg), key=lambda p: p[0])
        w = []
        for t in range(2, n):
            X = [[1.0, a] for a, _ in data[:t]]
            y = [c for _, c in data[:t]]
            inv = inverse(gram(X))
            b = [dot(row, xty(X, y)) for row in inv]
            x = [1.0, data[t][0]]
            w.append((data[t][1] - dot(x, b)) / sqrt(1 + dot(x, [dot(row, x) for row in inv])))
        m = len(w)
        mean = fsum(w) / m
        sd = sqrt(fsum((v - mean) ** 2 for v in w) / (m - 1))
        return terms(("mean_recursive_residual", mean),
                     ("sum_squared_recursive_residuals", fsum(v * v for v in w)),
                     ("t_statistic", mean / (sd / sqrt(m))))
    if method == "davidson_mackinnon_j_test":
        A = D(u, col["accel"])
        B = D([v / 100 for v in col["displ"]], [v / 100 for v in hp])
        out = []
        for name, base, other in (("a", A, B), ("b", B, A)):
            bo = ols(other, mpg)
            X = [r + [dot(s, bo)] for r, s in zip(base, other)]
            b = ols(X, mpg)
            s2 = fsum(e * e for e in resid(X, mpg, b)) / (n - len(b))
            out += [("coefficient_test_" + name, b[-1]),
                    ("t_test_" + name, b[-1] / sqrt(s2 * inverse(gram(X))[-1][-1]))]
        return terms(*out)
    if method == "belsley_collinearity_decomposition":
        X = D(col["displ"], hp, wt, col["accel"])
        G = gram(X)
        S = [[G[i][j] / sqrt(G[i][i] * G[j][j]) for j in range(5)] for i in range(5)]
        vals, V = jacobi(S)
        order = sorted(range(5), key=lambda j: -vals[j])
        tot = [sum(V[k][j] ** 2 / vals[j] for j in range(5)) for k in range(5)]
        names = ("intercept", "displ", "hp", "weight", "accel")
        return [{"component": i + 1, "condition_index": sqrt(max(vals) / vals[j]),
                 **{"prop_" + c: V[k][j] ** 2 / vals[j] / tot[k] for k, c in enumerate(names)}}
                for i, j in enumerate(order)]
    if method == "restricted_natural_cubic_spline":
        t = [2.0, 2.4, 2.8, 3.5, 4.4]

        def basis(x):
            def c(a):
                return max(x - a, 0.0) ** 3
            return [1.0, x] + [c(k) - c(t[3]) * (t[4] - k) / (t[4] - t[3])
                               + c(t[4]) * (t[3] - k) / (t[4] - t[3]) for k in t[:3]]
        X = [basis(v) for v in u]
        b = ols(X, mpg)
        return terms(*[(f"fit_{v}", dot(basis(v), b)) for v in (1.8, 2.2, 3.0, 4.0, 4.8)],
                     ("residual_sum_squares", fsum(e * e for e in resid(X, mpg, b))))
    if method == "eilers_marx_pspline_gcv":
        lo, hi = min(hp), max(hp)
        step = (hi - lo) / 20

        def basis(x):
            s = (x - lo) / step
            out = []
            for j in range(23):
                d = abs(s - (j - 1))
                out.append((4 - 6 * d * d + 3 * d ** 3) / 6 if d < 1
                           else (2 - d) ** 3 / 6 if d < 2 else 0.0)
            return out
        B = [basis(v) for v in hp]
        nz = [[j for j, v in enumerate(r) if v] for r in B]
        G = [[0.0] * 23 for _ in range(23)]
        for r, idx in zip(B, nz):
            for i in idx:
                for j in idx:
                    G[i][j] += r[i] * r[j]
        P = [[0.0] * 23 for _ in range(23)]
        for k in range(21):
            for i, a in enumerate((1, -2, 1)):
                for j, c in enumerate((1, -2, 1)):
                    P[k + i][k + j] += a * c
        rhs = xty(B, mpg)
        best = None
        for lam in (0.01, 0.1, 1.0, 10.0, 100.0, 1000.0, 10000.0):
            inv = inverse([[G[i][j] + lam * P[i][j] for j in range(23)] for i in range(23)])
            a = [dot(row, rhs) for row in inv]
            edf = fsum(inv[i][j] * G[j][i] for i in range(23) for j in range(23))
            rss = fsum(e * e for e in resid(B, mpg, a))
            gcv = n * rss / (n - edf) ** 2
            if best is None or gcv < best[0]:
                best = (gcv, lam, edf, a)
        gcv, lam, edf, a = best
        return terms(("lambda", lam), ("edf", edf), ("gcv", gcv),
                     *[(f"fit_{v}", dot(basis(v), a)) for v in (75, 100, 150, 200)])
    if method == "gasser_muller_kernel_regression":
        groups = {}
        for x, t in zip(wt, mpg):
            groups.setdefault(x, []).append(t)
        xs = sorted(groups)
        ys = [fsum(groups[x]) / len(groups[x]) for x in xs]
        s = [(a + b) / 2 for a, b in zip(xs, xs[1:])]
        out = []
        for t in (2000, 2500, 3000, 3500, 4000, 4500):
            cdf = [1.0] + [Phi((t - v) / 150) for v in s] + [0.0]
            out.append({"weight": t,
                        "estimate": fsum(y * (cdf[i] - cdf[i + 1]) for i, y in enumerate(ys))})
        return out
    if method == "normal_inverse_gamma_bayesian_regression":
        X = Z("weight", "hp", "accel")
        P = gram(X)
        for i in range(4):
            P[i][i] += 0.01
        V = inverse(P)
        rhs = xty(X, mpg)
        m = [dot(row, rhs) for row in V]
        an = 2 + n / 2
        bn = 10 + (fsum(t * t for t in mpg) - dot(m, rhs)) / 2
        A, logdet = [r[:] for r in P], 0.0
        for c in range(4):
            logdet += log(A[c][c])
            for i in range(c + 1, 4):
                f = A[i][c] / A[c][c]
                A[i] = [a - f * b for a, b in zip(A[i], A[c])]
        lml = (-n / 2 * log(2 * pi) + 0.5 * (-logdet - 4 * log(100)) + 2 * log(10)
               - an * log(bn) + lgamma(an) - lgamma(2))
        names = ("intercept", "z_weight", "z_hp", "z_accel")
        return terms(*[("mean_" + c, v) for c, v in zip(names, m)],
                     *[("sd_" + c, sqrt(bn / (an - 1) * V[i][i])) for i, c in enumerate(names)],
                     ("posterior_shape", an), ("posterior_scale", bn),
                     ("log_marginal_likelihood", lml))
    if method == "mackay_evidence_approximation_regression":
        names = ("cyl", "displ", "hp", "weight", "accel", "yr")
        X = [[z[k][i] for k in names] for i in range(n)]
        y = [t - fsum(mpg) / n for t in mpg]
        G, rhs = gram(X), xty(X, y)

        def posterior(a, b):
            S = inverse([[b * G[i][j] + (a if i == j else 0) for j in range(6)]
                         for i in range(6)])
            return S, [b * dot(row, rhs) for row in S]
        a = b = 1.0
        for _ in range(500):
            S, m = posterior(a, b)
            g = 6 - a * sum(S[i][i] for i in range(6))
            na = g / dot(m, m)
            nb = (n - g) / fsum(e * e for e in resid(X, y, m))
            done = abs(na / a - 1) < 1e-13 and abs(nb / b - 1) < 1e-13
            a, b = na, nb
            if done:
                break
        S, m = posterior(a, b)
        return terms(("alpha", a), ("beta", b),
                     ("effective_parameters", 6 - a * sum(S[i][i] for i in range(6))),
                     *[("w_" + c, v) for c, v in zip(names, m)])
    if method in ("hajek_inverse_probability_weighting", "augmented_ipw_doubly_robust"):
        X = Z("weight", "accel", "yr")
        T = [1 if o != 1 else 0 for o in col["origin"]]
        g = logit_fit(X, T)
        e = [logistic(dot(r, g)) for r in X]
        if method.startswith("hajek"):
            w1 = [t / p for t, p in zip(T, e)]
            w0 = [(1 - t) / (1 - p) for t, p in zip(T, e)]
            m1, m0 = dot(w1, mpg) / fsum(w1), dot(w0, mpg) / fsum(w0)
            return terms(("mu1", m1), ("mu0", m0), ("ate", m1 - m0),
                         ("ess_treated", fsum(w1) ** 2 / dot(w1, w1)),
                         ("ess_control", fsum(w0) ** 2 / dot(w0, w0)))
        fits = []
        for arm in (1, 0):
            idx = [i for i in range(n) if T[i] == arm]
            b = ols([X[i] for i in idx], [mpg[i] for i in idx])
            fits.append([dot(r, b) for r in X])
        m1, m0 = fits
        psi = [a - c + t * (y - a) / p - (1 - t) * (y - c) / (1 - p)
               for a, c, t, y, p in zip(m1, m0, T, mpg, e)]
        ate = fsum(psi) / n
        return terms(("ate", ate),
                     ("standard_error", sqrt(fsum((v - ate) ** 2 for v in psi) / (n * (n - 1)))),
                     ("regression_only", fsum(a - c for a, c in zip(m1, m0)) / n))
    if method == "limited_information_maximum_likelihood":
        yr = col["yr"]
        X = D(u, yr)
        X1 = D(yr)
        Q = D(yr, col["displ"], col["cyl"])
        r1 = [resid(X1, v, ols(X1, v)) for v in (mpg, u)]
        r = [resid(Q, v, ols(Q, v)) for v in (mpg, u)]
        A = [[dot(a, b) for b in r1] for a in r1]
        B = [[dot(a, b) for b in r] for a in r]
        qa = B[0][0] * B[1][1] - B[0][1] ** 2
        qb = -(A[0][0] * B[1][1] + A[1][1] * B[0][0] - 2 * A[0][1] * B[0][1])
        qc = A[0][0] * A[1][1] - A[0][1] ** 2
        k = (-qb - sqrt(qb * qb - 4 * qa * qc)) / (2 * qa)
        mu = resid(Q, u, ols(Q, u))
        # M X is nonzero only in the endogenous column.
        adj = [[a, b - k * m, c] for (a, b, c), m in zip(X, mu)]
        lhs = [[dot([p[i] for p in adj], [q[j] for q in X]) for j in range(3)] for i in range(3)]
        beta = solve(lhs, [dot([p[i] for p in adj], mpg) for i in range(3)])
        return terms(
            ("kappa", k), ("intercept", beta[0]), ("weight_thousands", beta[1]), ("yr", beta[2]))
    if method == "zellner_seemingly_unrelated_regressions":
        X = [D(u), D([v / 100 for v in hp])]
        Y = [mpg, col["accel"]]
        res = [resid(a, y, ols(a, y)) for a, y in zip(X, Y)]
        S = [[dot(a, b) / n for b in res] for a in res]
        W = inverse(S)
        L = [[W[p][q] * dot([r[i] for r in X[p]], [r[j] for r in X[q]])
              for q in range(2) for j in range(2)] for p in range(2) for i in range(2)]
        R = [fsum(W[p][q] * dot([r[i] for r in X[p]], Y[q]) for q in range(2))
             for p in range(2) for i in range(2)]
        return named("mpg_intercept mpg_weight accel_intercept accel_hp", solve(L, R),
                     ("residual_correlation", S[0][1] / sqrt(S[0][0] * S[1][1])))
    raise ValueError(method)
