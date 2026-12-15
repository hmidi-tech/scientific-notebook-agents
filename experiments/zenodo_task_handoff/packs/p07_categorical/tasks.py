"""Categorical, sampling, missing-data, Bayesian and agreement methods on penguins."""
from math import comb, exp, fsum, lgamma, log, sqrt
from statistics import median

CASES = {}
INPUTS = {}
SP = ["Adelie", "Chinstrap", "Gentoo"]
IS = ["Biscoe", "Dream", "Torgersen"]
YR = ["2007", "2008", "2009"]


def case(name, question, why):
    CASES[name] = {"data": "penguins", "question": question, "why": why}


case("goodman_kruskal_lambda_island_species",
     "Using all rows, cross-classify island by species. Compute Goodman-Kruskal's proportional-reduction-in-error lambda in both directions. For predicting species from island: E1 = n - (largest species total), E2 = sum over islands of (island total - largest species count in that island), lambda = (E1-E2)/E1. For predicting island from species, swap the roles. Also report symmetric lambda = (E1a-E2a + E1b-E2b)/(E1a+E1b), where a and b are the two directions. Return one row with numbers lambda_species_given_island, lambda_island_given_species, lambda_symmetric.",
     "Modal-prediction error reduction, an asymmetric nominal association measure.")
case("goodman_kruskal_tau_concentration",
     "Using all rows, cross-classify island (predictor) by species (response) with proportions p_ij = n_ij/n. Compute the Goodman-Kruskal tau (concentration coefficient) for species given island: V = 1 - sum_j p_+j^2, W = 1 - sum_i sum_j p_ij^2/p_i+, tau = (V-W)/V. Also report the Light-Margolin CATANOVA statistic C = (n-1)*(J-1)*tau, where J = number of species. Return one row with numbers marginal_gini_variation (V), conditional_gini_variation (W), tau, catanova_statistic and integer degrees_of_freedom = (I-1)*(J-1), I = number of islands.",
     "Gini-variation based explained-variation measure with its CATANOVA test statistic.")
case("theil_uncertainty_coefficient",
     "Using all rows, cross-classify species by island and compute Shannon entropies with natural logarithms (0 log 0 = 0): H_species, H_island, H_joint. Mutual information I = H_species + H_island - H_joint. Report uncertainty coefficients U(species|island) = I/H_species, U(island|species) = I/H_island and symmetric U = 2I/(H_species+H_island). Return one row with numbers mutual_information_nats, u_species_given_island, u_island_given_species, u_symmetric.",
     "Information-theoretic nominal association normalised by marginal entropy.")
case("cochran_armitage_trend_male_by_mass",
     "Keep rows whose sex and body_mass_g are not NA. Assign ordered mass classes by fixed cut points: class score 1 if mass < 3600, 2 if 3600 <= mass < 4200, 3 if 4200 <= mass < 4800, 4 if mass >= 4800. Perform the Cochran-Armitage test for a linear trend in the proportion male: with class totals n_i, male counts r_i, scores s_i, N total, p = sum r_i / N, T = sum s_i*(r_i - n_i*p), Var = p*(1-p)*(sum n_i*s_i^2 - (sum n_i*s_i)^2/N), z = T/sqrt(Var). Return one row with integer n, numbers pooled_male_proportion (p), trend_statistic (T), variance (Var), z.",
     "Score test for a monotone trend in binomial proportions over ordered classes.")
case("cohen_kappa_mass_rule_sex",
     "Keep rows whose sex and body_mass_g are not NA. Rater A is the recorded sex. Rater B labels a penguin male if its body_mass_g is strictly greater than the median body mass of the kept rows of its own species, otherwise female. Compute Cohen's kappa = (po-pe)/(1-pe), with po the observed agreement and pe the sum over the two labels of the product of the two raters' marginal proportions. Also report the simple large-sample standard error sqrt(po*(1-po)/(n*(1-pe)^2)). Return one row with integer n and numbers observed_agreement, expected_agreement, kappa, standard_error.",
     "Chance-corrected agreement between two nominal classifications.")
case("krippendorff_alpha_three_measurement_raters",
     "Keep rows with non-NA species, bill_length_mm, bill_depth_mm and body_mass_g. For each species compute the median of each of these three measurements over its kept rows. Three binary raters label each penguin 1 if the measurement is strictly greater than its species median, else 0 (rater 1 bill length, rater 2 bill depth, rater 3 body mass). Compute Krippendorff's alpha for nominal data with no missing ratings: build the coincidence matrix where each penguin contributes every ordered pair of ratings from two different raters with weight 1/(3-1); with category totals n_c and n = sum n_c, Do = (off-diagonal sum)/n, De = sum_{c != k} n_c*n_k/(n*(n-1)), alpha = 1 - Do/De. Return one row with integer n_units, numbers observed_disagreement, expected_disagreement, alpha.",
     "Coincidence-matrix reliability coefficient for multiple raters.")
case("one_way_intraclass_correlation_bill_depth",
     "Keep rows with non-NA bill_depth_mm. Treat each distinct (species, island, year) combination as a random group. Compute the one-way random-effects ANOVA intraclass correlation for unbalanced data: MSB = sum n_g*(mean_g - grand_mean)^2/(k-1), MSW = within-group sum of squares/(N-k), n0 = (N - sum n_g^2/N)/(k-1), ICC = (MSB-MSW)/(MSB+(n0-1)*MSW). Return one row with integers n_groups, n and numbers ms_between, ms_within, effective_group_size (n0), icc.",
     "Variance-components estimate of within-group resemblance with unbalanced groups.")
case("woolf_homogeneity_of_odds_ratios",
     "Keep rows with non-NA sex and flipper_length_mm. Within each species form a 2x2 table: exposure = male (vs female), outcome = flipper length strictly greater than that species' median flipper length among kept rows. Add 0.5 to every cell of every table. For each species log odds ratio L = log(a*d/(b*c)) with a = male and long, b = male and not long, c = female and long, d = female and not long; weight w = 1/(1/a+1/b+1/c+1/d). Woolf's pooled log OR = sum w*L / sum w; homogeneity statistic X = sum w*(L - pooled)^2 with 2 degrees of freedom and p-value exp(-X/2). Natural logs. Return one row per species in alphabetical order with string species, numbers log_odds_ratio, weight, pooled_log_odds_ratio, homogeneity_statistic, p_value (the last three repeated on every row).",
     "Inverse-variance test of whether stratum odds ratios are equal.")
case("haberman_adjusted_residuals_island_year",
     "Using all rows, cross-classify island by year. For each cell compute expected count E = row_total*column_total/n and Haberman's adjusted standardized residual (O-E)/sqrt(E*(1-row_total/n)*(1-column_total/n)). Return 9 rows ordered by island (alphabetical) then year (ascending) with strings island, year, integer observed, numbers expected, adjusted_residual.",
     "Cell-level asymptotically standard-normal residuals that localise departures from independence.")
case("dirichlet_multinomial_independence_bayes_factor",
     "Keep rows with non-NA sex and cross-classify island (3 rows) by sex (2 columns). Compute natural-log marginal likelihoods of the observed ordered sequence (no multinomial coefficient). Saturated model: a uniform Dirichlet(1,...,1) prior on all 6 cell probabilities, ML = Gamma(6)/Gamma(n+6) * product over cells Gamma(n_ij+1). Independence model: independent uniform Dirichlet priors on row and column probabilities, ML = [Gamma(3)/Gamma(n+3) * product_i Gamma(n_i+ + 1)] * [Gamma(2)/Gamma(n+2) * product_j Gamma(n_+j + 1)]. Return one row with numbers log_ml_independence, log_ml_saturated, log_bayes_factor_01 (independence minus saturated), posterior_probability_independence assuming equal prior model odds.",
     "Conjugate Bayesian test of independence in a contingency table.")
case("beta_posterior_superiority_probability",
     "Keep rows with non-NA sex. Let pA be the probability of male among Chinstrap penguins on Dream island and pB the probability of male among Adelie penguins on Dream island. Give each a uniform Beta(1,1) prior and binomial likelihood. Compute exactly (no simulation) the posterior probability P(pA > pB) for independent posteriors Beta(aA,bA), Beta(aB,bB), and the posterior means of pA and pB. Return one row with integers male_a, total_a, male_b, total_b and numbers posterior_mean_a, posterior_mean_b, probability_a_exceeds_b.",
     "Exact Bayesian comparison of two proportions from conjugate posteriors.")
case("beta_equal_tailed_credible_interval",
     "Restrict to rows on Torgersen island. Separately for each year (2007, 2008, 2009), let x be the number of female penguins and m the number with non-NA sex. With a uniform Beta(1,1) prior the posterior for the female proportion is Beta(x+1, m-x+1). Compute its exact equal-tailed 95% credible interval (the 0.025 and 0.975 quantiles of the Beta posterior, solved to full double precision; not a normal approximation). Return 3 rows ordered by year with string year, integers female, known_sex, numbers lower, upper.",
     "Exact Bayesian interval from inversion of the Beta posterior distribution function.")
case("normal_inverse_gamma_conjugate_update",
     "For each species use non-NA flipper_length_mm. Model data as Normal(mu, s2) with a Normal-Inverse-Gamma prior: mu | s2 ~ Normal(m0=200, s2/k0) with k0=1, s2 ~ Inverse-Gamma(shape a0=2, scale b0=50). Compute the posterior: kn = k0+n, mn = (k0*m0 + n*xbar)/kn, an = a0 + n/2, bn = b0 + 0.5*sum(x-xbar)^2 + k0*n*(xbar-m0)^2/(2*kn). The posterior predictive for a new observation is Student-t with 2*an degrees of freedom, location mn and squared scale bn*(kn+1)/(an*kn). Return one row per species alphabetically with string species, integer n, numbers posterior_mean, posterior_shape, posterior_scale, predictive_scale (square root of the squared scale).",
     "Joint conjugate inference for unknown Gaussian mean and variance.")
case("schwarz_bic_model_weights_adelie_flipper",
     "Keep Adelie rows with non-NA flipper_length_mm and sex. Compare four Gaussian linear models for flipper_length_mm with common error variance, fitted by maximum likelihood: 'null' (one mean), 'sex' (one mean per sex), 'island' (one mean per island), 'year' (one mean per year). BIC = -2*loglik + k*log(n), loglik = -n/2*(log(2*pi*RSS/n)+1), k = number of means + 1 (variance). delta = BIC - min BIC; Schwarz weight = exp(-delta/2)/sum exp(-delta/2). Return 4 rows in the order listed with string model, integer parameters, numbers bic, delta_bic, weight.",
     "Information-criterion approximation to posterior model probabilities.")
case("waic_beta_bernoulli_sex_ratio",
     "Keep rows with non-NA sex; outcome y=1 if male. Compare two Bernoulli models with uniform Beta(1,1) priors: 'pooled' (one probability) and 'by_island_species' (one probability per observed island-species combination). Compute WAIC exactly from the Beta posteriors (no sampling). For an observation in a group with posterior Beta(a,b): its pointwise predictive density is a/(a+b) if y=1, else b/(a+b); its penalty is the posterior variance of the log likelihood, trigamma(a)-trigamma(a+b) if y=1, else trigamma(b)-trigamma(a+b). lppd = sum of log predictive densities, p_waic = sum of penalties, WAIC = -2*(lppd - p_waic). Return 2 rows in the order listed with string model, numbers lppd, p_waic, waic.",
     "Fully Bayesian predictive information criterion in closed form.")
case("manski_worst_case_bounds_male_share",
     "For each species, some sex values are NA. Without any assumption on the missingness mechanism, compute Manski's worst-case identification bounds on the proportion male: lower = males/N, upper = (males + missing)/N, where N counts all rows of the species. Also report the complete-case estimate males/(N-missing). Then bound the contrast Gentoo minus Adelie: [lower_Gentoo - upper_Adelie, upper_Gentoo - lower_Adelie]. Return 4 rows: the three species alphabetically then a row named 'Gentoo_minus_Adelie'. Keys: string quantity, numbers lower, upper, complete_case (for the contrast row the difference of complete-case estimates).",
     "Assumption-free partial identification under missing data.")
case("response_propensity_cell_weighting",
     "A unit responds if its sex is not NA. Consider only rows with non-NA body_mass_g. Form adjustment cells by (species, island). In each cell the response propensity is responders/all. Estimate the mean body mass of the full set of rows using responders only with the Hajek inverse-propensity estimator sum(y/p)/sum(1/p). Also report the unweighted responder mean, the full-data mean over all rows considered, and Kish's effective sample size (sum w)^2/sum w^2 with w = 1/p over responders. Return one row with integers n_all, n_respondents and numbers ipw_mean, respondent_mean, full_mean, effective_sample_size.",
     "Nonresponse correction by inverse estimated response propensities.")
case("fractional_hot_deck_sex_imputation",
     "Consider rows with non-NA body_mass_g. Use fully efficient fractional hot-deck imputation for missing sex within (species, island) cells: each row with NA sex is split into a male record with fractional weight q and a female record with weight 1-q, where q is the proportion male among rows with known sex in its cell; rows with known sex have weight 1 for their sex. Return 2 rows for sex 'female' then 'male' with string sex, number total_weight, number weighted_mean_body_mass, number complete_case_mean_body_mass.",
     "Donor-distribution imputation carrying fractional weights instead of random draws.")
case("delta_adjusted_tipping_point_male_share",
     "Let n be all rows, m the rows with NA sex, and p_obs the proportion male among rows with known sex. Under a pattern-mixture model the male probability among missing rows is expit(logit(p_obs) + delta), natural log odds. For delta = -2, -1, 0, 1, 2 compute the overall male proportion (males_observed + m*p_missing)/n. Return 5 rows in that order with integer delta, numbers missing_male_probability, overall_male_proportion.",
     "Sensitivity analysis for not-missing-at-random mechanisms.")
case("hartley_ross_unbiased_ratio_estimator",
     "Population: rows with non-NA body_mass_g and flipper_length_mm, in data order, N of them. Sample: the population rows at 1-based positions 1, 8, 15, ... (every 7th). Auxiliary x = flipper length with known population mean Xbar; y = body mass. With r_i = y_i/x_i, rbar = mean of r_i over the sample, ybar, xbar sample means: Hartley-Ross estimate of the population mean of y = rbar*Xbar + n*(N-1)/(N*(n-1))*(ybar - rbar*xbar). Also report the classical ratio estimate Xbar*ybar/xbar. Return one row with integers population_size, sample_size and numbers hartley_ross_mean, classical_ratio_mean, mean_of_ratios_estimate (rbar*Xbar).",
     "Design-unbiased correction of the mean-of-ratios estimator.")
case("neyman_optimal_allocation_variance",
     "Population: rows with non-NA body_mass_g, stratified by species. Total sample size n=60, simple random sampling without replacement within strata. With N_h, W_h = N_h/N and S_h (standard deviation with denominator N_h-1): Neyman allocation n_h = n*N_h*S_h/sum(N_k*S_k), proportional allocation n_h = n*W_h; keep both unrounded. Variance of the stratified mean = sum W_h^2*S_h^2/n_h*(1 - n_h/N_h). Also compute the SRS variance S^2/n*(1-n/N) for the unstratified population. Return one row per species alphabetically with string species, numbers neyman_n, proportional_n, variance_neyman, variance_proportional, variance_srs (variances repeated on each row).",
     "Optimal stratified sample allocation and its design-variance gain.")
case("hansen_hurwitz_pps_systematic",
     "Population: rows with non-NA body_mass_g and flipper_length_mm in data order. Size measure x = flipper length; X = total of x. Draw n=25 units by systematic probability-proportional-to-size selection: step = X/n, selection points step/2 + k*step for k=0..n-1; a point selects the first unit whose cumulative size is greater than or equal to it. Estimate the population total of body mass with the Hansen-Hurwitz estimator (1/n)*sum y_i/p_i, p_i = x_i/X, with the with-replacement variance approximation sum (y_i/p_i - estimate)^2/(n*(n-1)). Return one row with numbers estimated_total, standard_error, true_total and integer sum_of_selected_positions (1-based population positions).",
     "Unequal-probability sampling estimator based on draw probabilities.")
case("cluster_ratio_estimator_design_effect",
     "Population-as-sample: rows with non-NA body_mass_g. Treat each distinct (species, island, year) combination as a sampled cluster (k clusters, N elements, no finite population correction). Ratio-to-size estimate of the mean ybar = total y / N. Linearised cluster variance = k/(k-1) * sum_c (y_c - ybar*n_c)^2 / N^2, with y_c the cluster total and n_c its size. Element-sampling variance = s^2/N with s^2 using denominator N-1. Design effect = cluster variance / element variance. Return one row with integers clusters, elements and numbers mean, cluster_variance, srs_variance, design_effect, effective_sample_size = N/design_effect.",
     "Taylor-linearised variance showing information loss from clustering.")
case("successive_difference_systematic_variance",
     "Population: rows with non-NA bill_length_mm in data order, N of them. Take the systematic sample at 1-based positions 3, 9, 15, ... (every 6th), n units. Estimate the variance of the sample mean two ways: successive-difference estimator (1-n/N)/n * sum_{i=2}^{n} (y_i - y_{i-1})^2 / (2*(n-1)), and the SRS formula (1-n/N)*s^2/n with s^2 using denominator n-1. Return one row with integer sample_size and numbers sample_mean, successive_difference_variance, srs_formula_variance.",
     "Variance estimator that accounts for trend in an ordered systematic sample.")


def count(rows, a, b):
    t = {}
    for r in rows:
        t[r[a], r[b]] = t.get((r[a], r[b]), 0) + 1
    A = sorted({r[a] for r in rows})
    B = sorted({r[b] for r in rows})
    return A, B, [[t.get((i, j), 0) for j in B] for i in A]


def have(rows, *c):
    return [r for r in rows if all(r[k] != "NA" for k in c)]


def mean(x):
    return fsum(x) / len(x)


def ss(x):
    m = mean(x)
    return fsum((v - m) ** 2 for v in x)


def groups(rows, keys):
    g = {}
    for r in rows:
        g.setdefault(tuple(r[k] for k in keys), []).append(r)
    return g


def meds(rows, col):
    return {s: median(float(r[col]) for r in rows if r["species"] == s) for s in SP}


def beta_cdf(p, a, b):
    m = a + b - 1
    return fsum(comb(m, j) * p ** j * (1 - p) ** (m - j) for j in range(a, m + 1))


def quantile(q, a, b):
    lo, hi = 0.0, 1.0
    for _ in range(100):
        mid = (lo + hi) / 2
        if beta_cdf(mid, a, b) < q:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def reference(method, rows):
    n = len(rows)
    if method == "goodman_kruskal_lambda_island_species":
        _, _, t = count(rows, "island", "species")
        def errs(t):
            return n - max(map(sum, zip(*t))), sum(sum(r) - max(r) for r in t)
        a, b = errs(t), errs([list(c) for c in zip(*t)])
        return [{"lambda_species_given_island": (a[0] - a[1]) / a[0],
                 "lambda_island_given_species": (b[0] - b[1]) / b[0],
                 "lambda_symmetric": (a[0] - a[1] + b[0] - b[1]) / (a[0] + b[0])}]
    if method == "goodman_kruskal_tau_concentration":
        A, B, t = count(rows, "island", "species")
        V = 1 - fsum((sum(c) / n) ** 2 for c in zip(*t))
        W = 1 - fsum((v / n) ** 2 / (sum(r) / n) for r in t for v in r)
        tau = (V - W) / V
        return [{"marginal_gini_variation": V, "conditional_gini_variation": W, "tau": tau,
                 "catanova_statistic": (n - 1) * (len(B) - 1) * tau,
                 "degrees_of_freedom": (len(A) - 1) * (len(B) - 1)}]
    if method == "theil_uncertainty_coefficient":
        _, _, t = count(rows, "species", "island")
        def H(c):
            return -fsum(v / n * log(v / n) for v in c if v)
        hs, hi, hj = H([sum(r) for r in t]), H([sum(c) for c in zip(*t)]), H([v for r in t for v in r])
        I = hs + hi - hj
        return [{"mutual_information_nats": I, "u_species_given_island": I / hs,
                 "u_island_given_species": I / hi, "u_symmetric": 2 * I / (hs + hi)}]
    if method == "cochran_armitage_trend_male_by_mass":
        d = have(rows, "sex", "body_mass_g")
        pts = []
        for r in d:
            m = float(r["body_mass_g"])
            pts.append((1 + (m >= 3600) + (m >= 4200) + (m >= 4800), r["sex"] == "male"))
        N = len(pts)
        p = sum(y for _, y in pts) / N
        T = fsum(s * (y - p) for s, y in pts)
        var = p * (1 - p) * (sum(s * s for s, _ in pts) - sum(s for s, _ in pts) ** 2 / N)
        z = T / sqrt(var)
        return [{"n": N, "pooled_male_proportion": p, "trend_statistic": T, "variance": var, "z": z}]
    if method == "cohen_kappa_mass_rule_sex":
        d = have(rows, "sex", "body_mass_g")
        md = meds(d, "body_mass_g")
        pr = [(r["sex"] == "male", float(r["body_mass_g"]) > md[r["species"]]) for r in d]
        N = len(pr)
        po = sum(a == b for a, b in pr) / N
        a = sum(x for x, _ in pr) / N
        b = sum(y for _, y in pr) / N
        pe = a * b + (1 - a) * (1 - b)
        return [{"n": N, "observed_agreement": po, "expected_agreement": pe,
                 "kappa": (po - pe) / (1 - pe), "standard_error": sqrt(po * (1 - po) / (N * (1 - pe) ** 2))}]
    if method == "krippendorff_alpha_three_measurement_raters":
        cols = ["bill_length_mm", "bill_depth_mm", "body_mass_g"]
        d = have(rows, "species", *cols)
        md = {c: meds(d, c) for c in cols}
        tot = [0, 0]
        off = 0.0
        for r in d:
            v = [int(float(r[c]) > md[c][r["species"]]) for c in cols]
            ones = sum(v)
            tot[1] += ones
            tot[0] += 3 - ones
            off += 2 * ones * (3 - ones) / 2
        N = sum(tot)
        do = off / N
        de = 2 * tot[0] * tot[1] / (N * (N - 1))
        return [{"n_units": len(d), "observed_disagreement": do, "expected_disagreement": de, "alpha": 1 - do / de}]
    if method == "one_way_intraclass_correlation_bill_depth":
        d = have(rows, "bill_depth_mm")
        g = [[float(r["bill_depth_mm"]) for r in v] for v in groups(d, ["species", "island", "year"]).values()]
        N, k = len(d), len(g)
        gm = mean([float(r["bill_depth_mm"]) for r in d])
        msb = fsum(len(v) * (mean(v) - gm) ** 2 for v in g) / (k - 1)
        msw = fsum(ss(v) for v in g) / (N - k)
        n0 = (N - sum(len(v) ** 2 for v in g) / N) / (k - 1)
        return [{"n_groups": k, "n": N, "ms_between": msb, "ms_within": msw, "effective_group_size": n0,
                 "icc": (msb - msw) / (msb + (n0 - 1) * msw)}]
    if method == "woolf_homogeneity_of_odds_ratios":
        d = have(rows, "sex", "flipper_length_mm")
        md = meds(d, "flipper_length_mm")
        res = []
        for s in SP:
            c = [0.5] * 4
            for r in d:
                if r["species"] == s:
                    c[2 * (r["sex"] != "male") + (not float(r["flipper_length_mm"]) > md[s])] += 1
            a, b, cc, dd = c
            res.append((s, log(a * dd / (b * cc)), 1 / (1 / a + 1 / b + 1 / cc + 1 / dd)))
        pooled = fsum(L * w for _, L, w in res) / fsum(w for _, _, w in res)
        X = fsum(w * (L - pooled) ** 2 for _, L, w in res)
        return [{"species": s, "log_odds_ratio": L, "weight": w, "pooled_log_odds_ratio": pooled,
                 "homogeneity_statistic": X, "p_value": exp(-X / 2)} for s, L, w in res]
    if method == "haberman_adjusted_residuals_island_year":
        A, B, t = count(rows, "island", "year")
        out = []
        for i, a in enumerate(A):
            for j, b in enumerate(B):
                R, C = sum(t[i]), sum(x[j] for x in t)
                E = R * C / n
                out.append({"island": a, "year": b, "observed": t[i][j], "expected": E,
                            "adjusted_residual": (t[i][j] - E) / sqrt(E * (1 - R / n) * (1 - C / n))})
        return out
    if method == "dirichlet_multinomial_independence_bayes_factor":
        d = have(rows, "sex")
        _, _, t = count(d, "island", "sex")
        N = len(d)
        sat = lgamma(6) - lgamma(N + 6) + fsum(lgamma(v + 1) for r in t for v in r)
        ind = (lgamma(3) - lgamma(N + 3) + fsum(lgamma(sum(r) + 1) for r in t)
               + lgamma(2) - lgamma(N + 2) + fsum(lgamma(sum(c) + 1) for c in zip(*t)))
        return [{"log_ml_independence": ind, "log_ml_saturated": sat, "log_bayes_factor_01": ind - sat,
                 "posterior_probability_independence": 1 / (1 + exp(sat - ind))}]
    if method == "beta_posterior_superiority_probability":
        d = [r for r in have(rows, "sex") if r["island"] == "Dream"]
        v = []
        for s in ["Chinstrap", "Adelie"]:
            g = [r for r in d if r["species"] == s]
            v.append((sum(r["sex"] == "male" for r in g), len(g)))
        (xa, na), (xb, nb) = v
        a1, b1, a2, b2 = xa + 1, na - xa + 1, xb + 1, nb - xb + 1
        def lb(a, b):
            return lgamma(a) + lgamma(b) - lgamma(a + b)
        # P(pA > pB) for integer posterior parameters
        pr = fsum(exp(lb(a2 + i, b1 + b2) - log(b1 + i) - lb(1 + i, b1) - lb(a2, b2)) for i in range(a1))
        return [{"male_a": xa, "total_a": na, "male_b": xb, "total_b": nb,
                 "posterior_mean_a": a1 / (a1 + b1), "posterior_mean_b": a2 / (a2 + b2),
                 "probability_a_exceeds_b": pr}]
    if method == "beta_equal_tailed_credible_interval":
        out = []
        for y in YR:
            g = [r for r in have(rows, "sex") if r["island"] == "Torgersen" and r["year"] == y]
            x, m = sum(r["sex"] == "female" for r in g), len(g)
            out.append({"year": y, "female": x, "known_sex": m,
                        "lower": quantile(0.025, x + 1, m - x + 1), "upper": quantile(0.975, x + 1, m - x + 1)})
        return out
    if method == "normal_inverse_gamma_conjugate_update":
        out = []
        for s in SP:
            x = [float(r["flipper_length_mm"]) for r in have(rows, "flipper_length_mm") if r["species"] == s]
            m = len(x)
            kn = 1 + m
            an = 2 + m / 2
            bn = 50 + 0.5 * ss(x) + m * (mean(x) - 200) ** 2 / (2 * kn)
            out.append({"species": s, "n": m, "posterior_mean": (200 + fsum(x)) / kn, "posterior_shape": an,
                        "posterior_scale": bn, "predictive_scale": sqrt(bn * (kn + 1) / (an * kn))})
        return out
    if method == "schwarz_bic_model_weights_adelie_flipper":
        d = [r for r in have(rows, "flipper_length_mm", "sex") if r["species"] == "Adelie"]
        N = len(d)
        res = []
        for name, keys in [("null", []), ("sex", ["sex"]), ("island", ["island"]), ("year", ["year"])]:
            g = groups(d, keys)
            rss = fsum(ss([float(r["flipper_length_mm"]) for r in v]) for v in g.values())
            k = len(g) + 1
            res.append((name, k, N * (log(2 * 3.141592653589793 * rss / N) + 1) + k * log(N)))
        mn = min(b for *_, b in res)
        z = fsum(exp(-(b - mn) / 2) for *_, b in res)
        return [{"model": m, "parameters": k, "bic": b, "delta_bic": b - mn, "weight": exp(-(b - mn) / 2) / z} for m, k, b in res]
    if method == "waic_beta_bernoulli_sex_ratio":
        d = have(rows, "sex")
        out = []
        for name, keys in [("pooled", []), ("by_island_species", ["island", "species"])]:
            lp, pw = [], []
            for v in groups(d, keys).values():
                x = sum(r["sex"] == "male" for r in v)
                a, b = x + 1, len(v) - x + 1
                for c, h in [(x, a), (len(v) - x, b)]:
                    lp.append(c * log(h / (a + b)))
                    pw.append(c * fsum(1 / j ** 2 for j in range(h, a + b)))
            l, p = fsum(lp), fsum(pw)
            out.append({"model": name, "lppd": l, "p_waic": p, "waic": -2 * (l - p)})
        return out
    if method == "manski_worst_case_bounds_male_share":
        out = []
        for s in SP:
            g = [r for r in rows if r["species"] == s]
            m = sum(r["sex"] == "male" for r in g)
            u = sum(r["sex"] == "NA" for r in g)
            out.append({"quantity": s, "lower": m / len(g), "upper": (m + u) / len(g), "complete_case": m / (len(g) - u)})
        a, g = out[0], out[2]
        out.append({"quantity": "Gentoo_minus_Adelie", "lower": g["lower"] - a["upper"],
                    "upper": g["upper"] - a["lower"], "complete_case": g["complete_case"] - a["complete_case"]})
        return out
    if method == "response_propensity_cell_weighting":
        d = have(rows, "body_mass_g")
        w, y = [], []
        for v in groups(d, ["species", "island"]).values():
            resp = [float(r["body_mass_g"]) for r in v if r["sex"] != "NA"]
            for q in resp:
                y.append(q)
                w.append(len(v) / len(resp))
        sw = fsum(w)
        return [{"n_all": len(d), "n_respondents": len(y), "ipw_mean": fsum(a * b for a, b in zip(w, y)) / sw,
                 "respondent_mean": mean(y), "full_mean": mean([float(r["body_mass_g"]) for r in d]),
                 "effective_sample_size": sw ** 2 / fsum(a * a for a in w)}]
    if method == "fractional_hot_deck_sex_imputation":
        d = have(rows, "body_mass_g")
        acc = {"female": [], "male": []}
        for v in groups(d, ["species", "island"]).values():
            known = [r for r in v if r["sex"] != "NA"]
            q = sum(r["sex"] == "male" for r in known) / len(known)
            for r in v:
                y = float(r["body_mass_g"])
                if r["sex"] == "NA":
                    acc["male"].append((q, y))
                    acc["female"].append((1 - q, y))
                else:
                    acc[r["sex"]].append((1.0, y))
        return [{"sex": s, "total_weight": fsum(w for w, _ in v),
                 "weighted_mean_body_mass": fsum(w * y for w, y in v) / fsum(w for w, _ in v),
                 "complete_case_mean_body_mass": mean([float(r["body_mass_g"]) for r in d if r["sex"] == s])}
                for s, v in acc.items()]
    if method == "delta_adjusted_tipping_point_male_share":
        m = sum(r["sex"] == "NA" for r in rows)
        x = sum(r["sex"] == "male" for r in rows)
        p = x / (n - m)
        out = []
        for dl in [-2, -1, 0, 1, 2]:
            q = 1 / (1 + exp(-(log(p / (1 - p)) + dl)))
            out.append({"delta": dl, "missing_male_probability": q, "overall_male_proportion": (x + m * q) / n})
        return out
    if method == "hartley_ross_unbiased_ratio_estimator":
        d = have(rows, "body_mass_g", "flipper_length_mm")
        pairs = [(float(r["flipper_length_mm"]), float(r["body_mass_g"])) for r in d]
        s = pairs[::7]
        N, m = len(pairs), len(s)
        X = mean([x for x, _ in pairs])
        xb, yb = mean([x for x, _ in s]), mean([y for _, y in s])
        rb = mean([y / x for x, y in s])
        return [{"population_size": N, "sample_size": m,
                 "hartley_ross_mean": rb * X + m * (N - 1) / (N * (m - 1)) * (yb - rb * xb),
                 "classical_ratio_mean": X * yb / xb, "mean_of_ratios_estimate": rb * X}]
    if method == "neyman_optimal_allocation_variance":
        d = have(rows, "body_mass_g")
        N = len(d)
        st = []
        for s in SP:
            x = [float(r["body_mass_g"]) for r in d if r["species"] == s]
            st.append((s, len(x), sqrt(ss(x) / (len(x) - 1))))
        tot = fsum(a * b for _, a, b in st)
        ney = [60 * a * b / tot for _, a, b in st]
        pro = [60 * a / N for _, a, _ in st]
        def var(al):
            return fsum((a / N) ** 2 * b * b / h * (1 - h / a) for (_, a, b), h in zip(st, al))
        srs = ss([float(r["body_mass_g"]) for r in d]) / (N - 1) / 60 * (1 - 60 / N)
        return [{"species": t[0], "neyman_n": a, "proportional_n": b, "variance_neyman": var(ney),
                 "variance_proportional": var(pro), "variance_srs": srs} for t, a, b in zip(st, ney, pro)]
    if method == "hansen_hurwitz_pps_systematic":
        d = have(rows, "body_mass_g", "flipper_length_mm")
        x = [float(r["flipper_length_mm"]) for r in d]
        y = [float(r["body_mass_g"]) for r in d]
        X = fsum(x)
        sel, cum, i = [], x[0], 0
        for k in range(25):
            pt = X / 25 / 2 + k * (X / 25)
            while cum < pt:
                i += 1
                cum += x[i]
            sel.append(i)
        z = [y[i] * X / x[i] for i in sel]
        return [{"estimated_total": mean(z), "standard_error": sqrt(ss(z) / (25 * 24)), "true_total": fsum(y),
                 "sum_of_selected_positions": sum(i + 1 for i in sel)}]
    if method == "cluster_ratio_estimator_design_effect":
        d = have(rows, "body_mass_g")
        g = [[float(r["body_mass_g"]) for r in v] for v in groups(d, ["species", "island", "year"]).values()]
        y = [float(r["body_mass_g"]) for r in d]
        N, k, yb = len(y), len(g), mean(y)
        vc = k / (k - 1) * fsum((fsum(v) - yb * len(v)) ** 2 for v in g) / N ** 2
        ve = ss(y) / (N - 1) / N
        return [{"clusters": k, "elements": N, "mean": yb, "cluster_variance": vc, "srs_variance": ve,
                 "design_effect": vc / ve, "effective_sample_size": N / (vc / ve)}]
    if method == "successive_difference_systematic_variance":
        y = [float(r["bill_length_mm"]) for r in have(rows, "bill_length_mm")]
        s = y[2::6]
        N, m = len(y), len(s)
        f = 1 - m / N
        return [{"sample_size": m, "sample_mean": mean(s),
                 "successive_difference_variance": f / m * fsum((b - a) ** 2 for a, b in zip(s, s[1:])) / (2 * (m - 1)),
                 "srs_formula_variance": f * ss(s) / (m - 1) / m}]
    raise ValueError(method)
