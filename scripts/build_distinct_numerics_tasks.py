"""Validate distinct synthetic clustering, likelihood and convolution exercises."""

import argparse
import math
from pathlib import Path

from scripts.build_distinct_mechanics_tasks import validate_models
from scripts.build_zenodo_task_handoff import ROOT


def indexed(values, key, label="index"):
    return [{label: index, key: value} for index, value in enumerate(values)]


RATIO = math.log(3)
LOG_DENSITY = -.5*math.log(2*math.pi)
PHYSICAL_CASES = {
    "snell_transmission_and_tir": (
        1715, 4, "grid_spacing", {"incident_n":1.5,"transmitted_n":1,"angles_deg":[0,30,60]},
        "Model a sharp dielectric interface as an analytical comparison to grid refraction. "
        "Use Snell's law to compute transmitted angle from the surface normal or detect total "
        "internal reflection. Return incident_deg, total_internal_reflection (Boolean), and "
        "transmitted_deg (null in total internal reflection).",
        [{"incident_deg":0,"total_internal_reflection":False,"transmitted_deg":0.0},
         {"incident_deg":30,"total_internal_reflection":False,
          "transmitted_deg":math.degrees(math.atan2(3,math.sqrt(7)))},
         {"incident_deg":60,"total_internal_reflection":True,"transmitted_deg":None}],
    ),
    "fresnel_normal_power_balance": (
        1711, 6, "permittivity", {"indices":[1,2]},
        "Use the electromagnetic boundary conditions at a lossless nonmagnetic planar interface "
        "at normal incidence. The inputs are incident and transmitted refractive indices. "
        "Return one row with the reflected and transmitted fractions of incident power as reflectance "
        "and transmittance.",
        [{"reflectance":1/9,"transmittance":8/9}],
    ),
    "fdtd_courant_stability_limit": (
        1712, 8, "Grid", {"spacing_m":[3e-7,4e-7],"speed_m_per_s":300000000,"fraction":.9},
        "Find the Courant stability limit on the time step for a two-dimensional rectangular "
        "Yee mesh with the given spacings and maximum wave speed. Return maximum_dt_fs and "
        "selected_dt_fs, the specified fraction of the limit. Report values in femtoseconds.",
        [{"maximum_dt_fs":.8,"selected_dt_fs":.72}],
    ),
    "yee_periodic_leapfrog": (
        1716, 9, "permeability", {"e":[1,0,-1,0],"h":[0,0,0,0],"ch":.5,"ce":.5},
        "For one periodic reduced Yee step update h_i <- h_i + ch*(e_(i+1)-e_i) and then "
        "e_i <- e_i + ce*(new_h_i-new_h_(i-1)). Wrap neighbors around the boundary. "
        "Return cell (zero-based), e and h in ascending cell order.",
        [{"cell":i,"e":e,"h":h} for i,(e,h) in enumerate([(0.5,-0.5),(0.0,-0.5),(-0.5,0.5),(0.0,0.5)])],
    ),
    "euler_global_error_scaling": (
        22628, 9, "h*v", {"position":2,"velocity":5,"acceleration":-2,"duration":1,"steps":[2,4,8]},
        "Integrate position and velocity under constant acceleration using simultaneous "
        "forward Euler updates. Compare the terminal position with its exact value at the "
        "same duration. For each step count return steps, position, and signed_error "
        "defined as numerical minus exact position.",
        [{"steps":n,"position":6+1/n,"signed_error":1/n} for n in (2,4,8)],
    ),
    "tensor_gauss_polynomial_integration": (
        21926, 6, 'options["method"] = "quad"',
        {"terms":[[3,0,0],[2,2,0],[3,2,2],[1,1,3]]},
        "Integrate the polynomial on the square [-1,1] x [-1,1] using the tensor product of "
        "the two-node Gauss-Legendre formula. Each term is [coefficient, x_degree, y_degree]. "
        "Return one row with integral.",
        [{"integral":16.0}],
    ),
    "total_degree_interaction_basis": (
        21933, 5, "init_basis_sgpc",
        {"dimension_maxima":[2,1,2],"total_degree":2,"interaction_order":1},
        "Construct the polynomial-chaos index set obeying the per-coordinate maximum degrees, "
        "the total-degree bound and the maximum number of nonzero coordinates. Return degree_x, "
        "degree_y, and degree_z sorted lexicographically by that tuple.",
        [{"degree_x":x,"degree_y":y,"degree_z":z} for x,y,z in
         ((0,0,0),(0,0,1),(0,0,2),(0,1,0),(1,0,0),(2,0,0))],
    ),
}
RECIPES = {
    "dbscan_density_reachability": (
        1619, 27, "cluster.DBSCAN",
        {"points": [0,1,2,8,9,10,15], "eps": 1.1, "min_samples": 3},
        "Run one-dimensional DBSCAN using closed epsilon neighborhoods including the point itself. "
        "Label clusters from zero in order of first core index, and label noise -1. "
        "Return point (zero-based), cluster and Boolean core in input order.",
        [{"point":i,"cluster":c,"core":i in (1,4)} for i,c in enumerate([0,0,0,1,1,1,-1])],
    ),
    "mutual_reachability_spanning_tree": (
        1622, 6, "gen_min_span_tree",
        {"points":[0,1,4,8],"neighbor_rank":2},
        "For each point its core distance is the given kth neighbor distance excluding itself. "
        "Create a complete graph with edge weight max(core_i, core_j, abs(point_i-point_j)). "
        "Run Kruskal's minimum spanning tree using weight then ordered endpoint indices as priorities. "
        "Return first, second, distance in selection order using zero-based indices.",
        [{"first":0,"second":1,"distance":4.0},{"first":0,"second":2,"distance":4.0},
         {"first":1,"second":3,"distance":7.0}],
    ),
    "ward_minimum_variance_merges": (
        1619, 24, "linkage':'ward'",
        {"points":[0,1,5,9]},
        "Apply Ward hierarchical clustering of the scalar observations. Select the pair minimizing "
        "the increase in within-cluster sum of squares, using smaller index pairs for ties. "
        "Use original indices 0 to n-1 and then number merges from n. Return first, second, "
        "height (square root of twice the objective increase), and size in merge order.",
        [{"first":0,"second":1,"height":1.0,"size":2},
         {"first":2,"second":3,"height":4.0,"size":2},
         {"first":4,"second":5,"height":6.5*math.sqrt(2),"size":4}],
    ),
    "lloyd_centroid_update": (
        1619, 12, "cluster.KMeans",
        {"points":[0,1,9,10],"centers":[0,8]},
        "Perform one Lloyd update. Assign each observation to the closest supplied center, "
        "breaking ties by lower center index, then replace centers by their assigned group "
        "means. Return cluster (zero-based), center, and post-update group sse in index order.",
        [{"cluster":0,"center":.5,"sse":.5},{"cluster":1,"center":9.5,"sse":.5}],
    ),
    "gaussian_mean_shift": (
        1619, 18, "cluster.MeanShift",
        {"points":[0,2,4],"seeds":[2,1],"bandwidth":1},
        "Apply one Gaussian mean-shift iteration to each supplied seed. Weight each observation "
        "by exp(-(observation-seed)^2/(2*bandwidth^2)). Return seed (zero-based input index) "
        "and updated position in input order.",
        indexed([2.0, 2*(1+2*math.exp(-4))/(2+math.exp(-4))],"updated","seed"),
    ),
    "partition_adjusted_rand": (
        1623, 13, "n_clusters_arr",
        {"labels_a":[0,0,0,1,1,1],"labels_b":[1,1,2,2,2,2]},
        "Compare the two partitions of the same observations with the adjusted Rand index "
        "correcting the pair agreement for chance. Return one object with adjusted_rand.",
        [{"adjusted_rand":12/37}],
    ),
    "cluster_medoids": (
        1624, 10, "selection_method='medoid'",
        {"labels":[0,0,0,1,1,1],"points":[0,2,7,9,10,13]},
        "For each given cluster choose the actual member minimizing summed distances "
        "to all members. Break ties by smallest input index. Return cluster, medoid "
        "(zero-based observation), and total_distance in cluster order.",
        [{"cluster":0,"medoid":1,"total_distance":7.0},{"cluster":1,"medoid":4,"total_distance":4.0}],
    ),
    "inverse_exemplar_memberships": (
        1618, 13, "dist_membership_vector",
        {"point":3,"exemplars":[[0,1],[4,8],[9,12]]},
        "Find the distance from the query point to the nearest exemplar of each cluster. "
        "Normalize the reciprocals of those distances into probabilities that sum to one. "
        "Return cluster (zero-based) and membership in cluster order.",
        indexed([.3,.6,.1],"membership","cluster"),
    ),
    "gaussian_location_scale_mle": (
        26512, 2, "norm.logpdf",
        {"samples":[-2,0,2,4]},
        "Fit the mean and strictly positive scale of a normal distribution by maximum likelihood. "
        "Return one row with mean, scale and minimum_nll, including the likelihood's normalizing constants.",
        [{"mean":1.0,"scale":math.sqrt(5),"minimum_nll":2*(1+math.log(10*math.pi))}],
    ),
    "student_t_latent_precisions": (
        1393, 5, "logtau",
        {"df":3,"location":0,"scale":2,"samples":[0,2,4,6]},
        "Express the Student t model as a Gaussian with latent Gamma precision whose prior "
        "shape and rate are df/2. For each observation return the posterior mean precision "
        "under this mixture model, as index (zero-based) and precision.",
        indexed([4/3,1.0,4/7,1/3],"precision"),
    ),
    "bernoulli_gaussian_log_joint": (
        5067, 7, "def log_joint",
        {"features":[[1],[1],[-1]],"labels":[1,0,0],"coefficients":[[0],[RATIO]]},
        "For each coefficient vector, compute the normalized standard-normal prior log density "
        "and the Bernoulli logistic-regression log likelihood for the inputs and binary labels. "
        "Return case (zero-based), prior, log_likelihood and log_joint, using natural logs.",
        [{"case":0,"prior":LOG_DENSITY,"log_likelihood":math.log(.125),
          "log_joint":LOG_DENSITY+math.log(.125)},
         {"case":1,"prior":LOG_DENSITY-RATIO**2/2,"log_likelihood":math.log(9/64),
          "log_joint":LOG_DENSITY-RATIO**2/2+math.log(9/64)}],
    ),
    "convolution_adjoint_overlap_add": (
        5063, 29, "transposed conv",
        {"signal":[1,2,3],"kernel":[2,-1,1],"stride":2},
        "Compute the adjoint of valid strided cross-correlation: spread each input amplitude "
        "across an unflipped kernel starting at its input index times stride, then sum the "
        "overlaps. Return index and amplitude for the entire implied output.",
        indexed([2,-1,5,-2,8,-3,3],"amplitude"),
    ),
    "valid_multichannel_cross_correlation": (
        5063, 32, "1D kernel",
        {"signal":[[1,2],[3,4],[0,-1],[2,2]],"kernel":[[2,-1],[1,3]]},
        "Compute valid unit-stride one-dimensional cross-correlation without flipping the kernel. "
        "Each position has two channels; sum matching products over both positions and channels. "
        "Return index and response in ascending output index order.",
        indexed([15,-1,9],"response"),
    ),
    "linear_batch_gradient_update": (
        5072, 12, "def loss",
        {"x":[0,1,2],"y":[1,3,5],"slope":0,"intercept":0,"rate":.1},
        "Apply exactly one simultaneous full-batch gradient descent step with the given "
        "learning rate to slope and intercept of a scalar linear model. The objective is "
        "mean squared error with no factor of one half. Return one row with slope and intercept.",
        [{"slope":13/15,"intercept":.6}],
    ),
    "normalized_laplacian_spectrum": (
        1619, 21, "cluster.SpectralClustering",
        {"vertices":4,"edges":[[0,1],[1,2],[2,3],[3,0]]},
        "Construct the symmetric normalized Laplacian I-D^(-1/2) A D^(-1/2) for this undirected "
        "unweighted graph. Return the full eigenvalue spectrum ascending with multiplicity "
        "as order (zero-based) and eigenvalue.",
        indexed([0.0,1.0,1.0,2.0],"eigenvalue","order"),
    ),
}
RECIPES.update(PHYSICAL_CASES)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    out = parser.parse_args().output.resolve()
    if ROOT not in out.parents or out.exists():
        parser.error("Use a new directory inside the project")
    validate_models(out, "numerical_methods_reference.py", RECIPES)


if __name__ == "__main__":
    main()
