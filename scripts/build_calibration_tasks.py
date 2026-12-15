"""Verify original calibration and experiment-design cases from archived notebooks."""

import argparse
import math
from pathlib import Path

from scripts.build_distinct_mechanics_tasks import validate_models
from scripts.build_zenodo_task_handoff import ROOT


SQRT2 = math.sqrt(2)
RECIPES = {
    "inverse_tanh_exponential_sensitivity": (
        5064, 25, "arctanh", {"observations": [1, math.exp(.5), math.exp(-.75)]},
        "The observation map is y=exp(tanh(x)). For each observation recover x and the derivative "
        "dx/dy of the inverse. Return zero-based index, latent, and sensitivity in input order.",
        [{"index": i, "latent": x, "sensitivity": dy} for i,(x,dy) in
         enumerate([(0.,1.),(.5*math.log(3),4*math.exp(-.5)/3),(-.5*math.log(7),16*math.exp(.75)/7)])],
    ),
    "rotated_coordinate_covariance": (
        22608, 13, "RGl", {"angle_deg": 45, "covariance": [[4,1],[1,2]]},
        "Rotate a 2D measurement distribution counterclockwise by the given angle and propagate "
        "its covariance. Return row, column and covariance in zero-based row-major order.",
        [{"row":0,"column":0,"covariance":2.0},{"row":0,"column":1,"covariance":1.0},
         {"row":1,"column":0,"covariance":1.0},{"row":1,"column":1,"covariance":4.0}],
    ),
    "underdetermined_minimum_norm_calibration": (
        22610, 46, "lstsq", {"rows":[[1,0,1],[0,1,1]],"observations":[4,5]},
        "Find the minimum Euclidean norm coefficient vector among exact solutions to rows times "
        "coefficients = observations. Return zero-based index and coefficient.",
        [{"index":i,"coefficient":v} for i,v in enumerate([1.,2.,3.])],
    ),
    "fixed_axis_rotation_commutator": (
        22639, 31, "RZXY", {"angles_deg":[90,90],"vector":[1,2,3]},
        "Compare applying rotations about fixed global X and Y axes using right-hand convention. "
        "angles_deg lists X then Y angle. In order XY apply X first, then Y. For each order return "
        "order, x, y, z, in the sequence XY, YX.",
        [{"order":"XY","x":2.,"y":-3.,"z":-1.},{"order":"YX","x":3.,"y":1.,"z":2.}],
    ),
    "coupled_pendulum_energy": (
        22603, 11, "omega10",
        {"masses":[2,1],"lengths":[1,2],"gravity":10,
         "states":[[0,0,1,1],[0,math.pi,1,1],[math.pi/2,0,2,3]]},
        "Model two point masses on a serial double pendulum with massless rods. Each state lists "
        "[first absolute angle, second absolute angle, first rate, second rate]. Angles are "
        "measured in radians from vertically downward. Take gravitational potential zero at "
        "the pivot height. Return zero-based index, kinetic, and potential energy for each state.",
        [{"index":0,"kinetic":5.5,"potential":-50.0},{"index":1,"kinetic":1.5,"potential":-10.0},
         {"index":2,"kinetic":24.0,"potential":-20.0}],
    ),
    "richardson_gradient_extrapolation": (
        21930, 12, "gradient_idx",
        {"step":.5,"probes":[[.625,-.625,.265625,-.265625],[1.75,-1.75,.78125,-.78125]]},
        "For each coordinate the probes give [f(+h),f(-h),f(+h/2),f(-h/2)] about a base point. "
        "Use centered differences and Richardson extrapolation to cancel the leading quadratic "
        "step-size error. Return coordinate, extrapolated gradient, and correction to the fine estimate.",
        [{"coordinate":0,"gradient":1.0,"correction":-.0625},
         {"coordinate":1,"gradient":3.0,"correction":-.125}],
    ),
    "design_matrix_mutual_coherence": (
        21937, 4, "mutual coherence", {"matrix":[[1,0,1],[0,-1,2],[0,0,2]]},
        "Compute the mutual coherence of a design matrix. Return first and second (zero-based "
        "column indices, smallest pair on ties) and coherence, the maximum absolute cosine "
        "over distinct columns.",
        [{"first":1,"second":2,"coherence":2/3}],
    ),
    "d_optimal_information_determinant": (
        21937, 8, "D optimal",
        {"designs":{"collinear":[[1,2],[2,4],[3,6]],"spread":[[1,1],[1,-1],[1,2]]}},
        "For each named two-parameter design, compute the determinant of its unscaled information "
        "matrix X-transpose X. Return design and information_determinant in name order.",
        [{"design":"collinear","information_determinant":0.0},
         {"design":"spread","information_determinant":14.0}],
    ),
    "sample_grid_voronoi_coverage": (
        21936, 2, "np.linspace",
        {"sites":[[0,0],[2,0],[0,2],[9,9]],"validation":[[1,0],[1,1],[2,1],[0,2],[0,0]]},
        "Assign each validation point to its Euclidean-nearest design site. Use the smallest site "
        "index for ties. Return zero-based site, count, and largest_distance among its assignments "
        "(null for no assignments), in site order.",
        [{"site":0,"count":3,"largest_distance":SQRT2},{"site":1,"count":1,"largest_distance":1.0},
         {"site":2,"count":1,"largest_distance":0.0},{"site":3,"count":0,"largest_distance":None}],
    ),
    "piecewise_surrogate_heldout_gain": (
        21927, 10, "MEStatic",
        {"predictions":[[1,100,2,100],[5,100,4,100],[100,1,100,2],[100,3,100,5]],
         "truth":[2,3,3,5],"partitions":[0,0,1,1]},
        "Compare region-routed predictions from a global surrogate and a multi-element surrogate "
        "on held-out observations. For each observation the prediction row is [global region 0, "
        "global region 1, local region 0, local region 1]. Use its assigned partition to choose "
        "predictions. Return region and sse_improvement (global minus local) for each partition.",
        [{"region":0,"sse_improvement":4.0},{"region":1,"sse_improvement":7.0}],
    ),
    "validation_range_normalized_rmse": (
        21932, 7, "validate_gpc_mc", {"observed":[2,4,6,8],"predicted":[3,2,5,10]},
        "Evaluate held-out surrogate predictions. Return the signed mean prediction error bias "
        "(prediction minus observation) and range_normalized_rmse (RMSE divided by observed range).",
        [{"bias":0.0,"range_normalized_rmse":math.sqrt(10)/12}],
    ),
    "gradient_active_subspace_projection": (
        21921, 8, "Session", {"gradients":[[1,1],[2,2],[1,1]],"points":[[1,1],[3,-3],[0,2]]},
        "Form the second moment matrix of the supplied gradient vectors and take its leading unit "
        "eigenvector, oriented with positive first coordinate. Project each supplied point onto "
        "this axis. Return x, y, and active_coordinate in point order.",
        [{"x":1,"y":1,"active_coordinate":SQRT2},{"x":3,"y":-3,"active_coordinate":0.0},
         {"x":0,"y":2,"active_coordinate":SQRT2}],
    ),
    "lasso_coordinate_descent_sweep": (
        21919, 6, "LarsLasso",
        {"matrix":[[1,1],[1,-1],[2,0]],"targets":[4,2,0],"initial":[0,2],"penalty":1},
        "Perform one cyclic coordinate descent sweep for the objective half squared residual "
        "norm plus penalty times the coefficient L1 norm, with no intercept. Update columns in "
        "input order, using earlier updated values. Return column (zero-based) and coefficient.",
        [{"column":0,"coefficient":5/6},{"column":1,"coefficient":.5}],
    ),
    "tanh_directional_linearization": (
        5064, 5, "jnp.tanh",
        {"weights":[2,1],"bias":-1.0,"points":[[0,1],[1,0]],"directions":[[1,3],[-1,2]]},
        "For scalar tanh(weights dot point + bias), evaluate the function and its directional "
        "derivative along the supplied, unnormalized direction at each point. Return index, "
        "value and directional_derivative in input order.",
        [{"index":0,"value":0.0,"directional_derivative":5.0},
         {"index":1,"value":math.tanh(1),"directional_derivative":0.0}],
    ),
}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    output = parser.parse_args().output.resolve()
    if ROOT not in output.parents or output.exists():
        parser.error("Use a new output directory inside the project")
    validate_models(output, "calibration_reference.py", RECIPES)
