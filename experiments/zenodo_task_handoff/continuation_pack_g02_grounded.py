"""Reviewed cases of task pack g02_grounded."""

INPUT_SOURCE = "pack"
PACK = 'g02_grounded'
KEPT = ['binary_segmentation_l2_changepoints', 'bottom_up_merging_segmentation', 'sliding_window_discrepancy_peaks', 'bayesian_online_changepoint_run_length', 'subpixel_permittivity_smoothing_cylinder', 'yee_grid_numerical_dispersion_anisotropy', 'exact_ray_trace_cylindrical_lens_aberration']
DIVERSITY = {'binary_segmentation_l2_changepoints': 'Greedy top-down recursive splitting, unlike exact dynamic programming.', 'bottom_up_merging_segmentation': 'Agglomerative bottom-up merging of adjacent segments by smallest cost increase.', 'sliding_window_discrepancy_peaks': 'Local two-window discrepancy curve with non-maximum suppression.', 'bayesian_online_changepoint_run_length': 'Adams-MacKay sequential posterior over the run length since the last change.', 'subpixel_permittivity_smoothing_cylinder': 'Volume-fraction interface averaging versus staircased material assignment on a Yee grid.', 'yee_grid_numerical_dispersion_anisotropy': 'Solves the discrete 2D Yee dispersion relation for direction-dependent phase velocity error.', 'exact_ray_trace_cylindrical_lens_aberration': 'Exact Snell-law tracing through a circular dielectric cross-section, quantifying aberration.'}
CASES = dict.fromkeys(KEPT)
