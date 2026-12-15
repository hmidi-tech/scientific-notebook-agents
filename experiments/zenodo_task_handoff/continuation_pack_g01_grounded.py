"""Reviewed cases of task pack g01_grounded."""

INPUT_SOURCE = "pack"
PACK = 'g01_grounded'
KEPT = ['life_mean_field_density_closure', 'life_exhaustive_damage_spreading', 'life_spatial_block_entropy', 'life_attractor_transient_and_period', 'teager_kaiser_desa2_fm_demodulation', 'interpolated_zero_crossing_fm_frequency']
DIVERSITY = {'life_mean_field_density_closure': 'Mean-field closure of a cellular automaton tests how neighbour correlations break the independence approximation.', 'life_exhaustive_damage_spreading': 'Damage spreading measures the sensitivity of the automaton dynamics to single-site perturbations.', 'life_spatial_block_entropy': 'Block entropy and total correlation quantify spatial order emerging in a cellular automaton.', 'life_attractor_transient_and_period': 'Orbit cycle detection characterises the attractors of a finite deterministic automaton.', 'teager_kaiser_desa2_fm_demodulation': 'Energy separation demodulates FM from three-to-five-sample nonlinear differences without a quadrature signal.', 'interpolated_zero_crossing_fm_frequency': 'Zero-crossing period measurement is a time-domain frequency estimator that averages over each carrier cycle.'}
CASES = dict.fromkeys(KEPT)
