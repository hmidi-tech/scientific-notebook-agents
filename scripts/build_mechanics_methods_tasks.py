"""Validate mechanics and numerical tasks against analytic control values."""

import argparse
import math
from pathlib import Path

from scripts.build_distinct_mechanics_tasks import validate_models
from scripts.build_zenodo_task_handoff import ROOT


def rows(keys, values):
    return [dict(zip(keys.split(), row, strict=True)) for row in values]


ROOT_THREE = math.sqrt(3)
ROOT_TWO = math.sqrt(2)

RECIPES = {
    "wrench_center_axis": (
        22612, 4, "resultant force",
        {"point_forces": [[[0,1,0],[2,0,0]], [[1,0,0],[0,2,0]]], "couple": [2,0,4]},
        "Reduce the supplied three-dimensional forces to a wrench. Each point_forces "
        "entry is [position, force] about the origin, and couple is an applied free "
        "moment. Report the point on the wrench's central axis closest to the origin "
        "as axis_x, axis_y, axis_z, and its signed pitch (moment along the resultant "
        "force divided by the resultant force magnitude).",
        rows("axis_x axis_y axis_z pitch", [[1.,-1.,-.5,.5]]),
    ),
    "beam_shear_moment": (
        22673, 13, "two joints",
        {"length": 8, "loads": [[2,6],[6,10]], "queries": [0,2,4,6,8]},
        "Analyze a massless simply supported beam with supports at x=0 and x=length. "
        "Each [position, magnitude] is a downward point load. Return x, shear and "
        "bending moment (key moment) at each query in order. Compute shear immediately "
        "to the right of coincident applied loads and to the left of the right support. "
        "Positive upward support force contributes positive shear and sagging moment.",
        rows("x shear moment", [[0,7.,0.],[2,1.,14.],[4,1.,16.],[6,-9.,18.],[8,-9.,0.]]),
    ),
    "rigid_body_angular_impulse": (
        22619, 14, "Torque",
        {"impulse": [0,4,2], "offset": [1,2,3], "mass": 2, "inertia": [2,3,4],
         "velocity": [-1,0,3], "angular_velocity": [4,1,0]},
        "A rigid body receives a short impulse applied at offset from its center of mass. "
        "The listed inertia values are principal moments in the same axes as all vectors. "
        "Treat the orientation and application offset as constant over the impulse. Compute "
        "the immediately updated center-of-mass velocity vx, vy, vz and angular velocity "
        "wx, wy, wz.",
        rows("vx vy vz wx wy wz", [[-1.,2.,4.,0.,1/3,1.]]),
    ),
    "contact_friction_regime": (
        22619, 10, "friction",
        {"mass": 2, "weight": 20, "slope_degrees": 30, "static_coefficient": .5,
         "kinetic_coefficient": .2, "upslope_forces": [0,8,10,20]},
        "For each applied upslope force, compute an initially stationary block's Coulomb "
        "friction regime on the incline. Static friction balances the tangential force "
        "up to and including the available static limit. Outside that limit use the "
        "kinetic coefficient and oppose impending motion. Report push, sliding (boolean), "
        "friction, and acceleration, with upslope positive.",
        rows("push sliding friction acceleration", [[0,True,2*ROOT_THREE,ROOT_THREE-5],
              [8,False,2.,0.],[10,False,0.,0.],[20,True,-2*ROOT_THREE,5-ROOT_THREE]]),
    ),
    "bounded_muscle_recruitment": (
        22642, 45, "SLSQP",
        {"capacities": [10,10,10], "moment_arms": [.3,.2,.1], "torque": 5},
        "Find the minimum sum of squared activations generating the given elbow torque. "
        "Force equals activation times capacity, contributions to torque are force times "
        "moment arm, and each activation is bounded between zero and one inclusive. Return "
        "actuator index (starting at zero), activation, and force in input order.",
        rows("actuator activation force", [[0,1.,10.],[1,.8,8.],[2,.4,4.]]),
    ),
    "armijo_backtracking": (
        22642, 16, "Gradient_descent",
        {"initial_points": [0,1,2,-1], "initial_step": 1, "shrink_factor": .5, "sufficient_decrease": .5},
        "Take one steepest-descent step on f(x)=x^4/4+x^2/2 using Armijo backtracking. "
        "Starting from initial_step, accept alpha if f(x-alpha*g) <= f(x)-c*alpha*g^2, "
        "where g=f'(x) and c=sufficient_decrease. Otherwise multiply alpha by shrink_factor "
        "until accepted. Return initial, reductions, step (accepted alpha), and next_point "
        "for each input point in order.",
        rows("initial reductions step next_point", [[0,0,1.,0.],[1,2,.25,.5],
              [2,4,1/16,11/8],[-1,2,.25,-.5]]),
    ),
    "conjugate_gradient_iteration": (
        22642, 18, "method='CG'",
        {"matrix": [[4,1],[1,3]], "rhs": [1,2], "initial": [0,0], "iterations": 2},
        "Apply the standard unpreconditioned conjugate-gradient method to the symmetric "
        "positive-definite linear system. Use r=b-Ax and first search direction r. "
        "Return one-based iteration, x and y (iterate coefficients), and residual_norm "
        "(Euclidean norm of the post-update residual) after each update.",
        rows("iteration x y residual_norm", [[1,.25,.5,math.sqrt(5)/4],[2,1/11,7/11,0.]]),
    ),
    "rotation_log_body_rate": (
        22662, 10, "angular velocity",
        {"orientations": [[[1,0,0],[0,1,0],[0,0,1]], [[0,-1,0],[1,0,0],[0,0,1]],
                          [[0,0,1],[1,0,0],[0,1,0]], [[0,0,1],[1,0,0],[0,1,0]]], "dt": 2},
        "These orientation matrices map body-coordinate vectors to world coordinates. For each "
        "consecutive pair find the constant angular velocity, expressed in the first body's "
        "axes, that produces the shortest relative rotation over dt. All rotation angles are "
        "strictly below pi. Return zero-based interval, wx, wy, wz in radians per unit time.",
        rows("interval wx wy wz", [[0,0.,0.,math.pi/4],[1,math.pi/4,0.,0.],[2,0.,0.,0.]]),
    ),
    "radial_lens_undistortion": (
        22676, 1, "calibration",
        {"coefficient": .5, "distorted": [[0,0],[1.5,0],[0,.5625],[-.9,1.2]]},
        "Find undistorted normalized camera points from measured radial distortion. "
        "The forward model multiplies both coordinates by 1+k*r^2, where r is the "
        "undistorted radius and k is coefficient. k is nonnegative. Return point "
        "(zero-based index), x, and y, retaining input order.",
        rows("point x y", [[0,0.,0.],[1,1.,0.],[2,0.,.5],[3,-.6,.8]]),
    ),
    "rigid_body_gyroscopic_torque": (
        22615, 45, "np.cross",
        {"omega": [1,2,3], "alpha": [1,-1,2], "inertia": [2,3,5]},
        "Compute net applied torque about a rigid body's center of mass using Euler's rotational "
        "equations. The diagonal inertia, angular velocity, and angular acceleration are given "
        "in body principal axes. Include both angular-acceleration and gyroscopic contributions. "
        "Return tx, ty, tz in the same axes.",
        rows("tx ty tz", [[14.,-12.,12.]]),
    ),
    "frenet_torsion": (
        22650, 33, "sym.diff",
        {"derivatives": [[[0,3,4],[-3,0,0],[0,-3,0]],
                         [[0,3,-4],[-3,0,0],[0,-3,0]],
                         [[0,3,0],[-3,0,0],[0,-3,0]]]},
        "Each entry supplies the first, second and third parameter derivatives of a spatial "
        "curve. Compute signed Frenet torsion in a right-handed frame, using "
        "det(r',r'',r''') divided by the squared norm of r' cross r''. "
        "Return point (zero-based index) and torsion in input order.",
        rows("point torsion", [[0,4/25],[1,-4/25],[2,0.]]),
    ),
    "force_platform_jump_impulse": (
        22663, 24, "impulse",
        {"mass": 10,"gravity": 10,"times": [0,.2,.5,1],"forces": [80,100,160,180]},
        "The jumper starts at rest. The force samples are vertical ground reactions "
        "through the last contact instant, and sample times are seconds. Subtract body "
        "weight, integrate net force by the trapezoid rule across the given uneven time "
        "intervals, then determine takeoff speed and gravity-only height gained after "
        "takeoff. Return net_impulse, takeoff_velocity, and height_gain.",
        rows("net_impulse takeoff_velocity height_gain", [[42.,4.2,.882]]),
    ),
    "collision_restitution": (
        22619, 16, "conservation of linear momentum",
        {"masses": [2,3],"velocities": [4,-1],"restitution": .5},
        "Mass A catches mass B in an isolated one-dimensional collision, with the "
        "signed initial velocities given. Conserve momentum and impose the given "
        "coefficient of restitution as separation speed divided by approach speed. "
        "Return signed final velocity_a and velocity_b and the kinetic energy lost as energy_lost.",
        rows("velocity_a velocity_b energy_lost", [[-.5,2.,11.25]]),
    ),
    "polyphase_resampling": (
        22657, 4, "resample_poly",
        {"signal": [2,-1,3,4], "taps": [.25,.5,1,.5,.25],"up": 2,"down": 3,"outputs": 5},
        "Upsample the signal by inserting up-1 zeros between samples, apply the causal "
        "FIR taps (first tap at delay zero), and retain filtered indices 0, down, 2*down, "
        "and so forth. Use zero extension outside the original signal and do not additionally "
        "rescale amplitudes. Return index (zero-based low-rate output index) and value.",
        rows("index value", [[0,.5],[1,.5],[2,3.75],[3,2.],[4,0.]]),
    ),
    "peak_topographic_prominence": (
        22607, 1, "local maxima",
        {"signal": [0,4,2,3,1,6,2,5,4]},
        "Find strict interior local maxima in the sampled signal. Starting at each peak, "
        "walk each side until the signal is strictly above that peak or the boundary ends. "
        "Determine the lowest visited height per side, excluding the higher stopping "
        "sample. Subtract the larger side minimum from the peak height. Report zero-based "
        "peak index and prominence, sorted by index.",
        rows("peak prominence", [[1,3],[3,1],[5,4],[7,1]]),
    ),
    "weighted_discrete_gram_schmidt": (
        22597, 64, "QR", {"weights": [1,2,1],"columns": [[1,1,1],[-1,0,1],[1,0,1]]},
        "Orthonormalize the supplied columns by Gram-Schmidt in input order, with "
        "inner product given by the positive sample weights times paired products, "
        "summed over samples. Normalize each residual by its positive weighted norm. "
        "Return zero-based basis index, sample index, and value in basis-major order.",
        rows("basis sample value", [[0,0,.5],[0,1,.5],[0,2,.5],[1,0,-1/ROOT_TWO],
              [1,1,0.],[1,2,1/ROOT_TWO],[2,0,.5],[2,1,-.5],[2,2,.5]]),
    ),
    "barycentric_interpolation": (
        22588, 9, "interpolation",
        {"nodes": [-2,0,1,3],"values": [-17,-1,1,23],"queries": [-1,.5,0,2]},
        "Evaluate the unique polynomial of degree at most three interpolating the "
        "four supplied node-value pairs. Use barycentric Lagrange interpolation or an "
        "equivalent polynomial formulation. Return x and fitted value (key value) "
        "at each supplied query in order, including exact node hits.",
        rows("x value", [[-1,-5.],[.5,-.125],[0,-1.],[2,7.]]),
    ),
    "characteristic_yee_dispersion": (
        1712, 8, "fdtd.Grid",
        {"cells_per_wavelength": [4,8,16],"speed": 1.2,"courant": .5},
        "Analyze the one-dimensional source-free Yee lattice. For each resolution n "
        "(cells per wavelength), use the positive-frequency branch of "
        "sin(omega*dt/2)=courant*sin(k*dx/2), with wave speed speed=courant*dx/dt. "
        "Compute the phase speed omega/k and group speed d(omega)/dk. Report "
        "cells_per_wavelength, phase_speed, and group_speed.",
        rows("cells_per_wavelength phase_speed group_speed", [
            [n, 2.4*math.atan(math.tan(math.pi/n)/math.sqrt(4+3*math.tan(math.pi/n)**2))/(math.pi/n),
             2.4/math.sqrt(4+3*math.tan(math.pi/n)**2)] for n in (4,8,16)
        ]),
    ),
    "discrete_poisson_jacobi": (
        1714, 4, "fdtd.Grid",
        {"initial": [[0,4,8,0],[0,0,0,0],[0,0,0,0],[0,12,16,0]],
         "source": [[1,0],[0,1]],"spacing": 2,"sweeps": 2},
        "Use two synchronous Jacobi updates for the five-point discretization of "
        "negative Laplacian of potential equals source. Keep the boundary fixed "
        "and initialize the grid with initial. The interior source table and grid "
        "have matching row-major ordering. Return interior row, column (zero-based "
        "indices into the full grid) and potential in row-major order.",
        rows("row column potential", [[1,1,3.25],[1,2,3.75],[2,1,4.75],[2,2,6.25]]),
    ),
    "complex_permittivity_attenuation": (
        1711, 6, "permittivity",
        {"relative_permittivity": [[3,4],[5,12],[4,0]],"thickness": .1,"vacuum_wavelength": .4},
        "Compute the complex refractive index of a nonmagnetic material from its "
        "relative permittivity [real, imaginary]. Use the principal square root and "
        "field convention exp(i*(k*z-omega*t)). Return sample index, index_real, index_imag, "
        "and surviving power_fraction after the supplied thickness, with interface "
        "reflection excluded by assuming matched interfaces.",
        rows("sample index_real index_imag power_fraction",
             [[0,2.,1.,math.exp(-math.pi)],[1,3.,2.,math.exp(-2*math.pi)],[2,2.,0.,1.]]),
    ),
    "antithetic_mc_integral": (
        21935, 2, "random",
        {"degree": 2,"uniforms": [0,.25,.5,.75]},
        "Estimate the integral of x raised to degree over [0,1] by averaging antithetic "
        "pair means from independent simulated uniforms u and their partners 1-u. "
        "Treat each pair mean as one observation for the standard error, computed from "
        "the sample variance. Return integral and standard_error.",
        rows("integral standard_error", [[11/32,ROOT_THREE/32]]),
    ),
    "smolyak_sparse_grid": (
        21926, 6, "NumInt",
        {"terms": [[0,0,2],[2,0,3],[0,2,6],[2,2,7],[1,0,2]]},
        "Integrate the supplied bivariate polynomial approximately over [-1,1]^2 with "
        "the sparse combination Q1 x Q2 + Q2 x Q1 - Q1 x Q1. Q1 and Q2 are "
        "the one- and two-point Gauss-Legendre rules, respectively. Each term is "
        "[x exponent, y exponent, coefficient]. Return one row with integral.",
        rows("integral", [[20.]]),
    ),
    "newmark_implicit_step": (
        22628, 18, "odeint",
        {"mass": 1,"stiffness": 4,"damping": 0,"dt": 1,"position": 1,"velocity": 0,
         "acceleration": -4,"end_forces": [0,2,-2]},
        "Advance a damped linear oscillator using the Newmark average-acceleration "
        "method with beta=1/4 and gamma=1/2. At each step enforce m*a+c*v+k*x "
        "equal to the supplied end force. Start at the given position, velocity and "
        "acceleration. Return one-based step, position, velocity, and acceleration "
        "after each force update.",
        rows("step position velocity acceleration", [[1,0.,-2.,0.],[2,-.75,.5,5.],[3,.25,1.5,-3.]]),
    ),
    "rigid_motion_instant_center": (
        22652, 17, "omega",
        {"snapshots": [[1,3,4,2,2],[-1,4,-3,3,-1],[0,0,1,-2,.5]]},
        "Each planar rigid body snapshot contains x and y of a material point, its "
        "world velocity vx and vy, and the body's signed nonzero angular velocity "
        "about the out-of-plane axis. Compute the point of instantaneous zero velocity. "
        "Return zero-based index, x and y in the world frame.",
        rows("index x y", [[0,0.,5.],[1,2.,7.],[2,4.,2.]]),
    ),
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    output = parser.parse_args().output.resolve()
    if ROOT not in output.parents or output.exists():
        parser.error("Use a new directory inside the project")
    validate_models(output, "mechanics_methods_reference.py", RECIPES)


if __name__ == "__main__":
    main()
