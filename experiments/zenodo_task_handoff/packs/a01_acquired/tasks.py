"""Methods grounded in acquired survival, ensemble MCMC, Bayesian optimisation and X-ray notebooks."""
from math import cos, exp, fsum, log, pi, sqrt

CASES = {}


def _add(name, nb, cell, inp, why, question):
    CASES[name] = {"data": "synthetic", "input": inp, "notebook": nb, "cell": cell,
                   "why": why, "question": question}


_COX = ("Columns: subject, stratum, week (follow-up time), arrest (1 event, 0 censored) and one covariate. "
        "Each stratum has its own unspecified baseline hazard; the risk set at event time t is every subject of the same stratum with week >= t. ")

_add("stratified_cox_efron_partial_likelihood", "18555", 1, "cox_ties",
     "Fits a stratified proportional-hazards coefficient with Efron's treatment of tied event times.",
     "Fit a stratified Cox proportional hazards model with the single covariate prio (not centred). " + _COX +
     "Use Efron's approximation for ties: for d tied events at time t, with D the set of tied events, the log partial likelihood term is "
     "beta*sum_D x - sum_{l=0}^{d-1} log(S_R - (l/d)*S_D), where S_R and S_D are sums of exp(beta*x) over the risk set and over D. "
     "Maximise the sum over strata and event times to full convergence. Output one row with keys beta (number), standard_error (number, "
     "inverse square root of the observed information at the maximum), log_likelihood_null (number, at beta=0), log_likelihood_fit (number) "
     "and events (integer).")
_add("cox_deviance_residuals", "18555", 5, "cox_resid",
     "Normalises martingale residuals from a stratified Cox fit into signed deviance residuals.",
     "Fit a stratified Cox model with the single covariate prio by maximum partial likelihood (no tied event times occur within a stratum), to full convergence. " + _COX +
     "Use the Breslow cumulative baseline hazard H_s(t) = sum over event times u <= t in stratum s of 1/sum_{risk set at u} exp(beta*x). "
     "Martingale residual M = arrest - H_s(week)*exp(beta*x). Deviance residual = sign(M)*sqrt(-2*(M + arrest*log(arrest - M))), "
     "taking arrest*log(arrest - M) = 0 when arrest=0. Output one row per subject, ascending subject, with keys subject (integer), "
     "martingale (number) and deviance (number).")
_add("cox_score_residual_delta_beta", "18555", 10, "cox_influence",
     "Approximates each subject's influence on the Cox coefficient from score residuals.",
     "Fit a stratified Cox model with the single covariate age by maximum partial likelihood (no tied event times occur within a stratum), to full convergence. " + _COX +
     "With w=exp(beta*x), xbar(u) the w-weighted mean of x over the risk set at event time u and S0(u) the sum of w over it, the score residual of subject i is "
     "arrest_i*(x_i - xbar(week_i)) - sum over event times u <= week_i in its stratum of w_i*(x_i - xbar(u))/S0(u). "
     "delta_beta_i = score_residual_i / I, where I is the observed information at the fitted beta. Output one row per subject, ascending subject, "
     "with keys subject (integer), score_residual (number) and delta_beta (number).")
_add("stratified_harrell_concordance", "18555", 2, "cox_concordance",
     "Measures censoring-aware ranking discrimination of a stratified survival model.",
     "Compute Harrell's concordance index within strata. Columns: subject, stratum, week, arrest (1 event, 0 censored), risk_score (higher means higher hazard). "
     "An unordered pair of subjects in the same stratum is comparable if the one with the strictly smaller week had arrest=1, or if both weeks are equal and exactly one has arrest=1 "
     "(that one is treated as failing first). Other pairs are not comparable. A comparable pair is concordant if the earlier failure has the strictly higher risk_score, "
     "tied if the risk scores are equal, else discordant. C = (concordant + 0.5*tied)/comparable, pooling counts over strata. Output one row per stratum in ascending "
     "label order and then one row with stratum 'ALL', with keys stratum (string), comparable, concordant, discordant, tied (integers) and c_index (number).")

_LP = ("The target log density of a point is the sum over its coordinates x of log(exp(-(x-2)^2/2) + exp(-(x+2)^2/2)) - log(2*pi)/2 - log(2). ")
_SEQ = ("Rows with kind=init give starting positions; rows with kind=draw give the supplied random draws. Process draw rows ordered by step then walker, "
        "updating walkers one at a time so that later updates use the already updated positions. ")

_add("goodman_weare_stretch_move", "23150", 2, "stretch",
     "Affine-invariant ensemble sampling that proposes along the line to a complementary walker.",
     "Run the Goodman-Weare stretch move with scale a=2 in one dimension. " + _LP + _SEQ +
     "For walker k with partner j: z = ((a-1)*u_stretch + 1)^2/a, proposal y = x_j + z*(x_k - x_j). Accept if log(u_accept) < (d-1)*log(z) + logp(y) - logp(x_k), d=1. "
     "Output one row per walker, ascending, with keys walker (integer), final_x (number), accepted (integer, number of accepted proposals) and final_log_density (number).")
_add("differential_evolution_ensemble_move", "23150", 4, "demove",
     "Proposes jumps from the scaled difference of two complementary walkers.",
     "Run the differential evolution ensemble move in one dimension. " + _LP + _SEQ +
     "For walker k with partners a and b: gamma0 = 2.38/sqrt(2*d), d=1; gamma = gamma0*(1 + 0.1*normal_draw); proposal y = x_k + gamma*(x_a - x_b). "
     "Accept if log(u_accept) < logp(y) - logp(x_k). Output one row per walker, ascending, with keys walker (integer), final_x (number), "
     "accepted (integer) and final_log_density (number).")
_add("differential_evolution_snooker_move", "23150", 4, "snooker",
     "Snooker updating projects a walker difference onto the line through an anchor walker and applies a Jacobian correction.",
     "Run the DE snooker ensemble move in two dimensions (coordinates x1, x2). " + _LP + _SEQ +
     "For walker k with anchor z and partners a and b: e = (x_k - x_z)/||x_k - x_z||; proposal y = x_k + 1.7*(dot(e, x_a) - dot(e, x_b))*e. "
     "Accept if log(u_accept) < logp(y) - logp(x_k) + (d-1)*(log||y - x_z|| - log||x_k - x_z||), d=2. Output one row per walker, ascending, "
     "with keys walker (integer), final_x1 (number), final_x2 (number) and accepted (integer).")
_add("sokal_windowed_integrated_autocorrelation_time", "23150", 2, "chains",
     "Self-consistent windowing estimates the integrated autocorrelation time of an ensemble chain.",
     "Estimate the integrated autocorrelation time of the ensemble chain (walker, step, x). For each walker separately, subtract its own mean and compute "
     "c(t) = sum_{i=0}^{N-1-t} v_i*v_{i+t} for t=0..N-1 (v the centred series), then rho(t)=c(t)/c(0). Average rho(t) over walkers. "
     "Define tau(M) = 2*sum_{t=0}^{M} rhobar(t) - 1. Take the window M as the smallest M >= 0 with M >= 5*tau(M) (use M=N-1 if none). "
     "Output one row with keys window (integer), tau (number), effective_samples (number, walkers*N/tau) and lag1_autocorrelation (number, rhobar(1)).")

_add("sequential_domain_reduction", "5297", 3, "sdr",
     "Pans and zooms the search box from the movement and oscillation of the incumbent optimum.",
     "Apply sequential domain reduction to the probe sequence (iteration, x, y) maximising f(x,y) = 20*exp(-0.2*sqrt(0.5*(x^2+y^2))) + exp(0.5*(cos(2*pi*x)+cos(2*pi*y))) - 20 - e. "
     "Initial bounds are [-5,5] in each dimension. State per dimension: window width r=10, previous optimum p=0 (box centre), previous normalised step dprev=0. "
     "After each probe, in order: let o be the coordinate of the best probe seen so far (largest f; earliest wins ties). d = 2*(o - p)/r; c = d*dprev; "
     "chat = sign(c)*sqrt(|c|); gamma = 0.5*(1.0*(1+chat) + 0.7*(1-chat)); lambda = 0.9 + |d|*(gamma - 0.9); r_new = max(lambda*r, 0.5). "
     "New bounds are [o - r_new/2, o + r_new/2], each end clipped to [-5,5]. Then set r=r_new (unclipped width), p=o, dprev=d. "
     "Output one row per iteration with keys iteration (integer), x_lower, x_upper, y_lower, y_upper, best_value (numbers).")

_K = ("Use a zero-mean Gaussian process with unit signal variance, Matern 5/2 kernel k(r) = (1 + sqrt(5)*r/l + 5*r^2/(3*l^2))*exp(-sqrt(5)*r/l) "
      "on Euclidean distance r, and diagonal noise 0.001 added to the training covariance. ")
_add("gp_upper_confidence_bound_acquisition", "5300", 7, "ucb",
     "Sequential suggest-evaluate-register optimisation driven by an upper confidence bound.",
     "Run three rounds of Gaussian-process UCB optimisation. Rows with kind=observed are initial data; rows with kind=candidate are the allowed points. " + _K +
     "Use l=1 and raw targets (no normalisation). Each round: for every candidate not yet chosen compute posterior mean mu and latent posterior standard deviation s "
     "(without added noise), UCB = mu + 2.5*s; choose the largest UCB (ties: earliest candidate row), evaluate target = -x^2 - (y-1)^2 + 1 there and add it to the training data. "
     "Output one row per round with keys round (integer, from 1), x, y, mean, std, ucb, target (numbers).")
_add("gp_marginal_likelihood_length_scale_selection", "5300", 12, "lml",
     "Chooses a kernel length scale by the Bayesian evidence, which trades fit against complexity.",
     "Select a Gaussian-process length scale by log marginal likelihood on the data (x, y, target). " + _K +
     "First subtract the sample mean from target (no scaling), giving t. For each l in 0.25, 0.5, 1, 2, 4, 8 compute "
     "LML = -0.5*t'K^-1 t - 0.5*log det K - (n/2)*log(2*pi) (natural log), separated into data_fit = -0.5*t'K^-1 t and log_determinant = log det K. "
     "Output one row per l in the listed order with keys length_scale, data_fit, log_determinant, log_marginal_likelihood (numbers) and selected (integer, 1 for the largest LML else 0).")

_add("poisson_peak_background_unmixing_covariance", "20918", 0, "xrf",
     "Propagates Poisson counting noise into correlated peak and background areas of a spectral fit.",
     "A spectral region has expected counts T_i = 18*peak_profile_i + 30*background_profile_i. Consider the linear least-squares fit of the two areas S and B "
     "with design columns peak_profile and background_profile and known per-channel variance T_i. Covariance = (A' diag(1/T) A)^-1. "
     "The independent-fit standard deviation of an area is 1/sqrt(sum a_i^2/T_i) for its own column a. Output one row with keys sigma_signal, sigma_background, "
     "correlation, relative_error_signal_percent (100*sigma_signal/18), independent_sigma_signal, independent_sigma_background (all numbers).")
_add("currie_exact_poisson_detection_limit", "20918", 0, "roi",
     "Derives decision and detection limits from exact Poisson error probabilities with a known background.",
     "For each region (roi, background_mean B) compute exact Poisson detection limits with known background. The critical count n_c is the smallest integer n with "
     "P(N > n | mean B) <= 0.05. The detection limit L_D is the signal mean S >= 0 solving P(N <= n_c | mean B+S) = 0.05, solved to full precision. "
     "Output rows in input order with keys roi (string), critical_count (integer), false_positive_probability (number, P(N > n_c | B)) and detection_limit_signal (number).")


INPUTS = {
    "cox_ties": """subject,stratum,week,arrest,prio
1,A,5,1,7
2,A,8,1,3
3,A,8,1,9
4,A,12,0,2
5,A,17,1,5
6,A,17,1,1
7,A,17,0,8
8,A,23,1,4
9,A,30,1,6
10,A,30,0,0
11,A,37,1,2
12,A,43,0,5
13,A,52,0,1
14,A,52,0,3
15,B,3,1,4
16,B,9,1,10
17,B,14,1,2
18,B,14,1,6
19,B,20,0,7
20,B,26,1,8
21,B,26,0,1
22,B,33,1,0
23,B,40,1,5
24,B,46,0,2
25,B,52,0,6
26,B,52,0,0
""",
    "cox_resid": """subject,stratum,week,arrest,prio
1,A,4,1,6
2,A,7,1,9
3,A,10,0,2
4,A,15,1,3
5,A,21,1,7
6,A,28,0,5
7,A,34,1,1
8,A,45,0,4
9,B,6,1,2
10,B,11,0,8
11,B,13,1,10
12,B,19,1,1
13,B,25,1,6
14,B,31,0,0
15,B,39,1,4
16,B,50,0,3
""",
    "cox_influence": """subject,stratum,week,arrest,age
1,A,5,1,19
2,A,8,1,22
3,A,11,0,35
4,A,16,1,27
5,A,22,1,21
6,A,29,0,41
7,A,35,1,30
8,A,46,0,24
9,B,7,1,33
10,B,12,0,20
11,B,14,1,23
12,B,20,1,44
13,B,26,1,26
14,B,32,0,38
15,B,40,1,29
16,B,51,0,25
""",
    "cox_concordance": """subject,stratum,week,arrest,risk_score
1,A,4,1,1.4
2,A,7,1,1.9
3,A,10,0,-0.3
4,A,15,1,0.2
5,A,15,1,0.9
6,A,28,0,0.2
7,A,34,1,-0.8
8,A,45,0,0.1
9,B,6,1,0.3
10,B,11,0,1.1
11,B,13,1,1.6
12,B,19,1,-0.2
13,B,19,1,0.7
14,B,31,0,-1.0
15,B,39,1,0.7
16,B,50,0,-0.4
""",
    "stretch": """kind,step,walker,x,partner,u_stretch,u_accept
init,0,0,-2.6,,,
init,0,1,-1.7,,,
init,0,2,-0.4,,,
init,0,3,0.3,,,
init,0,4,1.5,,,
init,0,5,2.8,,,
draw,1,0,,3,0.618,0.1803
draw,1,1,,5,0.2361,0.5066
draw,1,2,,1,0.8541,0.8328
draw,1,3,,4,0.4721,0.1591
draw,1,4,,0,0.0902,0.4853
draw,1,5,,2,0.7082,0.8115
draw,2,0,,5,0.3262,0.1378
draw,2,1,,2,0.9443,0.464
draw,2,2,,4,0.5623,0.7902
draw,2,3,,0,0.1803,0.1165
draw,2,4,,2,0.7984,0.4427
draw,2,5,,4,0.4164,0.769
draw,3,0,,2,0.0344,0.0952
draw,3,1,,4,0.6525,0.4214
draw,3,2,,0,0.2705,0.7477
draw,3,3,,2,0.8885,0.0739
draw,3,4,,5,0.5066,0.4001
draw,3,5,,1,0.1246,0.7264
draw,4,0,,4,0.7426,0.0526
draw,4,1,,0,0.3607,0.3789
draw,4,2,,3,0.9787,0.7051
draw,4,3,,5,0.5967,0.0313
draw,4,4,,1,0.2148,0.3576
draw,4,5,,3,0.8328,0.6838
""",
    "demove": """kind,step,walker,x,partner_a,partner_b,normal_draw,u_accept
init,0,0,-2.6,,,,
init,0,1,-1.7,,,,
init,0,2,-0.4,,,,
init,0,3,0.3,,,,
init,0,4,1.5,,,,
init,0,5,2.8,,,,
draw,1,0,,2,4,-0.1937,0.6099
draw,1,1,,3,5,1.2997,0.7001
draw,1,2,,4,0,-0.1412,0.7902
draw,1,3,,5,1,-1.2633,0.8804
draw,1,4,,0,2,0.4668,0.9706
draw,1,5,,1,3,1.1431,0.0608
draw,2,0,,3,1,-0.7613,0.1509
draw,2,1,,4,2,-0.9469,0.2411
draw,2,2,,5,3,1.0053,0.3313
draw,2,3,,0,4,0.6878,0.4214
draw,2,4,,1,5,-1.1826,0.5116
draw,2,5,,2,0,-0.3831,0.6018
draw,3,0,,4,5,1.2813,0.6919
draw,3,1,,5,0,0.0529,0.7821
draw,3,2,,0,1,-1.2949,0.8723
draw,3,3,,1,2,0.2808,0.9625
draw,3,4,,2,3,1.2226,0.0526
draw,3,5,,3,4,-0.5958,0.1428
draw,4,0,,5,2,-1.069,0.233
draw,4,1,,0,3,0.8713,0.3231
draw,4,2,,1,4,0.8445,0.4133
draw,4,3,,2,5,-1.0889,0.5035
draw,4,4,,3,0,-0.5639,0.5936
draw,4,5,,4,1,1.2342,0.6838
""",
    "snooker": """kind,step,walker,x1,x2,anchor,partner_a,partner_b,u_accept
init,0,0,-2.4,1.8,,,,
init,0,1,-1.6,-2.2,,,,
init,0,2,0.4,0.7,,,,
init,0,3,1.9,2.3,,,,
init,0,4,2.5,-1.4,,,,
init,0,5,-0.7,-0.2,,,,
init,0,6,1.1,-2.6,,,,
draw,1,0,,,2,4,6,0.5066
draw,1,1,,,3,5,0,0.3607
draw,1,2,,,4,6,1,0.2148
draw,1,3,,,5,0,2,0.0689
draw,1,4,,,6,1,3,0.923
draw,1,5,,,0,2,4,0.7771
draw,1,6,,,1,3,5,0.6312
draw,2,0,,,3,5,6,0.4853
draw,2,1,,,4,6,0,0.3394
draw,2,2,,,5,0,1,0.1935
draw,2,3,,,6,1,2,0.0476
draw,2,4,,,0,2,3,0.9017
draw,2,5,,,1,3,4,0.7558
draw,2,6,,,2,4,5,0.6099
draw,3,0,,,4,6,2,0.464
draw,3,1,,,5,0,3,0.3181
draw,3,2,,,6,1,4,0.1722
draw,3,3,,,0,2,5,0.0263
draw,3,4,,,1,3,6,0.8804
draw,3,5,,,2,4,0,0.7345
draw,3,6,,,3,5,1,0.5886
""",
    "chains": """walker,step,x
0,0,-0.3709
0,1,0.8585
0,2,1.0758
0,3,-0.3677
0,4,0.9152
0,5,-0.1814
0,6,-0.7843
0,7,-0.0172
0,8,0.8345
0,9,1.0159
0,10,-0.1435
0,11,-0.5864
0,12,0.522
0,13,-0.3571
0,14,-0.6478
0,15,0.5927
0,16,1.6066
0,17,2.3486
0,18,2.616
0,19,1.1412
0,20,0.5979
0,21,0.7876
0,22,0.9483
0,23,-0.5089
0,24,-1.0952
0,25,-1.2073
0,26,-1.7304
0,27,-2.3448
0,28,-0.8559
0,29,-0.958
0,30,-0.0614
0,31,-1.244
0,32,-1.0799
0,33,-0.1967
0,34,0.3526
0,35,-0.2091
0,36,-1.2623
0,37,0.1692
0,38,-0.8976
0,39,0.5496
0,40,0.2659
0,41,-0.8943
0,42,-1.8291
0,43,-2.2971
0,44,-1.3667
0,45,0.0007
0,46,-1.1871
0,47,0.2409
0,48,0.0123
0,49,-1.1896
0,50,-1.8501
0,51,-2.3846
0,52,-2.8509
0,53,-1.656
0,54,-0.6271
0,55,-1.1068
0,56,-0.8869
0,57,0.5551
0,58,0.9312
0,59,0.8971
1,0,-1.4666
1,1,-2.0433
1,2,-0.8266
1,3,-0.2393
1,4,-0.6717
1,5,-0.7015
1,6,0.6941
1,7,1.0589
1,8,0.9712
1,9,1.382
1,10,2.17
1,11,0.9412
1,12,0.7409
1,13,0.1773
1,14,1.2806
1,15,0.7749
1,16,-0.2994
1,17,-1.0147
1,18,-0.6368
1,19,0.7397
1,20,-0.3034
1,21,0.5137
1,22,-0.7803
1,23,0.0076
1,24,1.2045
1,25,2.0282
1,26,2.6391
1,27,2.1373
1,28,0.3531
1,29,1.392
1,30,-0.1955
1,31,0.566
1,32,1.4837
1,33,1.5936
1,34,1.7581
1,35,2.4379
1,36,2.0246
1,37,0.4066
1,38,1.3968
1,39,0.4
1,40,-0.6135
1,41,-0.2358
1,42,0.3575
1,43,0.2544
1,44,-0.9353
1,45,-0.6783
1,46,0.0531
1,47,-0.191
1,48,-1.0179
1,49,-0.0935
1,50,1.0545
1,51,1.8358
1,52,1.6523
1,53,0.0349
1,54,0.5665
1,55,-0.0381
1,56,1.0035
1,57,-0.0646
1,58,-1.2324
1,59,-1.9819
2,0,-0.7897
2,1,-1.7007
2,2,-0.869
2,3,0.0193
2,4,-0.7551
2,5,-0.4433
2,6,0.8263
2,7,0.8548
2,8,0.5059
2,9,0.7631
2,10,1.7471
2,11,0.929
2,12,0.4144
2,13,0.2564
2,14,1.2094
2,15,0.4154
2,16,-0.7491
2,17,-1.5459
2,18,-1.3375
2,19,0.2102
2,20,-0.4286
2,21,0.1475
2,22,-0.9134
2,23,0.1697
2,24,1.2917
2,25,1.97
2,26,2.6148
2,27,2.421
2,28,0.5507
2,29,1.3937
2,30,-0.1327
2,31,0.8416
2,32,1.5044
2,33,1.306
2,34,1.2575
2,35,1.9684
2,36,1.9848
2,37,0.2627
2,38,1.378
2,39,0.1352
2,40,-0.564
2,41,0.1038
2,42,0.8672
2,43,0.9373
2,44,-0.2897
2,45,-0.5292
2,46,0.4233
2,47,-0.2265
2,48,-0.7978
2,49,0.3098
2,50,1.4175
2,51,2.1987
2,52,2.2056
2,53,0.56
2,54,0.6435
2,55,0.3264
2,56,1.0678
2,57,-0.2289
2,58,-1.2606
2,59,-1.8341
3,0,0.4237
3,1,0.7919
3,2,1.6844
3,3,0.1527
3,4,1.0894
3,5,-0.4156
3,6,-0.0338
3,7,1.1228
3,8,2.0083
3,9,2.5425
3,10,1.8091
3,11,0.1784
3,12,1.3177
3,13,-0.2434
3,14,0.3655
3,15,1.4061
3,16,1.6783
3,17,1.9396
3,18,2.5895
3,19,2.0226
3,20,0.4552
3,21,1.3979
3,22,0.4568
3,23,-0.6033
3,24,-0.2593
3,25,0.3272
3,26,0.2341
3,27,-0.9433
3,28,-0.7183
3,29,0.0689
3,30,-0.2449
3,31,-0.9981
3,32,0.0029
3,33,1.1597
3,34,1.9634
3,35,1.8842
3,36,0.2576
3,37,0.5593
3,38,0.1456
3,39,1.0103
3,40,-0.2181
3,41,-1.2805
3,42,-1.8832
3,43,-2.5356
3,44,-2.4605
3,45,-0.5933
3,46,-1.379
3,47,0.122
3,48,-0.8768
3,49,-1.5104
3,50,-1.2981
3,51,-1.2555
3,52,-1.9761
3,53,-1.958
3,54,-0.2569
3,55,-1.3625
3,56,-0.186
3,57,0.61
3,58,0.0388
3,59,-0.6586
""",
    "sdr": """iteration,x,y
1,3.2,-2.7
2,-4.1,1.9
3,2.1,-1.2
4,1.1,-0.9
5,2.9,0.4
6,0.9,0.1
7,0.1,-0.95
8,1.2,1.1
9,0.05,-0.08
10,-0.9,0.1
11,0.02,0.01
12,0.4,-0.3
""",
    "ucb": """kind,x,y,target
observed,-1.5,-2.0,-10.25
observed,1.2,2.5,-2.69
observed,0.8,-0.6,-2.2
observed,-0.9,1.8,-0.45
candidate,-2,-3,
candidate,-2,-1.5,
candidate,-2,0,
candidate,-2,1,
candidate,-2,1.5,
candidate,-2,3,
candidate,-1,-3,
candidate,-1,-1.5,
candidate,-1,0,
candidate,-1,1,
candidate,-1,1.5,
candidate,-1,3,
candidate,0,-3,
candidate,0,-1.5,
candidate,0,0,
candidate,0,1,
candidate,0,1.5,
candidate,0,3,
candidate,1,-3,
candidate,1,-1.5,
candidate,1,0,
candidate,1,1,
candidate,1,1.5,
candidate,1,3,
candidate,2,-3,
candidate,2,-1.5,
candidate,2,0,
candidate,2,1,
candidate,2,1.5,
candidate,2,3,
""",
    "lml": """x,y,target
-1.8,-2.5,-14.49
-1.2,0.4,-0.8
-0.6,2.2,-0.8
-0.1,-1.1,-3.42
0.3,1.3,0.82
0.9,-2.0,-8.81
1.4,2.8,-4.2
1.9,0.0,-3.61
0.5,0.2,0.11
-1.7,1.9,-2.7
""",
    "xrf": """channel,peak_profile,background_profile
1,0.0000006195,0.0128917000
2,0.0000045614,0.0136401627
3,0.0000282346,0.0144415347
4,0.0001469149,0.0153623646
5,0.0006426163,0.0165289071
6,0.0023628675,0.0181539857
7,0.0073034597,0.0205507671
8,0.0189766500,0.0241080710
9,0.0414488143,0.0292010155
10,0.0761037975,0.0360304913
11,0.1174632998,0.0444278680
12,0.1524051765,0.0537105257
13,0.1662259761,0.0626935068
14,0.1524051765,0.0699197908
15,0.1174632998,0.0740686555
16,0.0761037975,0.0743905075
17,0.0414488143,0.0709729639
18,0.0189766500,0.0647091334
19,0.0073034597,0.0569837815
20,0.0023628675,0.0492280659
21,0.0006426163,0.0425377098
22,0.0001469149,0.0374870863
23,0.0000282346,0.0341561931
24,0.0000045614,0.0322938310
25,0.0000006195,0.0315113812
""",
    "roi": """roi,background_mean
Ca,1.5
Fe,30
Cu,7.2
Zn,0.4
Pb,88
As,15
""",
}


def _solve(a, b):
    n = len(a)
    m = [list(a[i]) + [b[i]] for i in range(n)]
    for c in range(n):
        for r in range(c + 1, n):
            f = m[r][c] / m[c][c]
            m[r] = [u - f * v for u, v in zip(m[r], m[c])]
    x = [0.0] * n
    for i in range(n - 1, -1, -1):
        x[i] = (m[i][n] - fsum(m[i][j] * x[j] for j in range(i + 1, n))) / m[i][i]
    return x, [m[i][i] for i in range(n)]


def _cox_terms(data, beta):
    ll, g, h = [], [], []
    for s, t in sorted({(d[1], d[2]) for d in data if d[3]}):
        risk = [d for d in data if d[1] == s and d[2] >= t]
        tied = [d for d in risk if d[2] == t and d[3]]
        sums = [[fsum(exp(beta * d[4]) * d[4] ** p for d in group) for p in range(3)] for group in (risk, tied)]
        ll.append(beta * fsum(d[4] for d in tied))
        g.append(fsum(d[4] for d in tied))
        for k in range(len(tied)):
            s0, s1, s2 = [sums[0][p] - k / len(tied) * sums[1][p] for p in range(3)]
            ll.append(-log(s0))
            g.append(-s1 / s0)
            h.append(s2 / s0 - (s1 / s0) ** 2)
    return fsum(ll), fsum(g), fsum(h)


def _cox_fit(data):
    beta = 0.0
    for _ in range(40):
        _, g, h = _cox_terms(data, beta)
        beta += max(-0.5, min(0.5, g / h))
    return beta


def _logp(p):
    return fsum(log(exp(-0.5 * (x - 2) ** 2) + exp(-0.5 * (x + 2) ** 2)) - 0.5 * log(2 * pi) - log(2) for x in p)


def _k(p, q, l):
    z = sqrt(5 * ((p[0] - q[0]) ** 2 + (p[1] - q[1]) ** 2)) / l
    return (1 + z + z * z / 3) * exp(-z)


def _cdf(n, mean):
    term, parts = exp(-mean), []
    for k in range(n + 1):
        parts.append(term)
        term *= mean / (k + 1)
    return fsum(parts)


def reference(method, rows):
    if method in ("stratified_cox_efron_partial_likelihood", "cox_deviance_residuals", "cox_score_residual_delta_beta"):
        cov = "age" if method == "cox_score_residual_delta_beta" else "prio"
        data = [(int(r["subject"]), r["stratum"], float(r["week"]), int(r["arrest"]), float(r[cov])) for r in rows]
        beta = _cox_fit(data)
        ll, _, info = _cox_terms(data, beta)
        if method == "stratified_cox_efron_partial_likelihood":
            return [{"beta": beta, "standard_error": 1 / sqrt(info), "log_likelihood_null": _cox_terms(data, 0.0)[0],
                     "log_likelihood_fit": ll, "events": sum(d[3] for d in data)}]
        out = []
        for i, s, t, e, x in sorted(data):
            w = exp(beta * x)
            haz, comp, xbar_own = [], [], 0.0
            for u in sorted(d[2] for d in data if d[1] == s and d[3] and d[2] <= t):
                risk = [d for d in data if d[1] == s and d[2] >= u]
                s0 = fsum(exp(beta * d[4]) for d in risk)
                xbar = fsum(exp(beta * d[4]) * d[4] for d in risk) / s0
                haz.append(1 / s0)
                comp.append(w * (x - xbar) / s0)
                if u == t:
                    xbar_own = xbar
            if method == "cox_deviance_residuals":
                m = e - fsum(haz) * w
                dev = sqrt(-2 * (m + (log(e - m) if e else 0.0)))
                out.append({"subject": i, "martingale": m, "deviance": dev if m > 0 else -dev})
            else:
                u_i = (x - xbar_own if e else 0.0) - fsum(comp)
                out.append({"subject": i, "score_residual": u_i, "delta_beta": u_i / info})
        return out
    if method == "stratified_harrell_concordance":
        total, out = [0, 0, 0], []
        for s in sorted({r["stratum"] for r in rows}) + ["ALL"]:
            if s != "ALL":
                g = [(float(r["week"]), int(r["arrest"]), float(r["risk_score"])) for r in rows if r["stratum"] == s]
                c = [0, 0, 0]
                for a in g:
                    for b in g:
                        if a[1] and (a[0] < b[0] or (a[0] == b[0] and not b[1])):
                            c[0 if a[2] > b[2] else 2 if a[2] == b[2] else 1] += 1
                total = [u + v for u, v in zip(total, c)]
            else:
                c = total
            out.append({"stratum": s, "comparable": sum(c), "concordant": c[0], "discordant": c[1], "tied": c[2],
                        "c_index": (c[0] + 0.5 * c[2]) / sum(c)})
        return out
    if method.endswith("_move"):
        two = "snooker" in method
        pos = {int(r["walker"]): ([float(r["x1"]), float(r["x2"])] if two else [float(r["x"])]) for r in rows if r["kind"] == "init"}
        acc = {w: 0 for w in pos}
        for r in sorted((r for r in rows if r["kind"] == "draw"), key=lambda r: (int(r["step"]), int(r["walker"]))):
            w = int(r["walker"])
            x = pos[w]
            extra = 0.0
            if method == "goodman_weare_stretch_move":
                j = pos[int(r["partner"])]
                z = (float(r["u_stretch"]) + 1) ** 2 / 2
                y = [j[0] + z * (x[0] - j[0])]
            else:
                a, b = pos[int(r["partner_a"])], pos[int(r["partner_b"])]
                if two:
                    c = pos[int(r["anchor"])]
                    norm = sqrt(fsum((u - v) ** 2 for u, v in zip(x, c)))
                    e = [(u - v) / norm for u, v in zip(x, c)]
                    step = 1.7 * fsum(ei * (ai - bi) for ei, ai, bi in zip(e, a, b))
                    y = [u + step * ei for u, ei in zip(x, e)]
                    extra = log(sqrt(fsum((u - v) ** 2 for u, v in zip(y, c)))) - log(norm)
                else:
                    y = [x[0] + 2.38 / sqrt(2) * (1 + 0.1 * float(r["normal_draw"])) * (a[0] - b[0])]
            u = float(r["u_accept"])
            if u == 0 or log(u) < extra + _logp(y) - _logp(x):
                pos[w] = y
                acc[w] += 1
        if two:
            return [{"walker": w, "final_x1": pos[w][0], "final_x2": pos[w][1], "accepted": acc[w]} for w in sorted(pos)]
        return [{"walker": w, "final_x": pos[w][0], "accepted": acc[w], "final_log_density": _logp(pos[w])} for w in sorted(pos)]
    if method == "sokal_windowed_integrated_autocorrelation_time":
        chains = {}
        for r in sorted(rows, key=lambda r: (int(r["walker"]), int(r["step"]))):
            chains.setdefault(r["walker"], []).append(float(r["x"]))
        rhos = []
        for v in chains.values():
            mean = fsum(v) / len(v)
            v = [a - mean for a in v]
            c = [fsum(v[i] * v[i + t] for i in range(len(v) - t)) for t in range(len(v))]
            rhos.append([a / c[0] for a in c])
        rho = [fsum(col) / len(rhos) for col in zip(*rhos)]
        for m in range(len(rho)):
            tau = 2 * fsum(rho[:m + 1]) - 1
            if m >= 5 * tau:
                break
        return [{"window": m, "tau": tau, "effective_samples": len(rows) / tau, "lag1_autocorrelation": rho[1]}]
    if method == "sequential_domain_reduction":
        state = [[10.0, 0.0, 0.0], [10.0, 0.0, 0.0]]
        best, out = None, []
        for r in sorted(rows, key=lambda r: int(r["iteration"])):
            p = (float(r["x"]), float(r["y"]))
            c1, c2 = [cos(2 * pi * v) for v in p]
            f = 20 * exp(-0.2 * sqrt(0.5 * (p[0] ** 2 + p[1] ** 2))) + exp(0.5 * (c1 + c2)) - 20 - exp(1)
            if best is None or f > best[0]:
                best = (f, p)
            row = {"iteration": int(r["iteration"])}
            for key, s, o in zip("xy", state, best[1]):
                d = 2 * (o - s[1]) / s[0]
                c = d * s[2]
                chat = sqrt(abs(c)) * (1 if c > 0 else -1 if c < 0 else 0)
                gamma = 0.5 * (1 + chat + 0.7 * (1 - chat))
                width = max((0.9 + abs(d) * (gamma - 0.9)) * s[0], 0.5)
                row[key + "_lower"] = max(-5.0, min(5.0, o - width / 2))
                row[key + "_upper"] = max(-5.0, min(5.0, o + width / 2))
                s[:] = [width, o, d]
            row["best_value"] = best[0]
            out.append(row)
        return out
    if method == "gp_upper_confidence_bound_acquisition":
        train = [((float(r["x"]), float(r["y"])), float(r["target"])) for r in rows if r["kind"] == "observed"]
        cand = [(float(r["x"]), float(r["y"])) for r in rows if r["kind"] == "candidate"]
        out = []
        for n in (1, 2, 3):
            K = [[_k(p, q, 1) + (0.001 if i == j else 0) for j, (q, _) in enumerate(train)] for i, (p, _) in enumerate(train)]
            alpha = _solve(K, [t for _, t in train])[0]
            best = None
            for c in cand:
                ks = [_k(c, p, 1) for p, _ in train]
                mu = fsum(a * b for a, b in zip(ks, alpha))
                s = sqrt(max(0.0, 1 - fsum(a * b for a, b in zip(ks, _solve(K, ks)[0]))))
                if best is None or mu + 2.5 * s > best[0]:
                    best = (mu + 2.5 * s, c, mu, s)
            ucb, c, mu, s = best
            target = -c[0] ** 2 - (c[1] - 1) ** 2 + 1
            out.append({"round": n, "x": c[0], "y": c[1], "mean": mu, "std": s, "ucb": ucb, "target": target})
            cand.remove(c)
            train.append((c, target))
        return out
    if method == "gp_marginal_likelihood_length_scale_selection":
        pts = [(float(r["x"]), float(r["y"])) for r in rows]
        mean = fsum(float(r["target"]) for r in rows) / len(rows)
        t = [float(r["target"]) - mean for r in rows]
        out = []
        for l in (0.25, 0.5, 1.0, 2.0, 4.0, 8.0):
            K = [[_k(p, q, l) + (0.001 if i == j else 0) for j, q in enumerate(pts)] for i, p in enumerate(pts)]
            alpha, pivots = _solve(K, t)
            fit = -0.5 * fsum(a * b for a, b in zip(t, alpha))
            det = fsum(log(v) for v in pivots)
            out.append({"length_scale": l, "data_fit": fit, "log_determinant": det,
                        "log_marginal_likelihood": fit - 0.5 * det - len(t) / 2 * log(2 * pi), "selected": 0})
        max(out, key=lambda r: r["log_marginal_likelihood"])["selected"] = 1
        return out
    if method == "poisson_peak_background_unmixing_covariance":
        a = [float(r["peak_profile"]) for r in rows]
        b = [float(r["background_profile"]) for r in rows]
        v = [18 * x + 30 * y for x, y in zip(a, b)]
        aa, bb, ab = [fsum(x * y / s for x, y, s in zip(p, q, v)) for p, q in ((a, a), (b, b), (a, b))]
        det = aa * bb - ab * ab
        ss = sqrt(bb / det)
        return [{"sigma_signal": ss, "sigma_background": sqrt(aa / det), "correlation": -ab / sqrt(aa * bb),
                 "relative_error_signal_percent": 100 * ss / 18, "independent_sigma_signal": 1 / sqrt(aa),
                 "independent_sigma_background": 1 / sqrt(bb)}]
    out = []
    for r in rows:
        B = float(r["background_mean"])
        n = 0
        while 1 - _cdf(n, B) > 0.05:
            n += 1
        lo, hi = 0.0, 200.0
        for _ in range(100):
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if _cdf(n, B + mid) > 0.05 else (lo, mid)
        out.append({"roi": r["roi"], "critical_count": n, "false_positive_probability": 1 - _cdf(n, B),
                    "detection_limit_signal": lo})
    return out
