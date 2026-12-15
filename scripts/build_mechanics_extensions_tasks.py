"""Validate analytical tasks on derived mechanics and circuit methods."""

import argparse
import math
from pathlib import Path

from scripts.build_distinct_mechanics_tasks import validate_models
from scripts.build_zenodo_task_handoff import ROOT


def rows(keys, values):
    return [dict(zip(keys.split(), row, strict=True)) for row in values]


RECIPES = {
    "dynamic_time_warping": (
        22588, 1, "temporal alignment", {"first": [0,0,1,3,2],"second": [0,1,1,2]},
        "Align the two sampled cycles by endpoint-constrained dynamic time warping. "
        "A path starts at (0,0), ends at both final samples, and takes steps (1,0), "
        "(0,1) or (1,1). The total cost sums absolute sample differences over all "
        "visited pairs, including the endpoints. Return one row with the minimum "
        "total cost as distance, without path-length normalization.",
        rows("distance", [[1]]),
    ),
    "haar_detail_energy": (
        22657,4,"resample_poly",{"signal": [1,3,2,0,0,2,1,3],"levels": 3},
        "Use an orthonormal one-dimensional decimated Haar transform. At each level "
        "apply pair sums and differences divided by sqrt(2), beginning at sample zero. "
        "Use the sum coefficients as the next level's input. Return one-based level, "
        "detail_energy (sum of squared differences after normalization), and "
        "approximation_energy (sum of squared normalized sums).",
        rows("level detail_energy approximation_energy", [[1,8.,20.],[2,2.,18.],[3,0.,18.]]),
    ),
    "hilbert_envelope": (
        22607, 1, "local maxima", {"signal": [3,1,-1,1]},
        "Treat the sampled signal as one period. Compute the discrete analytic signal "
        "by preserving DC, doubling strictly positive frequencies, suppressing negative "
        "frequencies, and preserving Nyquist unchanged if present. Use a DFT with "
        "negative exponent in the forward direction. Return zero-based index, "
        "quadrature (imaginary analytic signal) and envelope (complex magnitude).",
        rows("index quadrature envelope", [[0,0.,3.],[1,2.,math.sqrt(5)],[2,0.,1.],[3,-2.,math.sqrt(5)]]),
    ),
    "forward_backward_ema_periodic": (
        22657, 1, "resample", {"memory": .5,"signal": [1,0,0,0]},
        "Apply an exponentially weighted low-pass to this periodic sequence, first "
        "forward with y[n]=memory*y[n-1]+(1-memory)*x[n], then backward with the "
        "same recurrence run in reverse order. Each pass must itself be periodic "
        "and at steady state, with no zero startup padding. Return index (zero-based) "
        "and filtered value in the original ordering.",
        rows("index value", [[0,17/45],[1,2/9],[2,8/45],[3,2/9]]),
    ),
    "allan_two_sample_deviation": (
        22662, 23, "omega",
        {"rates": [1,3,0,2,4,4,0,2],"cluster_sizes": [1,2,4]},
        "Compute nonoverlapping Allan deviation of recorded angular-rate samples. "
        "For each cluster size take disjoint contiguous means starting at index zero, "
        "discard any trailing partial cluster, and take the square root of half "
        "the mean squared difference of consecutive cluster means. Return cluster_size "
        "and allan_deviation in input order.",
        rows("cluster_size allan_deviation", [[1,math.sqrt(41/14)],[2,math.sqrt(19/6)],[4,1/math.sqrt(2)]]),
    ),
    "area_work_hysteresis": (
        22619,11,"Work",{"loop": [[0,1],[2,5],[2,3],[0,0]]},
        "Compute the signed work of a force-displacement cycle and the magnitude "
        "of its dissipated energy. Each entry is [displacement, force]. Treat each "
        "leg as linear, joining the last sample to the first, and integrate force "
        "with respect to displacement. Return work and dissipated_energy.",
        rows("work dissipated_energy", [[3.,3.]]),
    ),
    "polar_deformation_stretch_2d": (
        155,5,"polar_decomposition",{"matrix": [-.5,-1,2,.5]},
        "Find the right polar decomposition F=R*U of the supplied two-dimensional "
        "deformation gradient F listed in row-major order. R is a proper rotation, "
        "and U is symmetric positive definite. Return the rotation angle angle_degrees "
        "in (-180,180] with counterclockwise positive and the stretch entries u_xx, "
        "u_xy, and u_yy.",
        rows("angle_degrees u_xx u_xy u_yy", [[90.,2.,.5,1.]]),
    ),
    "plane_stress_von_mises": (
        155,7,"strains_from_deformation",
        {"young": 120,"poisson": .2,"strains": [[.016,0,0],[0,0,.02],[.012,-.004,.008]]},
        "Under isotropic linear elasticity in plane stress, transform each "
        "[normal strain x, normal strain y, engineering shear strain xy] to "
        "in-plane stress. The supplied Young's modulus and Poisson ratio are "
        "constant. Return zero-based index, stress_x, stress_y, shear stress "
        "(key shear), and von_mises equivalent stress in input order.",
        rows("index stress_x stress_y shear von_mises",
             [[0,2.,.4,0.,math.sqrt(3.36)],[1,0.,0.,1.,math.sqrt(3)],[2,1.4,-.2,.4,math.sqrt(2.76)]]),
    ),
    "triangular_element_stiffness": (
        155,9,"strains_from_metric",
        {"vertices": [[0,0],[2,0],[0,1]],"young": 12,"poisson": 0,"thickness": 2,
         "matrix_indices": [[0,0],[0,1],[0,2],[0,4],[1,1],[1,5],[2,3],[3,4],[4,4],[5,5]]},
        "Assemble the single linear three-node triangular finite element in "
        "plane stress. Use uniform thickness and standard linearly interpolated "
        "displacements with engineering shear in the constitutive matrix. "
        "Order degrees of freedom x,y within each vertex in input order. Return "
        "row, column (zero-based) and stiffness at each requested matrix index.",
        rows("row column stiffness", [[0,0,18.],[0,1,6.],[0,2,-6.],[0,4,-12.],[1,1,27.],
              [1,5,-24.],[2,3,0.],[3,4,6.],[4,4,12.],[5,5,24.]]),
    ),
    "cantilever_piecewise_deflection": (
        22612,13,"The bar",{"load_position": 2,"load": 6,"rigidity": 2,"queries": [0,1,2,3,4]},
        "Compute small Euler-Bernoulli deflections of a uniform cantilever "
        "clamped at x=0 with one downward point load at load_position. The beam "
        "extends at least to the final query. rigidity is bending rigidity EI. "
        "Deflection is positive downward. Return x and deflection for all queries in order.",
        rows("x deflection", [[0,0.],[1,2.5],[2,8.],[3,14.],[4,20.]]),
    ),
    "linkage_inverse_kinematics": (
        22673,13,"two segments",
        {"lengths": [2,1],"targets": [[3,0],[2,1],[0,3],[4,0]]},
        "Solve inverse kinematics for a two-link planar arm rooted at the origin. "
        "Shoulder angle is the first link's counterclockwise angle from +x, elbow "
        "angle is the second link's angle relative to the first, and choose the "
        "branch with elbow in [0,180] degrees. Return point (zero-based index), "
        "reachable (boolean), shoulder_degrees, and elbow_degrees. Unreachable "
        "targets must return null angles.",
        rows("point reachable shoulder_degrees elbow_degrees", [[0,True,0.,0.],[1,True,0.,90.],
              [2,True,90.,0.],[3,False,None,None]]),
    ),
    "support_polygon_margin_rectangle": (
        22673,6,"standing",
        {"vertices": [[0,0],[4,0],[4,2],[0,2]],"projected_centers": [[2,1],[1,0],[5,1],[7,6],[.5,.5]]},
        "Given the four support polygon vertices of an axis-aligned rectangle, "
        "starting at lower left and going counterclockwise, evaluate each projected "
        "center of mass. Define stability margin as the minimum Euclidean distance "
        "to the rectangle boundary, positive inside, zero on the boundary, and "
        "negative outside. Return zero-based index and stability_margin.",
        rows("index stability_margin", [[0,1.],[1,0.],[2,-1.],[3,-5.],[4,.5]]),
    ),
    "stormer_verlet_harmonic": (
        22618,17,"k = 40",{"initial": [1,0],"stiffness": 4,"dt": .5,"steps": 3},
        "Integrate a unit-mass harmonic oscillator with the velocity Verlet "
        "scheme. initial lists position and velocity. At each step apply a "
        "half-step acceleration kick, a full position drift, then the second "
        "half-step kick from the updated position. Return one-based step, "
        "position and velocity after each step.",
        rows("step position velocity", [[1,.5,-1.5],[2,-.5,-1.5],[3,-1.,0.]]),
    ),
    "damped_vibration_log_decrement": (
        22618,38,"b = 10",
        {"measurements": [[math.exp(2*math.pi),1,2,2],[4,4,1,1]]},
        "For each underdamped vibration trial, [first peak amplitude, later peak "
        "amplitude, intervening number of periods, measured oscillation period] is "
        "given. Use the logarithmic decrement per period to recover damping_ratio "
        "and undamped natural_omega. Return trial (zero-based index) and the two estimates.",
        rows("trial damping_ratio natural_omega", [[0,1/math.sqrt(5),math.pi*math.sqrt(5)/2],[1,0.,math.tau]]),
    ),
    "scalar_kalman_filter": (
        8034,13,"output_equations",
        {"initial_mean":2,"initial_variance":4,"transition":.5,"observation":2,
         "process_variance":1,"measurement_variance":2,"observed":[4,0]},
        "Apply a scalar linear Kalman filter with constant transition and observation "
        "multipliers, zero offsets, and independent additive process and measurement "
        "noise of the given variances. Predict once before each measurement. Return "
        "zero-based step, innovation, posterior estimate, and posterior variance.",
        rows("step innovation estimate variance", [[0,2.,1.8,.4],[1,-1.8,9/32,11/32]]),
    ),
    "finite_horizon_lqr": (
        8034,11,"state_equations",
        {"transition":1,"actuation":1,"state_cost":1,"control_cost":1,"terminal_cost":0,"steps":4},
        "Solve the scalar finite-horizon linear quadratic regulator. Dynamics are "
        "x_next=transition*x+actuation*u. Each stage costs state_cost*x^2 + "
        "control_cost*u^2 and the terminal cost is terminal_cost times the final state squared. "
        "Return zero-based step, feedback gain (key feedback, for u=-feedback*x), and "
        "cost_curvature (coefficient of x^2 in the optimal remaining cost), in time order.",
        rows("step feedback cost_curvature", [[0,8/13,21/13],[1,.6,1.6],[2,.5,1.5],[3,0.,1.]]),
    ),
    "nodal_floating_source": (
        8045,0,"Circuit",
        {"conductance":[[1,0,2],[2,0,3],[1,2,1]],"current_injections":[5,1],"voltage_difference":2},
        "Solve the DC network comprising ground node 0 and non-ground nodes 1 and 2. "
        "Each conductance entry is [first node, second node, siemens]. Currents in "
        "current_injections flow into nodes 1 and 2 respectively from external "
        "independent sources. A floating ideal voltage source enforces V1-V2=voltage_difference. "
        "Return voltage_1, voltage_2 and its signed source_current flowing from node 1 to node 2.",
        rows("voltage_1 voltage_2 source_current", [[2.4,.4,-1.8]]),
    ),
    "delta_to_wye_resistance": (
        8027,1,"Circuit",{"delta":[3,6,9]},
        "Convert a passive three-terminal delta resistor network to an externally "
        "equivalent wye. Input delta gives the resistance between a-b, b-c and c-a, "
        "in that order. Return a, b, and c as the three radial equivalent resistances.",
        rows("a b c", [[1.5,1.,3.]]),
    ),
    "cubic_hurwitz_threshold": (
        8030,10,"poles()",{"coefficients":[[1,3,3,1],[1,1,1,1],[1,2,1,3],[1,-1,-3,1]]},
        "Each cubic denominator has coefficients [a,b,c,d] for a*s^3+b*s^2+c*s+d "
        "and positive leading coefficient. Apply the cubic Routh-Hurwitz stability test "
        "to determine whether all roots have strictly negative real part. Return "
        "index, hurwitz_margin (b*c-a*d), and stable (boolean).",
        rows("index hurwitz_margin stable", [[0,8,True],[1,0,False],[2,-1,False],[3,2,False]]),
    ),
    "rl_periodic_switching": (
        8041, 2, "cct.L.V",
        {"dc_currents":[2,8],"low_duration":math.log(2),"high_duration":math.log(4),"tau":1},
        "An RL current periodically approaches a low and a high DC target, "
        "alternating with the given durations and one shared exponential time constant. "
        "Solve for the periodic steady state. Return low_current at the end of "
        "the low phase, high_current at the end of the high phase, and their "
        "difference as ripple.",
        rows("low_current high_current ripple", [[32/7,50/7,18/7]]),
    ),
    "ac_shunt_compensation": (
        8044,3,"omega",{"rms_voltage":100,"real_power":400,"inductive_vars":300,"frequency":50},
        "Find the ideal shunt capacitance that compensates an inductive AC "
        "load to unity power factor at the stated frequency and fixed RMS voltage. "
        "Return capacitance in farads, before_current (source RMS current prior to "
        "compensation), and after_current (source RMS current afterward).",
        rows("capacitance before_current after_current", [[3/(10000*math.pi),5.,4.]]),
    ),
    "deterministic_halton_design": (
        21935,2,"random",{"bases":[2,3],"indices":[1,2,3,8,10]},
        "Generate the corresponding points of a two-dimensional Halton sequence. "
        "For each positive index, reverse its base digits about the radix point "
        "to produce a coordinate in [0,1); use the first base for x and the "
        "second for y. Return index, x, and y in input order.",
        rows("index x y", [[1,.5,1/3],[2,.25,2/3],[3,.75,1/9],[8,1/16,8/9],[10,5/16,10/27]]),
    ),
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    output = parser.parse_args().output.resolve()
    if ROOT not in output.parents or output.exists():
        parser.error("Use a new directory inside the project")
    validate_models(output, "mechanics_extensions_reference.py", RECIPES)


if __name__ == "__main__":
    main()
