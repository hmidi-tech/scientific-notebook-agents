"""Source-grounded cases: FDTD dielectric cylinder (1714) and change-point detection (4867)."""
from math import asin, cos, degrees, exp, fsum, log, pi, radians, sin, sqrt

CASES = {}
INPUTS = {
    "signal": """t,x1,x2,x3
0,-0.358,1.716,-1.317
1,-0.441,-0.302,-1.299
2,1.557,1.594,0.452
3,0.348,1.553,-0.741
4,-2.332,2.197,-0.291
5,0.698,-1.368,-3.441
6,-1.245,0.345,-0.572
7,-0.064,1.729,-1.899
8,0.432,1.552,-1.926
9,2.405,1.779,0.676
10,-0.868,-0.035,-1.482
11,3.851,-0.115,1.348
12,3.374,-2.340,0.271
13,5.709,-2.131,1.343
14,4.597,-3.086,1.068
15,5.829,-3.820,0.550
16,3.851,-2.144,1.696
17,3.913,-3.051,2.159
18,4.937,0.324,3.017
19,4.507,-0.833,-0.819
20,4.862,-1.856,0.366
21,2.229,-2.355,0.256
22,5.804,-3.845,-1.041
23,4.335,1.021,1.810
24,1.340,-4.526,1.500
25,-0.031,1.432,3.368
26,2.543,3.220,2.344
27,1.608,5.232,2.867
28,1.726,3.767,-0.196
29,2.794,4.337,2.741
30,-1.763,2.113,3.179
31,-1.536,2.742,3.427
32,-0.836,5.254,2.773
33,0.790,3.455,2.910
34,1.169,4.604,1.074
35,0.419,4.458,2.038
36,-0.233,4.325,4.052
37,4.377,0.068,-2.189
38,4.791,1.583,-0.033
39,3.562,3.765,-3.776
40,3.898,2.884,-0.420
41,6.203,2.483,-1.801
42,5.213,2.805,-2.247
43,5.388,2.802,-1.999
44,6.070,2.792,0.815
45,5.455,1.401,-2.522
46,4.982,3.293,-2.471
47,5.540,4.572,-5.591
48,0.427,-1.659,1.558
49,2.334,-2.604,1.917
50,2.395,-2.731,4.402
51,2.497,-2.776,0.861
52,1.684,-2.088,-2.819
53,1.318,-0.588,-0.636
54,1.907,-0.665,2.199
55,4.087,-4.382,0.505
56,1.523,-1.127,2.529
57,-1.756,-0.476,-1.027
58,2.956,-4.089,1.246
59,3.673,-2.209,1.268
""",
    "cylinder_cells": """cell_id,i,j
1,0,49
2,0,45
3,3,32
4,7,24
5,14,14
6,24,7
7,32,3
8,49,0
9,85,15
10,96,68
11,79,89
12,50,50
13,2,2
""",
    "dispersion_cases": """case_id,refractive_index,cells_per_vacuum_wavelength,angle_deg,courant_number
1,1.0,15.5,0,0.7
2,1.0,15.5,22.5,0.7
3,1.0,15.5,45,0.7
4,1.7,15.5,0,0.7
5,1.7,15.5,22.5,0.7
6,1.7,15.5,45,0.7
7,1.7,31,0,0.7
8,1.7,31,45,0.7
9,1.0,10,30,0.5
""",
    "pml_profiles": """profile_id,thickness_cells,grid_spacing_m,grading_order,target_normal_reflection,angle_deg
1,10,1e-7,3,0.0001,0
2,10,1e-7,3,0.0001,45
3,10,1e-7,3,0.0001,75
4,10,1e-7,2,0.001,30
5,10,1e-7,4,0.001,60
6,6,1e-7,3,0.0001,45
7,16,1e-7,3,1e-05,60
8,8,1e-7,1,0.01,20
""",
    "lens_rays": """ray_id,height_um
1,0.25
2,0.75
3,1.5
4,2.25
5,3.0
6,3.5
7,4.0
8,4.5
9,4.9
""",
}


def _case(name, inp, notebook, cell, why, question):
    CASES[name] = {"data": "synthetic", "input": inp, "notebook": notebook, "cell": cell,
                   "why": why, "question": question}


_SIG = ("The data are a three-dimensional piecewise-constant signal with Gaussian noise: columns t "
        "(0..n-1, in order) and x1,x2,x3. A segment [a,b) contains the samples with a<=t<b. ")
_L2 = ("The L2 cost c(a,b) is the sum over the segment and the three dimensions of the squared "
       "deviation from that segment's per-dimension mean. ")

_case("binary_segmentation_l2_changepoints", "signal", "4867", 4,
      "Greedy top-down recursive splitting, unlike exact dynamic programming.",
      _SIG + _L2 + "Run binary segmentation: start with the single segment [0,n). At each of exactly 4 "
      "steps consider every current segment [a,b) and every split s with a+2<=s<=b-2, take the split with "
      "the largest gain c(a,b)-c(a,s)-c(s,b) (ties: smallest s), and split that segment. Output one row "
      "per step in step order with keys step (integer, from 1), breakpoint (integer s), gain (number), "
      "total_cost (number, sum of segment costs after the split).")

_case("bottom_up_merging_segmentation", "signal", "4867", 4,
      "Agglomerative bottom-up merging of adjacent segments by smallest cost increase.",
      _SIG + _L2 + "Run bottom-up segmentation: start from consecutive segments of length 2, [0,2), [2,4), "
      "... (n is even). Repeatedly merge the adjacent pair [a,m),[m,b) with the smallest increase "
      "c(a,b)-c(a,m)-c(m,b) (ties: smallest m) until exactly 5 segments remain. Output one row per final "
      "segment in time order with keys start (integer a), end (integer b), cost (number), mean_x1, mean_x2, "
      "mean_x3 (numbers).")

_case("sliding_window_discrepancy_peaks", "signal", "4867", 4,
      "Local two-window discrepancy curve with non-maximum suppression.",
      _SIG + _L2 + "Run window-based change-point detection with half-width w=8: for each integer s with "
      "w<=s<=n-w compute d(s)=c(s-w,s+w)-c(s-w,s)-c(s,s+w). Select exactly 4 change points greedily: take "
      "the s with the largest d (ties: smallest s), discard every candidate u with |u-s|<w, and repeat. "
      "Output one row per selected point sorted by increasing s with keys breakpoint (integer), "
      "discrepancy (number d(s)), selection_rank (integer, 1 = selected first).")

_case("bayesian_online_changepoint_run_length", "signal", "4867", 4,
      "Adams-MacKay sequential posterior over the run length since the last change.",
      _SIG + "Apply Adams-MacKay Bayesian online change-point detection. Within a run each dimension is "
      "independent N(mu,4) with prior mu~N(0,9); the hazard is constant h=1/15. The run length r is the "
      "number of previous samples in the current run. Initially P(r=0)=1 before the first sample. For each "
      "sample x_t: for every r, the predictive density p_r is the product over dimensions of the normal "
      "density with mean m=v*S/4 and variance 4+v, where v=1/(1/9+r/4) and S is the sum of that dimension "
      "over the r previous samples of the run. The unnormalised new posterior is Q(r+1)=P(r)p_r(1-h) and "
      "Q(0)=sum over r of P(r)p_r h; normalise Q to give the next P. A growth to r+1 means the run now "
      "includes x_t; Q(0) means the next run starts empty (so x_t belongs to the finished run). After "
      "processing samples t=5,11,17,23,29,35,41,47,53,59 output one row each, in that order, with keys t "
      "(integer), map_run_length (integer, ties: smallest r), expected_run_length (number), "
      "map_probability (number).")

_case("subpixel_permittivity_smoothing_cylinder", "cylinder_cells", "1714", 2,
      "Volume-fraction interface averaging versus staircased material assignment on a Yee grid.",
      "A dielectric cylinder of refractive index 1.7 in vacuum (permittivity 1) is rasterised on a square "
      "grid. In units of cells the circle has centre (50,50) and radius 49.7; the input lists cells "
      "(cell_id,i,j), each covering [i,i+1] x [j,j+1]. For each cell estimate the fill fraction f from "
      "16x16 sub-samples at (i+(p+0.5)/16, j+(q+0.5)/16), p,q=0..15, counting points whose squared distance "
      "to the centre is strictly less than 49.7^2. Compute the staircased permittivity (1.7^2 if the cell "
      "centre (i+0.5,j+0.5) is strictly inside, else 1), the arithmetic average eps_par=f*1.7^2+(1-f) "
      "(field tangential to the interface) and the harmonic average eps_perp=1/(f/1.7^2+(1-f)) (field "
      "normal). Output one row per cell in cell_id order with keys cell_id (integer), fill_fraction, "
      "staircase_permittivity, eps_parallel, eps_perpendicular (numbers).")

_case("yee_grid_numerical_dispersion_anisotropy", "dispersion_cases", "1714", 1,
      "Solves the discrete 2D Yee dispersion relation for direction-dependent phase velocity error.",
      "For the 2D Yee FDTD scheme with square cells (spacing 1, vacuum light speed 1, time step S = "
      "courant_number) in a medium of refractive index n, a plane wave of angular frequency w=2*pi/N (N = "
      "cells per vacuum wavelength) travelling at angle_deg from the x axis has numerical wavenumber k "
      "solving (n*sin(w*S/2)/S)^2 = sin^2(k*cos(a)/2) + sin^2(k*sin(a)/2). Find the smallest positive root "
      "to full double precision. Output one row per input row in case_id order with keys case_id "
      "(integer), numerical_wavenumber (k, radians per cell), phase_velocity_ratio (numerical over exact "
      "phase velocity, = n*w/k), phase_error_deg_per_vacuum_wavelength ((k-n*w)*N expressed in degrees).")

_case("graded_pml_reflection_design", "pml_profiles", "1714", 1,
      "Polynomial-graded perfectly matched layer conductivity design and its sampled reflection.",
      "Design polynomially graded perfectly matched layers in vacuum. With eta=376.730313668 ohm, "
      "thickness L = thickness_cells*grid_spacing_m, grading order m and target normal-incidence "
      "reflection R0, the profile is sigma(x)=sigma_max*(x/L)^m, 0<=x<=L, with "
      "sigma_max=-(m+1)*ln(R0)/(2*eta*L). The continuous reflection at angle theta is "
      "R(theta)=exp(-2*eta*cos(theta)*integral_0^L sigma dx). The sampled reflection replaces the integral "
      "by grid_spacing_m times the sum of sigma at the cell midpoints x=(i+0.5)*grid_spacing_m, "
      "i=0..thickness_cells-1. Output one row per profile in profile_id order with keys profile_id "
      "(integer), sigma_max (number, S/m), reflection_continuous, reflection_sampled (numbers, both at "
      "angle_deg).")

_case("exact_ray_trace_cylindrical_lens_aberration", "lens_rays", "1714", 2,
      "Exact Snell-law tracing through a circular dielectric cross-section, quantifying aberration.",
      "A circular dielectric cylinder of radius 5 um and refractive index 1.7, centred at the origin in "
      "vacuum, is lit by rays travelling in +x at height y = height_um. Trace each ray exactly with "
      "Snell's law through both surfaces (no internal reflections). Output one row per ray in ray_id order "
      "with keys ray_id (integer), deviation_deg (total downward deflection, degrees), axis_crossing_um (x "
      "where the exit ray crosses y=0), longitudinal_aberration_um (axis_crossing_um minus the paraxial "
      "focal distance from the centre, n*R/(2*(n-1))).")


def _cost(x, a, b):
    out = []
    for d in range(3):
        v = [r[d] for r in x[a:b]]
        m = fsum(v) / len(v)
        out.append(fsum((u - m) ** 2 for u in v))
    return fsum(out)


def reference(method, rows):
    out = []
    if method in ("binary_segmentation_l2_changepoints", "bottom_up_merging_segmentation",
                  "sliding_window_discrepancy_peaks", "bayesian_online_changepoint_run_length"):
        x = [[float(r[k]) for k in ("x1", "x2", "x3")] for r in rows]
        n = len(x)

        def gain(a, s, b):
            return _cost(x, a, b) - _cost(x, a, s) - _cost(x, s, b)

        if method.startswith("binary"):
            b = [0, n]
            for step in range(1, 5):
                g, s = max(((gain(a, s, e), s) for a, e in zip(b, b[1:]) for s in range(a + 2, e - 1)),
                           key=lambda z: (z[0], -z[1]))
                b = sorted(b + [s])
                out.append({"step": step, "breakpoint": s, "gain": g,
                            "total_cost": fsum(_cost(x, a, e) for a, e in zip(b, b[1:]))})
        elif method.startswith("bottom"):
            b = list(range(0, n + 1, 2))
            while len(b) > 6:
                k = min(range(1, len(b) - 1), key=lambda i: (gain(b[i - 1], b[i], b[i + 1]), b[i]))
                del b[k]
            for a, e in zip(b, b[1:]):
                row = {"start": a, "end": e, "cost": _cost(x, a, e)}
                for d in range(3):
                    row[f"mean_x{d + 1}"] = fsum(r[d] for r in x[a:e]) / (e - a)
                out.append(row)
        elif method.startswith("sliding"):
            d = {s: gain(s - 8, s, s + 8) for s in range(8, n - 7)}
            for rank in range(1, 5):
                s = max(d, key=lambda u: (d[u], -u))
                out.append({"breakpoint": s, "discrepancy": d[s], "selection_rank": rank})
                d = {u: v for u, v in d.items() if abs(u - s) >= 8}
            out.sort(key=lambda r: r["breakpoint"])
        else:
            p = [1.0]
            for t in range(n):
                q = [0.0] * (len(p) + 1)
                reset = []
                for r, pr in enumerate(p):
                    v = 1 / (1 / 9 + r / 4)
                    dens = 1.0
                    for d in range(3):
                        m = v * fsum(y[d] for y in x[t - r:t]) / 4
                        dens *= exp(-(x[t][d] - m) ** 2 / (2 * (4 + v))) / sqrt(2 * pi * (4 + v))
                    q[r + 1] = pr * dens * (14 / 15)
                    reset.append(pr * dens / 15)
                q[0] = fsum(reset)
                z = fsum(q)
                p = [v / z for v in q]
                if t % 6 == 5:
                    k = max(range(len(p)), key=lambda r: (p[r], -r))
                    out.append({"t": t, "map_run_length": k,
                                "expected_run_length": fsum(r * v for r, v in enumerate(p)),
                                "map_probability": p[k]})
    elif method == "subpixel_permittivity_smoothing_cylinder":
        e = 1.7 ** 2

        def inside(a, b):
            return (a - 50) ** 2 + (b - 50) ** 2 < 49.7 ** 2

        for r in rows:
            i, j = int(r["i"]), int(r["j"])
            f = sum(inside(i + (p + .5) / 16, j + (q + .5) / 16)
                    for p in range(16) for q in range(16)) / 256
            out.append({"cell_id": int(r["cell_id"]), "fill_fraction": f,
                        "staircase_permittivity": e if inside(i + .5, j + .5) else 1.0,
                        "eps_parallel": f * e + 1 - f, "eps_perpendicular": 1 / (f / e + 1 - f)})
    elif method == "yee_grid_numerical_dispersion_anisotropy":
        for r in rows:
            n, big, a, s = (float(r["refractive_index"]), float(r["cells_per_vacuum_wavelength"]),
                            radians(float(r["angle_deg"])), float(r["courant_number"]))
            w = 2 * pi / big
            target = (n * sin(w * s / 2) / s) ** 2
            lo, hi = 0.0, pi
            for _ in range(100):
                k = (lo + hi) / 2
                if sin(k * cos(a) / 2) ** 2 + sin(k * sin(a) / 2) ** 2 < target:
                    lo = k
                else:
                    hi = k
            out.append({"case_id": int(r["case_id"]), "numerical_wavenumber": k,
                        "phase_velocity_ratio": n * w / k,
                        "phase_error_deg_per_vacuum_wavelength": degrees((k - n * w) * big)})
    elif method == "graded_pml_reflection_design":
        for r in rows:
            cells, dx, m = int(r["thickness_cells"]), float(r["grid_spacing_m"]), float(r["grading_order"])
            length = cells * dx
            smax = -(m + 1) * log(float(r["target_normal_reflection"])) / (2 * 376.730313668 * length)
            factor = -2 * 376.730313668 * cos(radians(float(r["angle_deg"])))
            total = dx * fsum(smax * ((i + .5) / cells) ** m for i in range(cells))
            out.append({"profile_id": int(r["profile_id"]), "sigma_max": smax,
                        "reflection_continuous": exp(factor * smax * length / (m + 1)),
                        "reflection_sampled": exp(factor * total)})
    else:
        for r in rows:
            h = float(r["height_um"])
            i = asin(h / 5)
            t = asin(sin(i) / 1.7)
            dev = 2 * (i - t)
            xc = h / sin(dev)
            out.append({"ray_id": int(r["ray_id"]), "deviation_deg": degrees(dev),
                        "axis_crossing_um": xc, "longitudinal_aberration_um": xc - 1.7 * 5 / 1.4})
    return out
