# Suspected duplicates and candidates held for review

## Suspected duplicates inside the union

A separate model agent audited the pack tasks integrated up to the 1,043-task
checkpoint. It flagged 19 of them (1 with high confidence). They remain in
the union, because most are judgement calls. **Exclude these task IDs if you need
a strictly de-duplicated set**, then review them.

The audit screened by name and rationale and read instructions only for suspect
pairs. It did not cover the last two packs (21 tasks) or re-audit the older tasks
pairwise, so other related pairs may remain.

| Task ID | Overlaps with | Confidence | Reason given |
|---|---|---|---|
| `task_zenodo_20430_logistic_superstable_newton_feigenbaum` | `mandelbrot_component_nucleus_newton` | HIGH | Superstable logistic r and real superattracting c are conjugate (c=r(2-r)/4); both are Newton on the same period-p critical-orbit equation. Adds only the Feigenbaum ratio. |
| `task_zenodo_980_smith_ft_niche_breadth` | `seasonal_histogram_hellinger_distance` | MEDIUM | Smith FT is the Bhattacharyya coefficient sum sqrt(p*a), a monotone transform of Hellinger distance; different application (spec of the old task not re-read). |
| `task_zenodo_3445_chakraborty_majumder_sex_overlap` | `schoener_d_kernel_overlap` | MEDIUM | Both are the overlapping coefficient integral min(f,g) (D=1-0.5*L1); parametric normal fit versus gridded KDE on penguin traits. |
| `task_zenodo_20478_spatial_depth_deepest_flower` | `weiszfeld_spatial_median` | MEDIUM | Spatial median maximizes spatial depth; same per-species iris centre, restricted to sample points, plus depth summaries. |
| `task_zenodo_20491_relative_neighborhood_graph` | `gabriel_proximity_graph` | MEDIUM | Same empty-region proximity graph family (lune beta-skeleton, beta=2 vs 1); different feature pair and summaries. |
| `task_zenodo_20511_iq_quadrature_fm_discriminator` | `hilbert_analytic_instantaneous_frequency` | MEDIUM | Both demodulate FM as the phase derivative of a complex quadrature signal; only the quadrature construction differs. |
| `task_zenodo_956_centered_kernel_target_alignment` | `escoufier_rv_modularity` | MEDIUM | Centered alignment is the kernelized RV coefficient (identical for linear kernels); here Gaussian kernel against labels. |
| `task_zenodo_957_wilks_scatter_ratio_outlier` | `exact_minimum_covariance_determinant_subset` | MEDIUM | Minimizing det(A_(i)) is exact MCD with h=n-1, and Lambda is a monotone transform of the maximum Mahalanobis distance. |
| `task_zenodo_4867_alexandersson_standard_normal_homogeneity` | `fixed_segmentation` | MEDIUM | Maximizing T_k is the single-breakpoint L2 least-squares segmentation (T_k is proportional to the SSE reduction). |
| `task_zenodo_4867_sliding_window_discrepancy_peaks` | `fixed_segmentation` | MEDIUM | Heuristic window search over the same L2 segment cost used by exact segmentation. |
| `task_zenodo_20499_jaeckel_wilcoxon_rank_regression` | `theil_sen_line` | MEDIUM | For one predictor it is the |dx|-weighted median of pairwise slopes, a weighted Theil-Sen. |
| `task_zenodo_20472_passing_bablok_method_comparison` | `theil_sen_line` | MEDIUM | Shifted median of the same pairwise slopes. |
| `task_zenodo_20467_levina_bickel_intrinsic_dimension` | `two_nearest_neighbor_intrinsic_dimension` | MEDIUM | Both are Poisson-process maximum likelihood on neighbour-distance ratios; differ mainly in neighbourhood order k. |
| `task_zenodo_20491_least_squares_support_vector_machine` | `ridge_fuel_economy_calibration` | MEDIUM | Linear-kernel LS-SVM is the dual of ridge regression on +/-1 labels with unpenalized intercept (old spec not re-read). |
| `task_zenodo_20472_limited_information_maximum_likelihood` | `overidentified_two_stage_least_squares` | MEDIUM | Same mpg IV problem with the same instruments; LIML is the k-class sibling of 2SLS (one exogenous covariate differs). |
| `task_zenodo_20485_inverse_gaussian_log_link_glm` | `gamma_log_link_mean_regression` | MEDIUM | Same log-link GLM score solve; only the variance power changes (old spec not re-read). |
| `task_zenodo_22860_gamma_response_recharge_convolution` | `exponential_response_variable_projection_fit` | MEDIUM | Same recharge block-response convolution; exponential response is the gamma shape n=1 case (forward evaluation only). |
| `task_zenodo_20434_lorenz_taylor_series_integrator` | `lorenz_rk4_trajectory` | MEDIUM | Alternative high-accuracy one-step algorithm for the same Lorenz initial value problem. |
| `task_zenodo_20434_dormand_prince_adaptive_step_control` | `lorenz_rk4_trajectory` | MEDIUM | Alternative Runge-Kutta solver for the same Lorenz initial value problem; adds step control. |

## Pack candidates not integrated

456 candidates were written in task packs: 281 are in the union,
158 were rejected by a reviewer (mostly weak link to the cited notebook
cell, or duplicate), 3 failed validation and 14 passed validation but
were held back by the family overlap gate. The held ones need a human decision:

- `binary_segmentation_l2_changepoints` (g02_grounded)
- `bottom_up_merging_segmentation` (g02_grounded)
- `bayesian_online_changepoint_run_length` (g02_grounded)
- `fearnhead_exact_changepoint_posterior` (g04_grounded)
- `lowry_multivariate_ewma_chart` (p08_penguins2)
- `clayton_copula_pseudo_likelihood` (p08_penguins2)
- `frank_copula_kendall_inversion` (p08_penguins2)
- `chow_structural_break_test` (p09_mixed)
- `huntington_hill_equal_proportions` (p09_mixed)
- `gabaix_ibragimov_rank_size_tail` (p09_mixed)
- `yang_zhang_drift_independent_volatility` (p09_mixed)
- `huntington_hill_unemployed_apportionment` (p10_final)
- `tyler_m_estimator_shape` (p10_final)
- `yang_zhang_range_volatility` (p10_final)
