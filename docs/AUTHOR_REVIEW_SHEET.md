# Author review sheet: duplicate decisions and suspected overlaps

Prepared on 16 December 2026 for the three authors **before submission**. The
relationship classes below were drafted by an AI assistant (Claude Code) from
the reviewer's recorded reason only; no author or domain expert has confirmed
them yet. Please tick a box per row, or correct the class. Until then, the paper
describes these classes as a provisional reading, not as expert validation.

Classes: **A** same method (possibly new data or parameters); **B** algebraic
relation (special case, affine or monotone transform, same objective or equations
solved differently); **C** related but distinct method; **D** uncertain.

Sources: `experiments/zenodo_task_handoff/packs/*/rejected.json` (tracked) and
`paper/data/pack_gate.json`. `LABEL` = the reviewer wrote `DUPLICATE:`;
`ADJUDICATED` = the reviewer wrote a free-text reason, which we mapped to a
decision category in the versioned file `paper/config/free_text_reasons.json`
(14 free-text reasons: 9 duplicate, 5 trivial). The audit stops on any
unmapped free-text reason instead of guessing.

Provisional counts: A 11, B 9, C 7, D 2 (total 29). The energy-distance row was
moved from B to C on 16 December 2026 because the reviewer's reason conflates the
distance-induced and Gaussian kernels. The candidates come from
11 of the 18 packs that contributed to the union.

## 1. The 29 candidates rejected as duplicated methods (18 contributing packs)

| Pack | Rejected candidate | Reviewer's reason (verbatim, truncated) | Source | Exact flag | Draft class | Author check |
|---|---|---|---|---|---|---|
| g03_grounded | `lorenz_benettin_largest_exponent` | DUPLICATE: single-vector special case of lorenz_kaplan_yorke_qr_spectrum. | LABEL | no | B special case | [ ] agree / [ ] change |
| g03_grounded | `teager_kaiser_desa2_demodulation` | DUPLICATE: same DESA-2 algorithm as g01 teager_kaiser_desa2_fm_demodulation. | LABEL | no | A same method | [ ] agree / [ ] change |
| g04_grounded | `repair_grammar_compression` | DUPLICATE: alternative dictionary/grammar compression of the same bit string as lempel_ziv_1976_exhaustive_complexity. | LABEL | no | C related, distinct | [ ] agree / [ ] change |
| g04_grounded | `percolation_cluster_labeling_mean_size` | DUPLICATE: connected-component labeling as in alaska_components, on grid data with size summaries. | LABEL | no | A same core algorithm | [ ] agree / [ ] change |
| g04_grounded | `matteson_james_e_divisive_energy` | DUPLICATE: alternative algorithm for multiple change-point segmentation of a piecewise-constant signal (fixed_segmentation). | LABEL | no | C related, distinct | [ ] agree / [ ] change |
| g04_grounded | `levinson_durbin_linear_prediction` | DUPLICATE: alternative solver for the Yule-Walker equations of ar2_yule_walker_system at a higher order. | LABEL | no | B same equations, other solver | [ ] agree / [ ] change |
| g04_grounded | `ima_adpcm_waveform_coding` | DUPLICATE: adaptive-step differential waveform coding, alternative algorithm to adaptive_delta_modulation_jayant. | LABEL | no | C related, distinct | [ ] agree / [ ] change |
| p04_testing | `cliff_delta_asymmetric_interval` | Cliff delta equals 2*relative_effect-1, the estimand of the earlier brunner_munzel_relative_effect (same variable, effect-size restatement with an interval). | ADJUDICATED | no | B affine transform | [ ] agree / [ ] change |
| p05_morphometry | `mao_tau_sample_rarefaction` | Mathematically the same hypergeometric rarefaction formula as the earlier hurlbert_rarefaction_flipper_morphotypes. | ADJUDICATED | no | A same formula | [ ] agree / [ ] change |
| p06_unsupervised | `stahel_donoho_outlyingness` | Same projection outlyingness as the earlier stahel_donoho_projection_outlyingness (p02), with different data and direction grid. | ADJUDICATED | no | A same method | [ ] agree / [ ] change |
| p06_unsupervised | `kozachenko_leonenko_entropy` | Same estimator as the earlier kozachenko_leonenko_differential_entropy (p02), with different data, k and scaling. | ADJUDICATED | no | A same estimator | [ ] agree / [ ] change |
| p07_categorical | `theil_uncertainty_coefficient` | Normalized plug-in mutual information; symmetric U is the symmetrical uncertainty of the earlier correlation_based_feature_subset_merit, and mutual information repeats... | ADJUDICATED | no | B normalization of same quantity | [ ] agree / [ ] change |
| p07_categorical | `one_way_intraclass_correlation_bill_depth` | Monotone re-expression (F-1)/(F+n0-1) of the one-way ANOVA F in the existing classical_anova. | ADJUDICATED | no | B monotone transform | [ ] agree / [ ] change |
| p07_categorical | `normal_inverse_gamma_conjugate_update` | Intercept-only special case of the earlier normal_inverse_gamma_bayesian_regression (p03). | ADJUDICATED | no | B special case | [ ] agree / [ ] change |
| p07_categorical | `schwarz_bic_model_weights_adelie_flipper` | Same Gaussian least-squares information-criterion model comparison as the existing gaussian_model_small_sample_aicc with a different penalty. | ADJUDICATED | no | C related, distinct | [ ] agree / [ ] change |
| p07_categorical | `response_propensity_cell_weighting` | Same Hajek inverse-propensity weighted mean as the earlier hajek_inverse_probability_weighting (p03). | ADJUDICATED | no | A same estimator | [ ] agree / [ ] change |
| p08_penguins2 | `laney_p_prime_overdispersion_chart` | DUPLICATE: overdispersion-rescaled binomial z-score limits, equivalent in purpose and form to p09 spiegelhalter_funnel_overdispersion_limits. | LABEL | no | D uncertain | [ ] agree / [ ] change |
| p08_penguins2 | `genest_remillard_independence_cvm` | DUPLICATE: Cramer-von Mises functional of the empirical independence process, essentially p09 hoeffding_d_independence with a different integrating measure. | LABEL | no | C related, distinct | [ ] agree / [ ] change |
| p08_penguins2 | `rao_canonical_discriminant_roots` | DUPLICATE: same W^-1 B eigenproblem as existing multivariate_pillai_trace (Pillai trace is the sum of squared canonical correlations). | LABEL | no | B shared eigenproblem | [ ] agree / [ ] change |
| p09_mixed | `szekely_rizzo_energy_distance` | DUPLICATE: energy distance is mathematically MMD with the distance-induced kernel (existing gaussian_kernel_two_sample_mmd). | LABEL | no | C related, distinct (energy distance is MMD with a distance-induced kernel; the earlier task uses a Gaussian kernel, so the two are not equal) | [ ] agree / [ ] change |
| p09_mixed | `kaiser_meyer_olkin_adequacy` | DUPLICATE: same method as p08 kaiser_meyer_olkin_adequacy, only the dataset differs. | LABEL | yes | A same method | [ ] agree / [ ] change |
| p09_mixed | `van_der_waerden_normal_scores_location` | DUPLICATE: Kruskal-Wallis linear rank statistic (existing kruskal_tie_corrected) with only the score function changed to normal scores. | LABEL | no | C related, distinct | [ ] agree / [ ] change |
| p09_mixed | `fisher_jenks_optimal_breaks` | DUPLICATE: exact within-segment sum-of-squares dynamic programming on a sorted sequence, equivalent to existing fixed_segmentation. | LABEL | no | B same objective | [ ] agree / [ ] change |
| p10_final | `mood_median_test_body_mass` | DUPLICATE: uncorrected Pearson chi-square on a derived 2 x 3 table, a data variation of pearson_contingency_independence after a median split. | LABEL | no | A same test, derived data | [ ] agree / [ ] change |
| p10_final | `epps_pulley_characteristic_normality` | DUPLICATE: the univariate BHEP statistic that henze_zirkler_multivariate_normality generalizes; only the dimension and smoothing parameter differ. | LABEL | no | B special case | [ ] agree / [ ] change |
| p10_final | `kuiper_two_sample_circular_statistic` | DUPLICATE: on these data D_plus is 0, so V equals the two-sample KS distance of class_pair_ks (lambda is a monotone transform); flipper length is also not circular. | LABEL | no | D coincides on these data only | [ ] agree / [ ] change |
| p10_final | `kitagawa_rate_difference_decomposition` | DUPLICATE: symmetric_life_expectancy_decomposition already applies the symmetric Kitagawa decomposition; this is a data variation. | LABEL | no | A same method | [ ] agree / [ ] change |
| s03_signals | `keys_cubic_convolution_resampling` | DUPLICATE: same Keys a=-0.5 cubic convolution as s02 keys_cubic_convolution_interpolation (source also loose) | LABEL | no | A same method | [ ] agree / [ ] change |
| s04_lifesciences | `theis_pumping_rate_superposition` | DUPLICATE: same Theis variable-rate superposition as s01 theis_variable_rate_superposition | LABEL | no | A same method | [ ] agree / [ ] change |

## 2. The 19 overlaps flagged inside the union (model audit, `DUPLICATE_FLAGS.md`)

These tasks remain in the frozen union. Structural columns are recomputed in this run.

| Task | Overlaps with | Confidence | Same skeleton | Same dataset | Instruction Jaccard | Author decision |
|---|---|---|---|---|---|---|
| `task_zenodo_20430_logistic_superstable_newton_feigenbaum` | `task_zenodo_20430_mandelbrot_component_nucleus_newton` | HIGH | no | no | 0.092 | [ ] keep / [ ] exclude in a revised subset |
| `task_zenodo_980_smith_ft_niche_breadth` | `task_zenodo_986_seasonal_histogram_hellinger_distance` | MEDIUM | no | no | 0.034 | [ ] keep / [ ] exclude in a revised subset |
| `task_zenodo_3445_chakraborty_majumder_sex_overlap` | `task_zenodo_3415_schoener_d_kernel_overlap` | MEDIUM | yes | yes | 0.148 | [ ] keep / [ ] exclude in a revised subset |
| `task_zenodo_20478_spatial_depth_deepest_flower` | `task_zenodo_20491_weiszfeld_spatial_median` | MEDIUM | yes | yes | 0.176 | [ ] keep / [ ] exclude in a revised subset |
| `task_zenodo_20491_relative_neighborhood_graph` | `task_zenodo_20478_gabriel_proximity_graph` | MEDIUM | yes | yes | 0.379 | [ ] keep / [ ] exclude in a revised subset |
| `task_zenodo_20511_iq_quadrature_fm_discriminator` | `task_zenodo_20511_hilbert_analytic_instantaneous_frequency` | MEDIUM | yes | yes | 0.13 | [ ] keep / [ ] exclude in a revised subset |
| `task_zenodo_956_centered_kernel_target_alignment` | `task_zenodo_3432_escoufier_rv_modularity` | MEDIUM | no | no | 0.078 | [ ] keep / [ ] exclude in a revised subset |
| `task_zenodo_957_wilks_scatter_ratio_outlier` | `task_zenodo_3373_exact_minimum_covariance_determinant_subset` | MEDIUM | no | no | 0.035 | [ ] keep / [ ] exclude in a revised subset |
| `task_zenodo_4867_alexandersson_standard_normal_homogeneity` | `task_zenodo_4866_fixed_segmentation` | MEDIUM | no | no | 0.036 | [ ] keep / [ ] exclude in a revised subset |
| `task_zenodo_4867_sliding_window_discrepancy_peaks` | `task_zenodo_4866_fixed_segmentation` | MEDIUM | no | no | 0.031 | [ ] keep / [ ] exclude in a revised subset |
| `task_zenodo_20499_jaeckel_wilcoxon_rank_regression` | `task_zenodo_3447_theil_sen_line` | MEDIUM | no | no | 0.042 | [ ] keep / [ ] exclude in a revised subset |
| `task_zenodo_20472_passing_bablok_method_comparison` | `task_zenodo_3447_theil_sen_line` | MEDIUM | no | no | 0.039 | [ ] keep / [ ] exclude in a revised subset |
| `task_zenodo_20467_levina_bickel_intrinsic_dimension` | `task_zenodo_3431_two_nearest_neighbor_intrinsic_dimension` | MEDIUM | no | yes | 0.061 | [ ] keep / [ ] exclude in a revised subset |
| `task_zenodo_20491_least_squares_support_vector_machine` | `task_zenodo_938_ridge_fuel_economy_calibration` | MEDIUM | no | no | 0.045 | [ ] keep / [ ] exclude in a revised subset |
| `task_zenodo_20472_limited_information_maximum_likelihood` | `task_zenodo_20445_overidentified_two_stage_least_squares` | MEDIUM | no | yes | 0.071 | [ ] keep / [ ] exclude in a revised subset |
| `task_zenodo_20485_inverse_gaussian_log_link_glm` | `task_zenodo_938_gamma_log_link_mean_regression` | MEDIUM | no | yes | 0.053 | [ ] keep / [ ] exclude in a revised subset |
| `task_zenodo_22860_gamma_response_recharge_convolution` | `task_zenodo_22860_exponential_response_variable_projection_fit` | MEDIUM | no | no | 0.076 | [ ] keep / [ ] exclude in a revised subset |
| `task_zenodo_20434_lorenz_taylor_series_integrator` | `task_zenodo_4417_lorenz_rk4_trajectory` | MEDIUM | no | no | 0.01 | [ ] keep / [ ] exclude in a revised subset |
| `task_zenodo_20434_dormand_prince_adaptive_step_control` | `task_zenodo_4417_lorenz_rk4_trajectory` | MEDIUM | no | no | 0.034 | [ ] keep / [ ] exclude in a revised subset |

## 3. What to do with the result

- Do not edit the frozen union or its archive. If tasks are excluded, record the
  revised subset as a new, separately identified list with its own hash.
- If any class changes, update Appendix E of `paper/appendix.tex`.
- Record who reviewed which rows (initials and date) below.

Reviewed by: ____________________  Date: __________
