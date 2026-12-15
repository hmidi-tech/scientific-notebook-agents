"""Life and earth science quantitative methods on synthetic inputs."""
from math import erf, exp, fsum, lgamma, log, pi, sqrt

CASES = {}
INPUTS = {}


def case(name, nb, cell, question, why, header, rows):
    CASES[name] = {"data": "synthetic", "input": name, "notebook": nb, "cell": cell,
                   "question": question, "why": why}
    INPUTS[name] = header + "\n" + "".join(
        ",".join(str(v) for v in r) + "\n" for r in rows)


# ---------------- hydrology ----------------
case("gamma_response_recharge_convolution", "22860", 3,
     "Rows are consecutive days (day, recharge_mm). A groundwater head response uses the Gamma impulse response "
     "with gain A=0.8, shape n=2 and scale a=3 days. The step response is S(t)=A*P(2,t/3), where P(2,x)=1-exp(-x)*(1+x). "
     "The block response for lag k=0,1,2,... is B_k=S(k+1)-S(k) (no cutoff). Head contribution on day i (days in order) is "
     "h_i=sum_{j<=i} recharge_j*B_{i-j}, assuming zero recharge before the first row. Output one row: peak_head (number, max h_i), "
     "peak_day (integer day of the first maximum), final_head (number, h on the last day), mean_head (number, mean of all h_i).",
     "Predefined-response-function transfer modelling of groundwater heads by block-response convolution.",
     "day,recharge_mm",
     list(enumerate([0, 5, 12, 0, 0, 3, 0, 0, 20, 7, 0, 0, 0, 1, 9, 0, 0, 0, 4, 0, 0, 0], 1)))

case("nash_cascade_moment_identification", "22860", 3,
     "Rows give a storm on equal 1-hour intervals: interval (1,2,...), excess_rain and direct_runoff (same depth units; zero where none). "
     "Identify a Nash cascade of linear reservoirs by the method of moments. Treat each value as concentrated at the interval midpoint t=interval-0.5. "
     "For each series compute the first moment about the origin M1=sum(t*v)/sum(v) and the second central moment V=sum((t-M1)^2*v)/sum(v). "
     "Then mean_uh=M1_runoff-M1_rain, var_uh=V_runoff-V_rain, storage constant K=var_uh/mean_uh, number of reservoirs n=mean_uh/K. "
     "Also give the peak time of the instantaneous unit hydrograph, (n-1)*K. Output one row of numbers: n, K, peak_time.",
     "Recovers the shape and storage parameters of a reservoir cascade from rainfall and runoff moments.",
     "interval,excess_rain,direct_runoff",
     [(i + 1, r, q) for i, (r, q) in enumerate(zip(
         [4, 9, 3, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
         [0.1, 0.8, 2.2, 3.1, 3.0, 2.4, 1.7, 1.1, 0.7, 0.4, 0.25, 0.15, 0.07, 0.03]))])

case("theis_pumping_rate_superposition", "22860", 4,
     "A confined aquifer has transmissivity T=250 m2/day and storativity S=0.0002. Rows of kind 'step' give a pumping schedule: "
     "from time value (days) onward the total pumping rate is rate_m3d. Rows of kind 'obs' give observation times value (days) at radius "
     "radius_m. Drawdown is s(t)=sum over steps with start<t of (Q_k-Q_{k-1})/(4*pi*T)*W(u_k), Q_0=0 before the first step, "
     "u_k=radius^2*S/(4*T*(t-start_k)), and W is the Theis well function (exponential integral E1): "
     "W(u)=-gamma_E-ln(u)+sum_{m>=1}(-1)^(m+1)*u^m/(m*m!), evaluated to full convergence (all u here are below 1), gamma_E=0.5772156649015329. "
     "Output one row per observation in input order: time_d (number), radius_m (number), drawdown_m (number).",
     "Superposition in time of the Theis well-function solution for variable-rate pumping.",
     "kind,value,rate_m3d,radius_m",
     [("step", 0, 500, 0), ("step", 1.0, 900, 0), ("step", 2.5, 200, 0), ("step", 4.0, 0, 0),
      ("obs", 0.5, 0, 30), ("obs", 1.5, 0, 30), ("obs", 3.0, 0, 60), ("obs", 4.5, 0, 30), ("obs", 6.0, 0, 100)])

case("lyne_hollick_baseflow_separation", "22860", 8,
     "Rows are consecutive daily streamflow values (day, flow). Apply the Lyne-Hollick recursive digital filter with parameter 0.925, "
     "as three passes: forward, then backward, then forward. In each pass the input y is the baseflow of the previous pass (the observed flow "
     "for pass 1), processed in the pass direction. Quickflow f starts at f=0 at the first processed element (so its baseflow equals y); "
     "then f_t=0.925*f_{t-1}+(1+0.925)/2*(y_t-y_{t-1}), where t-1 is the previously processed element. If f_t<0 set f_t=0 (the clipped value "
     "is carried forward). Baseflow is y_t-f_t. Output one row: baseflow_index (number, total final baseflow divided by total observed flow), "
     "total_baseflow (number), min_baseflow (number).",
     "Multi-pass recursive filtering that separates slow groundwater discharge from storm flow.",
     "day,flow",
     list(enumerate([5, 5.2, 18, 42, 31, 20, 14, 11, 9, 8, 25, 60, 48, 30, 21, 16, 13, 11, 10, 9, 8.5, 15, 12, 9, 8], 1)))

# ---------------- population dynamics ----------------
case("logistic_map_lyapunov_exponent", "20430", 1,
     "Each row gives growth_rate r and initial state x0 of the logistic map x_{n+1}=r*x_n*(1-x_n). Discard the first 5 iterates: "
     "let x be x_5. Then the Lyapunov exponent estimate is the mean over n=5..24 (exactly 20 states) of ln|r*(1-2*x_n)| (natural log). "
     "Output one row per input row in order: growth_rate (number), lyapunov (number), chaotic (integer 1 if lyapunov>0 else 0).",
     "Quantifies sensitivity to initial conditions from the derivative along an orbit.",
     "growth_rate,x0",
     [(2.8, 0.2), (3.2, 0.31), (3.5, 0.47), (3.7, 0.12), (3.9, 0.66)])

case("ricker_stock_recruitment_regression", "20430", 1,
     "Rows give spawner stock S and recruits R by year. Fit the Ricker model R=alpha*S*exp(-beta*S) by ordinary least squares of "
     "ln(R/S) on S (intercept ln(alpha), slope -beta). With s2=residual sum of squares/(n-2), report alpha_corrected=exp(ln(alpha)+s2/2). "
     "Report S_msy as the solution in (0,1/beta) of (1-beta*S)*exp(ln(alpha)-beta*S)=1, solved to full precision (use the uncorrected alpha). "
     "Output one row of numbers: alpha, beta, alpha_corrected, s_msy.",
     "Density-dependent stock-recruitment fit with the exact maximum sustainable yield escapement.",
     "year,spawners,recruits",
     [(2000 + i, s, r) for i, (s, r) in enumerate(
         [(50, 180), (80, 260), (120, 310), (200, 330), (260, 300), (310, 280), (150, 390), (90, 240), (400, 210), (220, 360), (60, 170), (350, 230)])])

case("leslie_matrix_reproductive_value_elasticity", "20430", 1,
     "Rows give a female-only age-structured life table: age_class (1..4), fecundity f_i and survival p_i to the next class (0 for the last). "
     "Build the 4x4 Leslie matrix (first row fecundities, subdiagonal survivals). Find the dominant eigenvalue lambda, the stable age "
     "distribution w (right eigenvector summing to 1) and reproductive value v (left eigenvector scaled so v_1=1). The sensitivity of lambda "
     "to entry a_ij is v_i*w_j/(v.w); elasticity is a_ij/lambda times sensitivity. Output one row per age class in order: age_class (integer), "
     "lambda (number), stable_fraction (number), reproductive_value (number), fecundity_elasticity (number, elasticity of a_1i), "
     "survival_elasticity (number, elasticity of a_{i+1,i}; 0 for the last class).",
     "Eigen-perturbation analysis showing which vital rates control population growth.",
     "age_class,fecundity,survival",
     [(1, 0.0, 0.55), (2, 1.2, 0.7), (3, 1.8, 0.45), (4, 0.9, 0)])

# ---------------- epidemiology / genetics ----------------
case("cori_instantaneous_reproduction_number", "20473", 1,
     "Rows with kind 'case' give daily incidence I_t (index = day 1..N, value = new cases); rows with kind 'si' give the serial interval "
     "probability w_s for lag s=index (already summing to 1; w_0=0). Lambda_t=sum_{s>=1, s<t} I_{t-s}*w_s. With the Cori method, "
     "Gamma prior shape 1 and scale 5, and a sliding 7-day window ending at day t, the posterior has shape 1+sum(I) and rate 1/5+sum(Lambda) "
     "over the window days. Compute for windows ending at days 8, 12, 16, 20 and 24. Output rows in that order: end_day (integer), "
     "r_mean (number, shape/rate), r_sd (number, sqrt(shape)/rate).",
     "Renewal-equation Bayesian estimate of the time-varying reproduction number.",
     "kind,index,value",
     [("case", i, v) for i, v in enumerate([3, 2, 5, 6, 8, 11, 15, 18, 25, 29, 38, 44, 52, 55, 61, 58, 60, 51, 47, 40, 33, 30, 22, 19], 1)]
     + [("si", i, v) for i, v in enumerate([0.1, 0.25, 0.3, 0.2, 0.1, 0.05], 1)])

case("wallinga_teunis_cohort_reproduction", "20473", 1,
     "Rows give daily incidence (day, cases) and the generation-interval weight for lag equal to that day number (weight, zero beyond lag 5). "
     "Apply the Wallinga-Teunis estimator: a case on day j was infected by one specific case on day i<j with relative probability "
     "w_{j-i}/sum_{k<j} cases_k*w_{j-k}. Cases with zero denominator are treated as imported (no infector). The cohort reproduction number "
     "of day i is R_i=sum_{j>i} cases_j*w_{j-i}/sum_{k<j} cases_k*w_{j-k}. No right-truncation correction. Output rows for days 1 through 10 "
     "in order: day (integer), cohort_r (number).",
     "Likelihood-based attribution of secondary cases to infector cohorts.",
     "day,cases,weight",
     [(i + 1, c, w) for i, (c, w) in enumerate(zip(
         [2, 3, 4, 7, 9, 14, 17, 22, 21, 26, 23, 19, 15, 11, 8, 6], [0.15, 0.35, 0.3, 0.15, 0.05] + [0] * 11))])

case("hardy_weinberg_exact_heterozygote_test", "20473", 1,
     "Each row is a biallelic locus with genotype counts n_AA, n_Aa, n_aa. Perform the exact Hardy-Weinberg test conditional on allele counts "
     "(Wigginton et al.): with N individuals and n_A copies of A, P(h heterozygotes)=N!/(((n_A-h)/2)! h! ((n_a-h)/2)!) * 2^h * n_A! n_a!/(2N)! "
     "for every h with the parity of n_A and 0<=h<=min(n_A,n_a). The two-sided p-value is the sum of probabilities not exceeding the observed "
     "probability times (1+1e-9). Output rows in input order: locus (string), expected_het (number, exact conditional mean of h), p_value (number).",
     "Exact conditional test of genotype proportions, valid for rare alleles.",
     "locus,n_AA,n_Aa,n_aa",
     [("L1", 40, 35, 25), ("L2", 70, 22, 8), ("L3", 5, 41, 54), ("L4", 88, 10, 2), ("L5", 18, 62, 20)])

case("two_locus_haplotype_em_linkage_disequilibrium", "20473", 1,
     "Rows give counts of unphased two-locus genotypes: copies_A (0,1,2 copies of allele A) and copies_B (0,1,2 copies of B), all 9 cells. "
     "Estimate haplotype frequencies AB, Ab, aB, ab by EM assuming random mating. Only the double heterozygote (1,1) is ambiguous "
     "(AB/ab versus Ab/aB). Initialize all four frequencies at 0.25 and iterate until convergence (maximum change below 1e-14). "
     "Report D=p_AB-p_A*p_B and r_squared=D^2/(p_A(1-p_A)p_B(1-p_B)). Output one row of numbers: p_AB, p_Ab, p_aB, p_ab, D, r_squared.",
     "Expectation-maximization phase resolution for linkage disequilibrium.",
     "copies_A,copies_B,count",
     [(2, 2, 30), (2, 1, 18), (2, 0, 4), (1, 2, 15), (1, 1, 52), (1, 0, 19), (0, 2, 3), (0, 1, 21), (0, 0, 28)])

case("tajima_d_neutrality_statistic", "20473", 1,
     "Each row is a segregating site from an alignment of n=20 sequences: site, derived_count (1..19). With S sites, pi is the sum over sites "
     "of 2*k*(n-k)/(n*(n-1)). Compute Tajima's D=(pi-S/a1)/sqrt(e1*S+e2*S*(S-1)) with the standard constants a1=sum_{i=1}^{n-1}1/i, "
     "a2=sum 1/i^2, b1=(n+1)/(3(n-1)), b2=2(n^2+n+3)/(9n(n-1)), c1=b1-1/a1, c2=b2-(n+2)/(a1*n)+a2/a1^2, e1=c1/a1, e2=c2/(a1^2+a2). "
     "Output one row: segregating_sites (integer), pi (number), watterson_theta (number, S/a1), tajima_d (number).",
     "Contrasts two diversity estimators to detect departures from neutral evolution.",
     "site,derived_count",
     list(enumerate([1, 1, 2, 1, 7, 12, 1, 3, 1, 19, 2, 1, 5, 1, 1, 10, 4, 1, 2, 1, 15], 1)))

# ---------------- neuroscience ----------------
SPIKES = [("a", t) for t in [3, 11, 18, 32, 47, 55, 71, 90, 104, 118, 131, 150, 167, 188]] + \
         [("b", t) for t in [5, 12, 27, 33, 58, 69, 74, 108, 140, 149, 171, 176]]

case("victor_purpura_spike_train_distance", "20370", 4,
     "Rows give spike times in ms for trains 'a' and 'b'. Compute the Victor-Purpura spike-time edit distance: deleting or inserting a spike "
     "costs 1 and shifting a spike by dt costs q*|dt|. Evaluate for q=0, 0.05, 0.2 and 1 per ms. Output rows in that order of q: "
     "q (number), distance (number).",
     "Metric-space edit distance probing the temporal precision of a neural code.",
     "train,time_ms", SPIKES)

case("van_rossum_spike_train_distance", "20370", 4,
     "Rows give spike times in ms for trains 'a' and 'b'. Convolve each train with the causal kernel exp(-t/tau) for t>=0. The van Rossum "
     "distance is D=sqrt((1/tau)*integral_{0}^{infinity}(f_a(t)-f_b(t))^2 dt), computed exactly (closed form over spike pairs). Evaluate "
     "for tau=2, 10 and 50 ms. Output rows in that order: tau_ms (number), distance (number).",
     "Kernel-filtered Euclidean distance between spike trains.",
     "train,time_ms", SPIKES)

case("spike_time_tiling_coefficient", "20370", 4,
     "Rows give spike times in ms for trains 'a' and 'b' recorded over [0,200] ms. Compute the spike time tiling coefficient (Cutts and "
     "Eglen) for synchrony windows dt=2, 5 and 10 ms. T_A is the fraction of the recording covered by the union of [t-dt,t+dt] around spikes "
     "of a, clipped to [0,200]; P_A is the fraction of spikes of a within dt (inclusive) of any spike of b; similarly T_B and P_B. "
     "STTC=0.5*((P_A-T_B)/(1-P_A*T_B)+(P_B-T_A)/(1-P_B*T_A)). Output rows in order of dt: dt_ms (number), sttc (number).",
     "Firing-rate-insensitive measure of correlation between spike trains.",
     "train,time_ms", SPIKES)

case("interspike_local_variation_metrics", "20370", 4,
     "Rows give spike times in ms for trains 'a' and 'b'. For each train form successive interspike intervals I_1..I_m. Compute "
     "local variation LV=3/(m-1)*sum((I_i-I_{i+1})^2/(I_i+I_{i+1})^2), CV2=mean over adjacent pairs of 2|I_{i+1}-I_i|/(I_{i+1}+I_i), "
     "and revised local variation LvR=3/(m-1)*sum((1-4*I_i*I_{i+1}/(I_i+I_{i+1})^2)*(1+4*R/(I_i+I_{i+1}))) with refractory constant R=2 ms. "
     "Output rows for train a then b: train (string), lv (number), cv2 (number), lvr (number).",
     "Local irregularity measures robust to slow firing-rate drift.",
     "train,time_ms", SPIKES)

# ---------------- survival ----------------
SURV = [(i + 1, t, e, g) for i, (t, e, g) in enumerate(
    [(2, 1, 0), (3, 1, 0), (4, 0, 0), (5, 1, 0), (5, 2, 0), (7, 1, 0), (8, 0, 0), (9, 2, 0), (11, 1, 0), (12, 0, 0), (13, 1, 0), (16, 0, 0),
     (4, 2, 1), (6, 1, 1), (8, 0, 1), (9, 1, 1), (12, 2, 1), (14, 1, 1), (15, 0, 1), (17, 1, 1), (18, 0, 1), (20, 0, 1), (21, 1, 1), (22, 0, 1)])]

case("kaplan_meier_restricted_mean_survival", "20482", 1,
     "Rows give subject, time, status (0 censored, 1 or 2 are two kinds of event) and group (0/1). Treat any status>0 as the event. "
     "For each group compute the Kaplan-Meier curve (subjects censored at an event time are still at risk) and the restricted mean survival "
     "time to tau=15: area under the step curve from 0 to 15. Its variance is sum over event times t_i<=15 of A_i^2*d_i/(n_i*(n_i-d_i)), "
     "where A_i is the area under the curve from t_i to 15. Output rows for group 0 then 1: group (integer), rmst (number), std_error (number).",
     "Assumption-light summary of survival as area under the product-limit curve.",
     "subject,time,status,group", SURV)

case("aalen_johansen_competing_risks_incidence", "20482", 1,
     "Rows give subject, time, status (0 censored, 1 event of interest, 2 competing event) and group. Pool both groups. Using the "
     "Aalen-Johansen estimator, CIF_k(t)=sum_{t_i<=t} S(t_i-)*d_ki/n_i, where S is the all-cause Kaplan-Meier survival and censored subjects "
     "at t_i are still at risk. Output rows for t=5, 10, 15, 21: time (integer), cif_1 (number), cif_2 (number), event_free (number).",
     "Cumulative incidence in the presence of competing events.",
     "subject,time,status,group", SURV)

case("logrank_two_group_test", "20482", 1,
     "Rows give subject, time, status (0 censored, any positive value is an event) and group (0/1). Perform the two-group log-rank test: "
     "at each distinct event time use the hypergeometric expectation and variance of group-1 events (censored subjects at that time are at "
     "risk; skip variance contribution when only one subject is at risk). Output one row of numbers: observed_1, expected_1, variance, "
     "chi_square ((O-E)^2/V).",
     "Rank-based comparison of survival hazards accumulated over event times.",
     "subject,time,status,group", SURV)

case("cox_partial_likelihood_efron_ties", "20482", 1,
     "Rows give subject, time, status (0 censored, any positive value is an event) and group (0/1). Fit a Cox proportional hazards model with "
     "the single covariate group using Efron's handling of tied event times, maximizing the partial likelihood to full convergence. "
     "Output one row of numbers: log_hazard_ratio, std_error (from the inverse observed information), hazard_ratio.",
     "Semiparametric hazard regression with Efron tie correction.",
     "subject,time,status,group", SURV)

# ---------------- dose response, lifetimes ----------------
case("spearman_karber_median_effective_dose", "20501", 1,
     "Rows give dose, subjects tested and responders, in increasing dose; response proportions start at 0 and end at 1. If proportions are "
     "not nondecreasing, first pool adjacent violators using subject-count weights. Apply the Spearman-Karber estimator on x=log10(dose): "
     "m=sum_i (p_{i+1}-p_i)*(x_i+x_{i+1})/2, with variance sum over interior doses i=2..k-1 of p_i(1-p_i)/(n_i-1)*((x_{i+1}-x_{i-1})/2)^2, "
     "using pooled p_i and original n_i. Output one row of numbers: log10_ed50, std_error, ed50.",
     "Distribution-free estimate of the median effective dose from quantal responses.",
     "dose,subjects,responders",
     [(1, 20, 0), (2, 20, 3), (4, 18, 2), (8, 20, 9), (16, 22, 15), (32, 20, 18), (64, 15, 15)])

case("probit_dose_response_maximum_likelihood", "20501", 1,
     "Rows give dose, subjects and responders. Fit the binomial probit model P(response)=Phi(b0+b1*log10(dose)) by maximum likelihood "
     "(full convergence). Phi is the standard normal CDF. Output one row of numbers: intercept, slope, ed50 (10^(-b0/b1)), deviance "
     "(2*sum[y ln(y/(n p))+(n-y) ln((n-y)/(n(1-p)))], terms with zero count are 0).",
     "Tolerance-distribution model of quantal dose response.",
     "dose,subjects,responders",
     [(1, 30, 1), (2, 30, 4), (4, 30, 8), (8, 30, 17), (16, 30, 23), (32, 30, 29)])

case("weibull_right_censored_maximum_likelihood", "20501", 1,
     "Rows give unit, time and event (1 failure, 0 right-censored). Fit a two-parameter Weibull distribution S(t)=exp(-(t/scale)^shape) by "
     "maximum likelihood to full convergence. Output one row of numbers: shape, scale, median_lifetime, log_likelihood (sum over failures "
     "of ln density plus sum over censored of ln S; natural log).",
     "Parametric lifetime estimation with censored observations.",
     "unit,time,event",
     [(i + 1, t, e) for i, (t, e) in enumerate(
         [(12, 1), (20, 1), (24, 0), (31, 1), (35, 1), (41, 1), (47, 0), (52, 1), (55, 1), (63, 1), (70, 0), (74, 1), (88, 1), (90, 0), (90, 0), (90, 0)])])

# ---------------- enzyme kinetics, PK ----------------
MM = [(0.5, 9.1), (1, 17.5), (2, 27.9), (3, 37.2), (5, 48.8), (8, 59.5), (12, 66.1), (20, 77.0), (40, 85.2)]

case("eisenthal_cornish_bowden_direct_linear", "20349", 1,
     "Rows give substrate concentration s and initial rate v of an enzyme. Apply the direct linear plot: for every pair i<j compute the "
     "intersection Vmax=(s_i-s_j)/(s_i/v_i-s_j/v_j) and Km=(v_j-v_i)/(v_i/s_i-v_j/s_j). Report the median of the pairwise Vmax values and "
     "the median of the pairwise Km values (mean of the two middle values when the count is even). Output one row: pairs (integer), vmax "
     "(number), km (number).",
     "Nonparametric median estimator of Michaelis-Menten constants.",
     "s,v", MM)

case("michaelis_menten_nonlinear_least_squares", "20349", 1,
     "Rows give substrate concentration s and initial rate v. Fit v=Vmax*s/(Km+s) by unweighted nonlinear least squares to full "
     "convergence. Output one row of numbers: vmax, km, se_vmax, se_km (square roots of the diagonal of s2*(J'J)^-1 at the solution, "
     "s2=RSS/(n-2)), rss.",
     "Direct nonlinear estimation of saturation kinetics with asymptotic uncertainty.",
     "s,v", MM)

case("york_correlated_axis_error_line_fit", "20375", 4,
     "Rows give x, y and their standard errors sx, sy (errors uncorrelated). Fit a straight line by York's method for errors in both "
     "coordinates, iterating the slope to full convergence (it minimizes sum W_i*(y_i-a-b*x_i)^2 with W_i=1/(sy_i^2+b^2*sx_i^2), "
     "a=weighted ybar - b*weighted xbar). Output one row of numbers: slope, intercept, mswd (the minimized sum divided by n-2).",
     "Isochron-style regression with heteroscedastic errors in both variables.",
     "x,y,sx,sy",
     [(0.2, 5.9, 0.05, 0.2), (0.9, 5.4, 0.1, 0.3), (1.8, 4.4, 0.2, 0.2), (2.6, 4.6, 0.15, 0.4), (3.3, 3.5, 0.3, 0.2), (4.4, 3.7, 0.2, 0.5),
      (5.2, 2.8, 0.4, 0.3), (6.1, 2.8, 0.25, 0.2), (6.5, 2.4, 0.5, 0.4), (7.4, 1.5, 0.3, 0.6)])

case("noncompartmental_linear_up_log_down_pharmacokinetics", "20447", 1,
     "Rows give time (h) and plasma concentration after one 100 mg oral dose. Compute AUC to the last sample with the linear-up/log-down rule "
     "(trapezoid when concentration does not decrease; (C1-C2)*dt/ln(C1/C2) when it decreases). Compute AUMC with the same rule applied to "
     "intervals: increasing: dt*(t1*C1+t2*C2)/2; decreasing, with k=ln(C1/C2)/dt: (t1*C1-t2*C2)/k+(C1-C2)/k^2. The terminal rate lambda_z is "
     "minus the OLS slope of ln(C) on time over the last 4 samples. Extrapolate AUCinf=AUC+Clast/lambda_z and "
     "AUMCinf=AUMC+tlast*Clast/lambda_z+Clast/lambda_z^2. Output one row of numbers: auc_inf, half_life, clearance_f (dose/AUCinf, L/h), "
     "mrt (AUMCinf/AUCinf).",
     "Model-free exposure and disposition parameters from a concentration-time profile.",
     "time_h,conc_mg_L",
     [(0, 0), (0.25, 1.4), (0.5, 2.6), (1, 4.1), (2, 4.9), (3, 4.4), (4, 3.8), (6, 2.6), (8, 1.85), (12, 0.9), (16, 0.47), (24, 0.12)])

# ---------------- climate ----------------
TEMP = [(1961 + i, v) for i, v in enumerate(
    [8.1, 8.4, 7.9, 8.2, 8.0, 8.6, 8.3, 7.8, 8.1, 8.2, 8.5, 8.0, 8.3, 8.9, 9.1, 8.7, 9.3, 9.0, 8.8, 9.4, 9.2, 8.9, 9.5, 9.1, 9.6])]

case("alexandersson_standard_normal_homogeneity", "4867", 4,
     "Rows give year and annual mean temperature. Perform Alexandersson's standard normal homogeneity test for one mean shift: standardize "
     "z_i=(x_i-mean)/sd with the sample sd (denominator n-1). For k=1..n-1, T_k=k*mean(z_1..z_k)^2+(n-k)*mean(z_{k+1}..z_n)^2. Output one "
     "row: t0 (number, max T_k), last_year_before_break (integer, year k of the first maximum), shift (number, mean of x after minus before).",
     "Standard homogeneity test for artificial breaks in climate records.",
     "year,temperature", TEMP)

case("mann_kendall_hamed_rao_trend", "4867", 4,
     "Rows give year and annual mean temperature. Compute the Mann-Kendall S and the tie-corrected variance "
     "V=[n(n-1)(2n+5)-sum_ties t(t-1)(2t+5)]/18. Apply the Hamed-Rao autocorrelation correction using lags 1 to 3 only (all three, no "
     "significance screening): detrend x by subtracting b*i (i=1..n, b the Sen median slope per year), rank the detrended values with average "
     "ranks, compute the autocorrelation r_k=sum_{i<=n-k}(R_i-Rbar)(R_{i+k}-Rbar)/sum(R_i-Rbar)^2, and "
     "factor=1+2/(n(n-1)(n-2))*sum_{k=1}^{3}(n-k)(n-k-1)(n-k-2)*r_k. Round detrended values to 10 decimals before ranking. "
     "z=(S-sign(S))/sqrt(V*factor). Output one row: s (integer), correction_factor (number), z (number).",
     "Trend test adjusted for serial correlation in hydroclimate series.",
     "year,temperature", TEMP)

# ---------------- geoscience ----------------
DEM = [[50, 48, 47, 49, 52, 55], [46, 43, 41, 44, 48, 51], [44, 40, 36, 39, 43, 47],
       [42, 37, 33, 31, 38, 44], [41, 35, 30, 27, 32, 40], [39, 34, 28, 22, 29, 37]]

case("d8_steepest_descent_flow_accumulation", "20437", 1,
     "Rows give a 6x6 elevation grid (row, col, elevation), square cells of size 1. Using D8 routing, each cell drains to the one of its "
     "up-to-8 neighbours with the largest positive drop/distance (distance 1 or sqrt(2)); ties go to the smallest (row, col). A cell with "
     "no lower neighbour is an outlet. Accumulation of a cell is the number of cells draining through it including itself. Output the 5 "
     "cells with the largest accumulation, ordered by accumulation descending then row then col: row (integer), col (integer), "
     "accumulation (integer).",
     "Terrain-driven drainage network extraction.",
     "row,col,elevation", [(r, c, DEM[r][c]) for r in range(6) for c in range(6)])


def _solve(a, b):
    n = len(b)
    m = [list(r) + [v] for r, v in zip(a, b)]
    for i in range(n):
        p = max(range(i, n), key=lambda k: abs(m[k][i]))
        m[i], m[p] = m[p], m[i]
        for k in range(n):
            if k != i:
                f = m[k][i] / m[i][i]
                m[k] = [x - f * y for x, y in zip(m[k], m[i])]
    return [m[i][n] / m[i][i] for i in range(n)]


def _bisect(f, lo, hi):
    s = f(lo) > 0
    for _ in range(200):
        mid = (lo + hi) / 2
        if (f(mid) > 0) == s:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def _mean(v):
    v = list(v)
    return fsum(v) / len(v)


def _median(v):
    v = sorted(v)
    n = len(v)
    return (v[(n - 1) // 2] + v[n // 2]) / 2


def _ols(x, y):
    mx, my = _mean(x), _mean(y)
    b = fsum((a - mx) * (c - my) for a, c in zip(x, y)) / fsum((a - mx) ** 2 for a in x)
    a = my - b * mx
    return a, b, fsum((c - a - b * d) ** 2 for d, c in zip(x, y))


def reference(method, rows):
    def col(k):
        return [float(r[k]) for r in rows]

    if method == "gamma_response_recharge_convolution":
        x = col("recharge_mm")
        s = lambda t: 0.8 * (1 - exp(-t / 3) * (1 + t / 3))
        h = [fsum(x[j] * (s(i - j + 1) - s(i - j)) for j in range(i + 1)) for i in range(len(x))]
        return [{"peak_head": max(h), "peak_day": int(rows[h.index(max(h))]["day"]), "final_head": h[-1], "mean_head": _mean(h)}]
    if method == "nash_cascade_moment_identification":
        t = [v - 0.5 for v in col("interval")]

        def mom(v):
            m = fsum(a * b for a, b in zip(t, v)) / fsum(v)
            return m, fsum((a - m) ** 2 * b for a, b in zip(t, v)) / fsum(v)
        a, b = mom(col("excess_rain")), mom(col("direct_runoff"))
        mean, var = b[0] - a[0], b[1] - a[1]
        k = var / mean
        return [{"n": mean / k, "K": k, "peak_time": (mean / k - 1) * k}]
    if method == "theis_pumping_rate_superposition":
        def w(u):
            term, tot = 1.0, []
            for m in range(1, 60):
                term *= u / m
                tot.append((-1) ** (m + 1) * term / m)
            return -0.5772156649015329 - log(u) + fsum(tot)
        steps = [(float(r["value"]), float(r["rate_m3d"])) for r in rows if r["kind"] == "step"]
        out = []
        for r in rows:
            if r["kind"] != "obs":
                continue
            t, rad, q, s = float(r["value"]), float(r["radius_m"]), 0.0, 0.0
            for start, rate in steps:
                if start < t:
                    s += (rate - q) / (4 * pi * 250) * w(rad * rad * 0.0002 / (4 * 250 * (t - start)))
                q = rate
            out.append({"time_d": t, "radius_m": rad, "drawdown_m": s})
        return out
    if method == "lyne_hollick_baseflow_separation":
        q = col("flow")
        y = q[:]
        for p in range(3):
            if p == 1:
                y = y[::-1]
            base, f = [y[0]], 0.0
            for i in range(1, len(y)):
                f = max(0.0, 0.925 * f + 1.925 / 2 * (y[i] - y[i - 1]))
                base.append(y[i] - f)
            y = base[::-1] if p == 1 else base
        return [{"baseflow_index": fsum(y) / fsum(q), "total_baseflow": fsum(y), "min_baseflow": min(y)}]
    if method == "logistic_map_lyapunov_exponent":
        out = []
        for row in rows:
            r, x = float(row["growth_rate"]), float(row["x0"])
            vals = []
            for n in range(25):
                if n >= 5:
                    vals.append(log(abs(r * (1 - 2 * x))))
                x = r * x * (1 - x)
            lam = _mean(vals)
            out.append({"growth_rate": r, "lyapunov": lam, "chaotic": int(lam > 0)})
        return out
    if method == "ricker_stock_recruitment_regression":
        s = col("spawners")
        y = [log(r / a) for r, a in zip(col("recruits"), s)]
        a, b, rss = _ols(s, y)
        beta = -b
        smsy = _bisect(lambda z: (1 - beta * z) * exp(a - beta * z) - 1, 0.0, 1 / beta)
        return [{"alpha": exp(a), "beta": beta, "alpha_corrected": exp(a + rss / (len(s) - 2) / 2), "s_msy": smsy}]
    if method == "leslie_matrix_reproductive_value_elasticity":
        f, p = col("fecundity"), col("survival")

        def euler(lam):
            l, tot = 1.0, 0.0
            for i in range(4):
                tot += f[i] * l / lam ** (i + 1)
                l *= p[i]
            return tot - 1
        lam = _bisect(euler, 0.1, 10.0)
        w = [1.0]
        for i in range(3):
            w.append(w[-1] * p[i] / lam)
        w = [x / fsum(w) for x in w]
        v = [0.0] * 4
        v[3] = f[3] / lam
        for i in (2, 1, 0):
            v[i] = (f[i] + p[i] * v[i + 1]) / lam
        v = [x / v[0] for x in v]
        vw = fsum(a * b for a, b in zip(v, w))
        return [{"age_class": i + 1, "lambda": lam, "stable_fraction": w[i], "reproductive_value": v[i],
                 "fecundity_elasticity": f[i] / lam * v[0] * w[i] / vw,
                 "survival_elasticity": p[i] / lam * v[i + 1] * w[i] / vw if i < 3 else 0.0} for i in range(4)]
    if method == "cori_instantaneous_reproduction_number":
        inc = {int(r["index"]): float(r["value"]) for r in rows if r["kind"] == "case"}
        w = {int(r["index"]): float(r["value"]) for r in rows if r["kind"] == "si"}
        out = []
        for end in (8, 12, 16, 20, 24):
            days = range(end - 6, end + 1)
            shape = 1 + fsum(inc[t] for t in days)
            rate = 0.2 + fsum(inc[t - s] * w[s] for t in days for s in w if s < t)
            out.append({"end_day": end, "r_mean": shape / rate, "r_sd": sqrt(shape) / rate})
        return out
    if method == "wallinga_teunis_cohort_reproduction":
        c, w = col("cases"), col("weight")
        n = len(c)
        den = [fsum(c[k] * w[j - k - 1] for k in range(j)) for j in range(n)]
        return [{"day": i + 1, "cohort_r": fsum(c[j] * w[j - i - 1] / den[j] for j in range(i + 1, n) if den[j] > 0)}
                for i in range(10)]
    if method == "hardy_weinberg_exact_heterozygote_test":
        out = []
        for r in rows:
            a, h, b = int(r["n_AA"]), int(r["n_Aa"]), int(r["n_aa"])
            n, na = a + h + b, 2 * a + h
            nb = 2 * n - na
            pr = {}
            for k in range(na % 2, min(na, nb) + 1, 2):
                pr[k] = exp(lgamma(n + 1) - lgamma((na - k) // 2 + 1) - lgamma(k + 1) - lgamma((nb - k) // 2 + 1)
                            + k * log(2) + lgamma(na + 1) + lgamma(nb + 1) - lgamma(2 * n + 1))
            out.append({"locus": r["locus"], "expected_het": na * nb / (2 * n - 1),
                        "p_value": min(1.0, fsum(v for v in pr.values() if v <= pr[h] * (1 + 1e-9)))})
        return out
    if method == "two_locus_haplotype_em_linkage_disequilibrium":
        g = {(int(r["copies_A"]), int(r["copies_B"])): float(r["count"]) for r in rows}
        total = 2 * fsum(g.values())
        base = [2 * g[2, 2] + g[2, 1] + g[1, 2], 2 * g[2, 0] + g[2, 1] + g[1, 0],
                2 * g[0, 2] + g[1, 2] + g[0, 1], 2 * g[0, 0] + g[1, 0] + g[0, 1]]
        p = [0.25] * 4
        for _ in range(5000):
            cis = p[0] * p[3]
            z = cis / (cis + p[1] * p[2])
            k = g[1, 1]
            new = [(base[0] + k * z) / total, (base[1] + k * (1 - z)) / total,
                   (base[2] + k * (1 - z)) / total, (base[3] + k * z) / total]
            done = max(abs(a - b) for a, b in zip(new, p)) < 1e-15
            p = new
            if done:
                break
        pa, pb = p[0] + p[1], p[0] + p[2]
        d = p[0] - pa * pb
        return [{"p_AB": p[0], "p_Ab": p[1], "p_aB": p[2], "p_ab": p[3], "D": d,
                 "r_squared": d * d / (pa * (1 - pa) * pb * (1 - pb))}]
    if method == "tajima_d_neutrality_statistic":
        k, n = col("derived_count"), 20
        s = len(k)
        piv = fsum(2 * x * (n - x) / (n * (n - 1)) for x in k)
        a1 = fsum(1 / i for i in range(1, n))
        a2 = fsum(1 / i ** 2 for i in range(1, n))
        c1 = (n + 1) / (3 * (n - 1)) - 1 / a1
        c2 = 2 * (n * n + n + 3) / (9 * n * (n - 1)) - (n + 2) / (a1 * n) + a2 / a1 ** 2
        d = (piv - s / a1) / sqrt(c1 / a1 * s + c2 / (a1 ** 2 + a2) * s * (s - 1))
        return [{"segregating_sites": s, "pi": piv, "watterson_theta": s / a1, "tajima_d": d}]
    if method in ("victor_purpura_spike_train_distance", "van_rossum_spike_train_distance",
                  "spike_time_tiling_coefficient", "interspike_local_variation_metrics"):
        tr = {k: sorted(float(r["time_ms"]) for r in rows if r["train"] == k) for k in "ab"}
        a, b = tr["a"], tr["b"]
        out = []
        if method.startswith("victor"):
            for q in (0.0, 0.05, 0.2, 1.0):
                prev = [float(j) for j in range(len(b) + 1)]
                for i, x in enumerate(a, 1):
                    cur = [float(i)]
                    for j, y in enumerate(b, 1):
                        cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + q * abs(x - y)))
                    prev = cur
                out.append({"q": q, "distance": prev[-1]})
        elif method.startswith("van"):
            for tau in (2.0, 10.0, 50.0):
                k = lambda u, v: fsum(exp(-abs(x - y) / tau) for x in u for y in v)
                out.append({"tau_ms": tau, "distance": sqrt((k(a, a) + k(b, b) - 2 * k(a, b)) / 2)})
        elif method.startswith("spike_time"):
            for dt in (2.0, 5.0, 10.0):
                def cover(u):
                    tot, end = 0.0, 0.0
                    for x in u:
                        lo, hi = max(x - dt, end, 0.0), min(x + dt, 200.0)
                        if hi > lo:
                            tot += hi - lo
                            end = hi
                    return tot / 200
                near = lambda u, v: sum(any(abs(x - y) <= dt for y in v) for x in u) / len(u)
                ta, tb, pa, pb = cover(a), cover(b), near(a, b), near(b, a)
                out.append({"dt_ms": dt, "sttc": 0.5 * ((pa - tb) / (1 - pa * tb) + (pb - ta) / (1 - pb * ta))})
        else:
            for name in "ab":
                iv = [y - x for x, y in zip(tr[name], tr[name][1:])]
                pr = list(zip(iv, iv[1:]))
                m = len(pr)
                out.append({"train": name, "lv": 3 * fsum((x - y) ** 2 / (x + y) ** 2 for x, y in pr) / m,
                            "cv2": fsum(2 * abs(y - x) / (x + y) for x, y in pr) / m,
                            "lvr": 3 * fsum((1 - 4 * x * y / (x + y) ** 2) * (1 + 8 / (x + y)) for x, y in pr) / m})
        return out
    if method in ("kaplan_meier_restricted_mean_survival", "aalen_johansen_competing_risks_incidence",
                  "logrank_two_group_test", "cox_partial_likelihood_efron_ties"):
        d = [(float(r["time"]), int(r["status"]), int(r["group"])) for r in rows]
        times = sorted({t for t, s, _ in d if s > 0})
        if method.startswith("kaplan"):
            out = []
            for g in (0, 1):
                s, last, area, ev = 1.0, 0.0, 0.0, []
                for t in times:
                    n = sum(x[0] >= t and x[2] == g for x in d)
                    k = sum(x[0] == t and x[2] == g and x[1] > 0 for x in d)
                    if t > 15 or not k:
                        continue
                    area += s * (t - last)
                    ev.append((area, n, k))
                    s *= 1 - k / n
                    last = t
                area += s * (15 - last)
                var = fsum((area - a) ** 2 * k / (n * (n - k)) for a, n, k in ev if n > k)
                out.append({"group": g, "rmst": area, "std_error": sqrt(var)})
            return out
        if method.startswith("aalen"):
            out = []
            for end in (5, 10, 15, 21):
                s, c1, c2 = 1.0, 0.0, 0.0
                for t in times:
                    if t > end:
                        break
                    n = sum(x[0] >= t for x in d)
                    k1 = sum(x[0] == t and x[1] == 1 for x in d)
                    k2 = sum(x[0] == t and x[1] == 2 for x in d)
                    c1 += s * k1 / n
                    c2 += s * k2 / n
                    s *= 1 - (k1 + k2) / n
                out.append({"time": end, "cif_1": c1, "cif_2": c2, "event_free": s})
            return out
        if method.startswith("logrank"):
            o = e = v = 0.0
            for t in times:
                n = sum(x[0] >= t for x in d)
                n1 = sum(x[0] >= t and x[2] == 1 for x in d)
                k = sum(x[0] == t and x[1] > 0 for x in d)
                o += sum(x[0] == t and x[1] > 0 and x[2] == 1 for x in d)
                e += k * n1 / n
                if n > 1:
                    v += k * (n1 / n) * (1 - n1 / n) * (n - k) / (n - 1)
            return [{"observed_1": o, "expected_1": e, "variance": v, "chi_square": (o - e) ** 2 / v}]
        beta = 0.0
        for _ in range(60):
            score = info = 0.0
            for t in times:
                risk = [x for x in d if x[0] >= t]
                ev = [x for x in d if x[0] == t and x[1] > 0]
                score += sum(x[2] for x in ev)
                for j in range(len(ev)):
                    f = j / len(ev)
                    s0 = fsum(exp(beta * x[2]) for x in risk) - f * fsum(exp(beta * x[2]) for x in ev)
                    s1 = fsum(x[2] * exp(beta * x[2]) for x in risk) - f * fsum(x[2] * exp(beta * x[2]) for x in ev)
                    score -= s1 / s0
                    info += s1 / s0 - (s1 / s0) ** 2
            beta += score / info
        return [{"log_hazard_ratio": beta, "std_error": 1 / sqrt(info), "hazard_ratio": exp(beta)}]
    if method == "spearman_karber_median_effective_dose":
        x = [log(v, 10) for v in col("dose")]
        n, y = col("subjects"), col("responders")
        blocks = []
        for a, b in zip(y, n):
            blocks.append([a, b, 1])
            while len(blocks) > 1 and blocks[-2][0] / blocks[-2][1] > blocks[-1][0] / blocks[-1][1]:
                a2, b2, c2 = blocks.pop()
                blocks[-1] = [blocks[-1][0] + a2, blocks[-1][1] + b2, blocks[-1][2] + c2]
        p = [a / b for a, b, c in blocks for _ in range(c)]
        k = len(x)
        m = fsum((p[i + 1] - p[i]) * (x[i] + x[i + 1]) / 2 for i in range(k - 1))
        var = fsum(p[i] * (1 - p[i]) / (n[i] - 1) * ((x[i + 1] - x[i - 1]) / 2) ** 2 for i in range(1, k - 1))
        return [{"log10_ed50": m, "std_error": sqrt(var), "ed50": 10 ** m}]
    if method == "probit_dose_response_maximum_likelihood":
        x = [log(v, 10) for v in col("dose")]
        n, y = col("subjects"), col("responders")
        cdf = lambda z: 0.5 * (1 + erf(z / sqrt(2)))
        b0 = b1 = 0.0
        for _ in range(100):
            g, h = [0.0, 0.0], [[0.0, 0.0], [0.0, 0.0]]
            for xi, ni, yi in zip(x, n, y):
                z = b0 + b1 * xi
                p, f = cdf(z), exp(-z * z / 2) / sqrt(2 * pi)
                s = (yi - ni * p) * f / (p * (1 - p))
                w = ni * f * f / (p * (1 - p))
                v = (1.0, xi)
                for i in range(2):
                    g[i] += s * v[i]
                    for j in range(2):
                        h[i][j] += w * v[i] * v[j]
            step = _solve(h, g)
            b0, b1 = b0 + step[0], b1 + step[1]
        dev = 0.0
        for xi, ni, yi in zip(x, n, y):
            p = cdf(b0 + b1 * xi)
            if yi:
                dev += 2 * yi * log(yi / (ni * p))
            if ni - yi:
                dev += 2 * (ni - yi) * log((ni - yi) / (ni * (1 - p)))
        return [{"intercept": b0, "slope": b1, "ed50": 10 ** (-b0 / b1), "deviance": dev}]
    if method == "weibull_right_censored_maximum_likelihood":
        t, e = col("time"), col("event")
        r = fsum(e)
        mlog = fsum(log(a) * b for a, b in zip(t, e)) / r
        k = _bisect(lambda k: fsum(a ** k * log(a) for a in t) / fsum(a ** k for a in t) - 1 / k - mlog, 0.05, 20.0)
        lam = (fsum(a ** k for a in t) / r) ** (1 / k)
        ll = fsum(b * (log(k / lam) + (k - 1) * log(a / lam)) - (a / lam) ** k for a, b in zip(t, e))
        return [{"shape": k, "scale": lam, "median_lifetime": lam * log(2) ** (1 / k), "log_likelihood": ll}]
    if method == "eisenthal_cornish_bowden_direct_linear":
        d = list(zip(col("s"), col("v")))
        vm, km = [], []
        for i in range(len(d)):
            for j in range(i + 1, len(d)):
                (s, v), (t, u) = d[i], d[j]
                vm.append((s - t) / (s / v - t / u))
                km.append((u - v) / (v / s - u / t))
        return [{"pairs": len(vm), "vmax": _median(vm), "km": _median(km)}]
    if method == "michaelis_menten_nonlinear_least_squares":
        s, v = col("s"), col("v")
        vmax = lambda k: fsum(b * a / (k + a) for a, b in zip(s, v)) / fsum((a / (k + a)) ** 2 for a in s)
        grad = lambda k: fsum((b - vmax(k) * a / (k + a)) * a / (k + a) ** 2 for a, b in zip(s, v))
        k = _bisect(grad, 0.5, 30.0)
        m = vmax(k)
        j = [(a / (k + a), -m * a / (k + a) ** 2) for a in s]
        jj = [[fsum(r[p] * r[q] for r in j) for q in range(2)] for p in range(2)]
        rss = fsum((b - m * a / (k + a)) ** 2 for a, b in zip(s, v))
        s2 = rss / (len(s) - 2)
        return [{"vmax": m, "km": k, "se_vmax": sqrt(s2 * _solve(jj, [1, 0])[0]),
                 "se_km": sqrt(s2 * _solve(jj, [0, 1])[1]), "rss": rss}]
    if method == "york_correlated_axis_error_line_fit":
        x, y, sx, sy = col("x"), col("y"), col("sx"), col("sy")
        b = _ols(x, y)[1]
        for _ in range(200):
            w = [1 / (q * q + b * b * p * p) for p, q in zip(sx, sy)]
            xb = fsum(a * c for a, c in zip(w, x)) / fsum(w)
            yb = fsum(a * c for a, c in zip(w, y)) / fsum(w)
            u = [a - xb for a in x]
            v = [a - yb for a in y]
            beta = [wi * (ui * q * q + b * vi * p * p) for wi, ui, vi, p, q in zip(w, u, v, sx, sy)]
            b = fsum(a * c * d for a, c, d in zip(w, beta, v)) / fsum(a * c * d for a, c, d in zip(w, beta, u))
        w = [1 / (q * q + b * b * p * p) for p, q in zip(sx, sy)]
        a = fsum(wi * (c - b * d) for wi, c, d in zip(w, y, x)) / fsum(w)
        return [{"slope": b, "intercept": a,
                 "mswd": fsum(wi * (c - a - b * d) ** 2 for wi, c, d in zip(w, y, x)) / (len(x) - 2)}]
    if method == "noncompartmental_linear_up_log_down_pharmacokinetics":
        t, c = col("time_h"), col("conc_mg_L")
        auc = aumc = 0.0
        for i in range(len(t) - 1):
            t1, t2, a, b = t[i], t[i + 1], c[i], c[i + 1]
            dt = t2 - t1
            if b >= a:
                auc += dt * (a + b) / 2
                aumc += dt * (t1 * a + t2 * b) / 2
            else:
                k = log(a / b) / dt
                auc += (a - b) / k
                aumc += (t1 * a - t2 * b) / k + (a - b) / k ** 2
        lz = -_ols(t[-4:], [log(v) for v in c[-4:]])[1]
        ai = auc + c[-1] / lz
        mi = aumc + t[-1] * c[-1] / lz + c[-1] / lz ** 2
        return [{"auc_inf": ai, "half_life": log(2) / lz, "clearance_f": 100 / ai, "mrt": mi / ai}]
    if method == "alexandersson_standard_normal_homogeneity":
        x = col("temperature")
        n = len(x)
        m = _mean(x)
        sd = sqrt(fsum((v - m) ** 2 for v in x) / (n - 1))
        z = [(v - m) / sd for v in x]
        t = [k * _mean(z[:k]) ** 2 + (n - k) * _mean(z[k:]) ** 2 for k in range(1, n)]
        k = t.index(max(t)) + 1
        return [{"t0": max(t), "last_year_before_break": int(rows[k - 1]["year"]), "shift": _mean(x[k:]) - _mean(x[:k])}]
    if method == "mann_kendall_hamed_rao_trend":
        x = col("temperature")
        n = len(x)
        pairs = [(i, j) for i in range(n) for j in range(i + 1, n)]
        sgn = lambda v: (v > 0) - (v < 0)
        s = sum(sgn(x[j] - x[i]) for i, j in pairs)
        var = (n * (n - 1) * (2 * n + 5) - sum(t * (t - 1) * (2 * t + 5) for t in (x.count(v) for v in set(x)))) / 18
        b = _median([(x[j] - x[i]) / (j - i) for i, j in pairs])
        d = [round(v - b * (i + 1), 10) for i, v in enumerate(x)]
        rk = [sum(u < v for u in d) + (d.count(v) + 1) / 2 for v in d]
        m = _mean(rk)
        den = fsum((v - m) ** 2 for v in rk)
        corr = fsum((n - k) * (n - k - 1) * (n - k - 2) * fsum((rk[i] - m) * (rk[i + k] - m) for i in range(n - k)) / den
                    for k in (1, 2, 3))
        f = 1 + 2 / (n * (n - 1) * (n - 2)) * corr
        return [{"s": s, "correction_factor": f, "z": (s - sgn(s)) / sqrt(var * f)}]
    if method == "d8_steepest_descent_flow_accumulation":
        z = {(int(r["row"]), int(r["col"])): float(r["elevation"]) for r in rows}
        to = {}
        for (r, c), h in z.items():
            best = None
            for dr in (-1, 0, 1):
                for dc in (-1, 0, 1):
                    q = (r + dr, c + dc)
                    if (dr or dc) and q in z and z[q] < h:
                        g = (h - z[q]) / sqrt(dr * dr + dc * dc)
                        if best is None or g > best[0] + 1e-12:
                            best = (g, q)
            to[r, c] = best[1] if best else None
        acc = {k: 1 for k in z}
        for k in sorted(z, key=lambda k: -z[k]):
            if to[k]:
                acc[to[k]] += acc[k]
        top = sorted(z, key=lambda k: (-acc[k], k))[:5]
        return [{"row": r, "col": c, "accumulation": acc[r, c]} for r, c in top]
    raise ValueError(method)
