"""Reviewed cases of task pack s01_physics."""

INPUT_SOURCE = "pack"
PACK = 's01_physics'
KEPT = ['thin_film_characteristic_matrix_reflectance', 'slab_waveguide_te_mode_solver', 'cooper_jacob_pumping_test', 'theis_variable_rate_superposition']
DIVERSITY = {'thin_film_characteristic_matrix_reflectance': 'Multilayer interference through complex 2x2 transfer matrices.', 'slab_waveguide_te_mode_solver': 'Transcendental eigenvalue problem of guided-wave optics with modal power confinement.', 'cooper_jacob_pumping_test': 'Hydrogeological late-time asymptotic inversion for aquifer properties.', 'theis_variable_rate_superposition': 'Linear superposition of the transient well function for variable stress.'}
CASES = dict.fromkeys(KEPT)
