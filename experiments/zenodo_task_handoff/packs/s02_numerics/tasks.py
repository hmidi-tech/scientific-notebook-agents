"""Numerical analysis and scientific computing cases on synthetic inputs."""
from math import atan, cos, cosh, exp, fsum, log, pi, sin, sinh, sqrt, lgamma

CASES = {}
INPUTS = {}


def _case(name, nb, cell, csv_text, question, why):
    INPUTS[name] = csv_text
    CASES[name] = {"data": "synthetic", "input": name, "notebook": nb, "cell": cell,
                   "question": question, "why": why}


def _csv(header, rows):
    return header + "\n" + "".join(",".join(str(v) for v in r) + "\n" for r in rows)


def _solve(a, b):
    n = len(b)
    m = [list(r) + [v] for r, v in zip(a, b)]
    for i in range(n):
        p = max(range(i, n), key=lambda k: abs(m[k][i]))
        m[i], m[p] = m[p], m[i]
        for k in range(i + 1, n):
            f = m[k][i] / m[i][i]
            m[k] = [u - f * v for u, v in zip(m[k], m[i])]
    x = [0.0] * n
    for i in range(n - 1, -1, -1):
        x[i] = (m[i][n] - fsum(m[i][j] * x[j] for j in range(i + 1, n))) / m[i][i]
    return x


def _dot(u, v):
    return fsum(a * b for a, b in zip(u, v))


_case("romberg_richardson_integration", "21573", 5,
      _csv("index,x,f", [(i, i / 16, round(exp(-(i / 16) ** 2) + 0.3 * sin(3 * i / 16), 10)) for i in range(33)]),
      "The rows tabulate f at 33 equally spaced points (ordered by index). Perform Romberg integration over the full interval: "
      "for level k=0..5, T[k][0] is the composite trapezoidal rule using 2^k equal subintervals (every 2^(5-k)-th point), and "
      "T[k][j]=T[k][j-1]+(T[k][j-1]-T[k-1][j-1])/(4^j-1) for j=1..k. Output one row per level k in increasing order with keys "
      "level (integer), trapezoid (number, T[k][0]), romberg (number, T[k][k]).",
      "Repeated Richardson extrapolation of the trapezoidal rule.")

_case("clenshaw_curtis_quadrature", "21573", 5,
      _csv("j,f", [(j, round(1 / (1 + 4 * (cos(pi * j / 16) - 0.2) ** 2), 12)) for j in range(17)]),
      "Row j holds f(x_j) at the Chebyshev-Lobatto points x_j=cos(pi*j/16), j=0..16, on [-1,1]. Compute the Chebyshev "
      "interpolation coefficients a_k=(2/16)*sum''_j f_j cos(pi*j*k/16) (double prime: first and last terms halved), take the "
      "interpolant p(x)=sum''_k a_k T_k(x) (a_0 and a_16 halved), and integrate p exactly over [-1,1] (Clenshaw-Curtis "
      "quadrature). Output a single row with keys integral (number), a0 (number, unhalved a_0), a8 (number), a16 (number, unhalved).",
      "Quadrature through exact integration of a Chebyshev interpolant.")

_case("adaptive_simpson_quadrature", "21573", 3,
      _csv("peak,center,width,height", [(1, 0.13, 0.05, 1.0), (2, 0.48, 0.02, 0.6), (3, 0.81, 0.1, 1.7)]),
      "The integrand is f(x)=sum over rows of height/(1+((x-center)/width)^2). Integrate f over [0,1] by recursive adaptive "
      "Simpson quadrature. For an interval [a,b] let S be its three-point Simpson value and S2 the sum of the Simpson values of "
      "its two halves. If abs(S2-S)<=15*tol, or the depth equals 30, accept S2+(S2-S)/15; otherwise recurse on both halves, each "
      "with tol/2. Start at depth 0 with [0,1] and tol=1e-6. Output a single row with keys integral (number), accepted_intervals "
      "(integer), max_depth (integer, largest depth of an accepted interval), function_points (integer, number of distinct x at which f is needed).",
      "Error-controlled local mesh refinement for quadrature.")

_case("fornberg_finite_difference_weights", "21573", 4,
      _csv("node,x,f", [(i, x, round(exp(0.7 * x) * cos(2 * x), 12)) for i, x in enumerate([-0.31, -0.17, -0.02, 0.09, 0.26, 0.41])]),
      "Using all six nonuniformly spaced nodes, compute the finite-difference weights (Fornberg: the unique weights exact for "
      "all polynomials of degree <=5) that approximate the first and the second derivative at x=0. Output one row per node in "
      "increasing node order with keys node (integer), weight_d1 (number), weight_d2 (number), contribution_d1 (number, weight_d1*f), contribution_d2 (number, weight_d2*f).",
      "Arbitrary-stencil differentiation weights on irregular grids.")

_case("natural_cubic_spline_interpolation", "20326", 1,
      _csv("knot,x,y", [(i, x, y) for i, (x, y) in enumerate([(-0.3, -0.3), (-0.12, 0.05), (0, 0), (0.11, -0.2), (0.25, -0.25), (0.3, 0.3), (0.47, 0.12), (0.6, 0.2)])]),
      "Fit the natural cubic spline (zero second derivative at both end knots) through the knots, ordered by x. Output one row "
      "per interval in increasing order with keys interval (integer, from 0), second_derivative_left (number, spline second "
      "derivative at the left knot), midpoint_value (number), midpoint_slope (number), integral (number, exact integral of the spline over the interval).",
      "Global C2 piecewise-cubic interpolation via a tridiagonal system.")

_case("fritsch_carlson_monotone_hermite", "20326", 1,
      _csv("knot,x,y", [(0, 0, 0), (1, 1, 0.1), (2, 2, 2.1), (3, 3.5, 2.3), (4, 4, 2.3), (5, 5.5, 4.0), (6, 7, 9.0), (7, 8, 9.2)]),
      "Build the Fritsch-Carlson monotone cubic Hermite interpolant. Secants d_k=(y_{k+1}-y_k)/(x_{k+1}-x_k). Initial tangents: "
      "m_0=d_0, m_last=d_last, interior m_k=(d_{k-1}+d_k)/2, but 0 if d_{k-1}*d_k<=0. Then process intervals k in increasing order, "
      "using the current tangent values: if d_k=0 set m_k=m_{k+1}=0; else a=m_k/d_k, b=m_{k+1}/d_k, and if a^2+b^2>9 set "
      "tau=3/sqrt(a^2+b^2), m_k=tau*a*d_k, m_{k+1}=tau*b*d_k. Output one row per interval with keys interval (integer from 0), "
      "tangent_left (number, final), tangent_right (number, final), midpoint_value (number, cubic Hermite value at the interval midpoint).",
      "Shape-preserving interpolation that limits Hermite tangents.")

_case("barycentric_lagrange_interpolation", "20521", 1,
      _csv("node,x,f", [(j, round(cos((2 * j + 1) * pi / 18), 12), round(1 / (1 + 9 * cos((2 * j + 1) * pi / 18) ** 2), 12)) for j in range(9)]),
      "Interpolate the nine (x,f) nodes with the degree-8 polynomial using the second (true) barycentric formula with weights "
      "w_j=1/prod_{k!=j}(x_j-x_k) computed from the given x values. Output one row for each evaluation point t in the order "
      "-0.9,-0.5,0.1,0.6,0.95 with keys t (number), value (number), lebesgue_function (number, sum_j |l_j(t)| where l_j are the Lagrange basis polynomials).",
      "Barycentric evaluation and Lebesgue conditioning of polynomial interpolation.")

_case("keys_cubic_convolution_interpolation", "20521", 11,
      _csv("i,j,value", [(i, j, round(sin(0.9 * i) + cos(0.7 * j) + 0.05 * i * j, 10)) for i in range(6) for j in range(6)]),
      "value is sampled on the integer grid (i,j), i,j=0..5. Interpolate with Keys cubic convolution (a=-0.5): "
      "k(s)=1.5|s|^3-2.5|s|^2+1 for |s|<=1, -0.5|s|^3+2.5|s|^2-4|s|+2 for 1<|s|<2, else 0; the estimate at (u,v) is "
      "sum_{i,j} value(i,j) k(u-i) k(v-j). Output rows for (u,v)=(1.25,2.75), (2.5,2.5), (3.8,1.1), (1.6,3.4) in that order with keys "
      "u, v, value, du (numbers; du is the analytic partial derivative with respect to u).",
      "Local C1 convolution interpolation on a regular grid.")

_case("multiquadric_rbf_interpolation", "20521", 2,
      _csv("point,x,y,z", [(i, x, y, round(x + y / 3.1 + sin(3 * x * y), 10)) for i, (x, y) in enumerate([(-.4, -.4), (0, -.45), (.42, -.35), (-.45, .02), (.05, .03), (.4, .08), (-.38, .43), (.02, .38), (.44, .41), (.2, -.2)])]),
      "Interpolate z with Hardy multiquadric radial basis functions phi(r)=sqrt(r^2+0.25) centred at all data points, augmented "
      "with a linear polynomial b0+b1*x+b2*y, with the side conditions sum c_i=0, sum c_i x_i=0, sum c_i y_i=0. Output rows for the "
      "query points (0,0), (0.25,0.25), (-0.2,0.15) in that order with keys x, y, value (numbers), b0, b1, b2 (numbers, repeated on each row).",
      "Meshfree scattered-data interpolation with a conditionally positive definite kernel.")

_case("logistic_superstable_newton_feigenbaum", "20430", 1,
      _csv("k,period,initial_r", [(0, 1, 2.0), (1, 2, 3.24), (2, 4, 3.499), (3, 8, 3.5546), (4, 16, 3.5667)]),
      "For the logistic map f(x)=r*x*(1-x), solve for each row the superstable parameter r with f^period(0.5)=0.5 by Newton's "
      "method in r starting at initial_r (derivative by the chain rule), iterated to full convergence; take the root nearest the "
      "start. Output one row per k in order with keys k (integer), r (number), orbit_distance (number, f^(period/2)(0.5)-0.5, and 0 for k=0), "
      "delta_estimate (number, (r_{k-1}-r_{k-2})/(r_k-r_{k-1}) for k>=2, else 0).",
      "Root finding through iterated-map derivatives to estimate Feigenbaum's constant.")

_case("steffensen_aitken_fixed_point", "20430", 1,
      _csv("case,r,x0", [(1, 2.8, 0.3), (2, 3.2, 0.6), (3, 3.6, 0.65), (4, 2.5, 0.55)]),
      "For each row find a fixed point of g(x)=r*x*(1-x) by Steffensen's method: x1=g(x), x2=g(x1), x_new=x-(x1-x)^2/(x2-2*x1+x). "
      "Starting at x0, perform exactly 2 Steffensen steps and record that iterate; then continue until abs(g(x)-x)<1e-13. Output "
      "rows in case order with keys case (integer), second_iterate (number), fixed_point (number), multiplier (number, g'(fixed_point)).",
      "Derivative-free quadratic acceleration by Aitken's delta-squared.")

_case("durand_kerner_simultaneous_roots", "20430", 1,
      _csv("power,coefficient", [(0, 1), (1, 1), (2, 2), (3, 5), (4, 4), (5, 1)]),
      "The rows give a real polynomial p(c)=sum coefficient*c^power (monic, degree 5; its roots are related to Mandelbrot-set "
      "centres). Find all complex roots with the Weierstrass/Durand-Kerner simultaneous iteration, iterated to full convergence "
      "(for example from starting values (0.4+0.9i)^k, k=0..4). Output one row per root sorted by real part then imaginary part "
      "(treat real parts within 1e-8 as tied) with keys real (number), imag (number, exactly 0 for real roots), modulus (number), derivative_modulus (number, |p'(root)|).",
      "Simultaneous polynomial root finding.")

_case("illinois_false_position_level_set", "20350", 2,
      _csv("ray,y,lower,upper,level", [(1, 0.0, 0.2, 1.5, 0.5), (2, 0.5, 0.1, 1.4, 0.6), (3, 0.9, 0.0, 1.2, 0.8), (4, -0.6, 0.3, 1.2, 0.2)]),
      "For each row solve g(x)=sin(x^2+y^3)-level=0 on [lower,upper] (sign change guaranteed) with the Illinois variant of false "
      "position: with bracket (a,fa),(b,fb) starting at a=lower, b=upper, compute c=b-fb*(b-a)/(fb-fa); if fc*fb<0 set (a,fa)=(b,fb), "
      "otherwise set fa=fa/2; then set (b,fb)=(c,fc). Stop when abs(fc)<1e-13. Output rows in ray order with keys ray (integer), "
      "third_iterate (number, c of the third iteration), root (number), gradient_norm (number, Euclidean norm of the gradient of sin(x^2+y^3) at (root,y)).",
      "Bracketing root finder with Illinois endpoint down-weighting.")

_case("marching_squares_isoline_length", "20350", 2,
      _csv("i,j,value", [(i, j, round(sin((0.5 * i - 1.5) ** 2 + (0.5 * j - 1.5) ** 3), 10)) for i in range(7) for j in range(7)]),
      "value is on a 7x7 grid with coordinates x=0.5*i-1.5, y=0.5*j-1.5. Extract isolines by marching squares for levels "
      "-0.35, 0.15, 0.65 (none equals a grid value). A corner is 'above' if value>level; crossing points on cell edges use linear "
      "interpolation. In cells with four crossings, use the mean of the four corner values as the centre value: cut off (with one "
      "segment joining its two adjacent edge crossings) each of the two corners whose above/below state differs from the centre's. "
      "Output one row per level in the given order with keys level (number), segments (integer), total_length (number), saddle_cells (integer).",
      "Isocontour extraction with saddle disambiguation.")

_lz = _csv("variable,initial,parameter", [("x", -10.0, 10.0), ("y", -7.0, 28.0), ("z", 35.0, 2.6666666666666665)])
_lzdef = ("Rows give the initial state and, in the parameter column, sigma (row x), rho (row y), beta (row z) of the Lorenz system "
          "x'=sigma(y-x), y'=x(rho-z)-y, z'=xy-beta z. ")

_case("dormand_prince_adaptive_step_control", "20434", 1, _lz,
      _lzdef + "Integrate from t=0 to t=0.5 with the Dormand-Prince 5(4) embedded Runge-Kutta pair (standard Butcher tableau, "
      "propagating the 5th-order solution). Error norm: err=sqrt(mean over components of (e_i/sc_i)^2), e = y5 - y4, "
      "sc_i=1e-6+1e-6*max(|y_i old|,|y5_i|). Initial h=0.01. Each attempt uses h=min(h,0.5-t). Accept if err<=1. After every attempt "
      "h = h_used*min(5,max(0.2,0.9*err^(-0.2))). Stop when 0.5-t<1e-12. Output a single row with keys accepted_steps (integer), "
      "rejected_steps (integer), x, y, z (numbers at t=0.5).",
      "Embedded-pair adaptive time stepping.")

_case("adams_bashforth_moulton_predictor_corrector", "20434", 1, _lz,
      _lzdef + "Integrate with step h=0.005 for 100 steps. Generate the first three steps with classical RK4. Then use PECE: "
      "4-step Adams-Bashforth predictor, one correction with the 4th-order (3-step) Adams-Moulton formula, then evaluate f at the "
      "corrected value. Output rows for steps 25, 50, 75, 100 with keys step (integer), x, y, z (numbers, corrected), "
      "milne_error_x (number, (19/270)*|corrected_x - predicted_x| at that step).",
      "Linear multistep predictor-corrector with Milne error estimate.")

_case("bdf2_implicit_newton_integration", "20434", 1, _lz,
      _lzdef + "Integrate with the implicit BDF2 method y_{n+1}=(4y_n-y_{n-1})/3+(2h/3)f(y_{n+1}), h=0.01, up to step 60. "
      "Obtain y_1 by one backward Euler step. Solve every implicit equation to full convergence with Newton's method started at "
      "the latest known state. Output rows for steps 1, 15, 30, 45, 60 with keys step (integer), x, y, z (numbers).",
      "A-stable implicit multistep integration with Newton solves.")

_case("henon_poincare_section_crossings", "20434", 1, _lz,
      _lzdef + "Locate crossings of the plane z=27 with dz/dt>0 using fixed-step classical RK4 with h=0.005 for 600 steps. When "
      "z_n<27<=z_{n+1}, apply Henon's trick: change the independent variable to z (dx/dz=x'/z', dy/dz=y'/z', dt/dz=1/z') and take "
      "one classical RK4 step from state n with increment 27-z_n. Output one row per upward crossing in time order with keys "
      "crossing (integer from 1), time (number), x (number), y (number).",
      "Exact-landing Poincare section computation.")

_case("lentz_continued_fraction_incomplete_gamma", "22860", 3,
      _csv("response,gain,shape,scale,time", [(1, 2.0, 1.5, 10.0, 40.0), (2, 0.8, 0.6, 25.0, 5.0), (3, 1.3, 3.2, 4.0, 30.0), (4, 1.0, 2.0, 50.0, 60.0), (5, 5.0, 5.5, 2.0, 7.0)]),
      "Each row is a Gamma response function whose step response is gain*P(shape, time/scale), where P is the regularized lower "
      "incomplete gamma function. Evaluate P to full double precision (series when x<shape+1, otherwise one minus the modified "
      "Lentz continued fraction for Q). Output rows in response order with keys response (integer), method (string, 'series' if "
      "time/scale<shape+1 else 'continued_fraction'), step (number), impulse (number, the time derivative of the step response at time).",
      "Complementary series and continued-fraction evaluation of a special function.")

_case("tanh_sinh_hantush_well_function", "22860", 4,
      _csv("well,u,beta", [(1, 0.05, 0.5), (2, 0.3, 1.0), (3, 1.0, 0.2), (4, 0.01, 1.5), (5, 2.0, 2.0)]),
      "Compute the Hantush leaky-aquifer well function W(u,beta)=integral from u to infinity of exp(-y-beta^2/(4y))/y dy to at "
      "least 1e-11 relative accuracy (e.g. double-exponential quadrature). Output rows in well order with keys well (integer), "
      "W (number), fraction_of_steady (number, W divided by 2*K0(beta), which equals W(0,beta)).",
      "Double-exponential quadrature of a semi-infinite well-function integral.")

_case("gaver_stehfest_laplace_inversion", "22860", 6,
      _csv("evaluation,time,a,b", [(1, 0.5, 1.0, 0.5), (2, 1.0, 1.0, 0.5), (3, 2.0, 0.7, 1.2), (4, 4.0, 0.4, 0.3), (5, 8.0, 0.2, 2.0)]),
      "For each row numerically invert F(s)=1/((s+a)*(s+b+sqrt(s))) at the given time with the Gaver-Stehfest algorithm of order "
      "N=10: f(t)=(ln2/t)*sum_{k=1}^{10} V_k F(k ln2/t), V_k=(-1)^(k+5) sum_{j=floor((k+1)/2)}^{min(k,5)} j^5 (2j)!/((5-j)! j! (j-1)! (k-j)! (2j-k)!). "
      "Report the order-10 approximation itself, and also order N=8 (same formula with N/2=4). Output rows in evaluation order with "
      "keys evaluation (integer), order10 (number), order8 (number).",
      "Real-axis numerical inversion of a Laplace transform.")

_case("miller_backward_bessel_recurrence", "20286", 2,
      _csv("point,radius", [(1, 0.5), (2, 2.0), (3, 4.25), (4, 7.5), (5, 11.0)]),
      "For each radius x compute Bessel functions of the first kind J0, J1, J5 and J10 to full double precision, for instance by "
      "Miller's backward recurrence J_{n-1}=(2n/x)J_n-J_{n+1} from a large starting order, normalised with J0+2(J2+J4+...)=1. "
      "Output rows in point order with keys point (integer), j0, j1, j5, j10 (numbers).",
      "Stable backward recurrence for a minimal solution.")

_case("successive_over_relaxation_poisson", "20286", 2,
      _csv("i,j,source", [(i, j, round(10 * sin(sqrt((i - 3) ** 2 + (j - 4) ** 2)), 10)) for i in range(1, 8) for j in range(1, 8)]),
      "Solve -Laplace(u)=source on the unit square with u=0 on the boundary, 5-point stencil, h=1/8, interior nodes i,j=1..7. "
      "Start from u=0 and perform exactly 12 lexicographic SOR sweeps (outer loop i ascending, inner j ascending) with "
      "omega=2/(1+sin(pi/8)). Output a single row with keys center (number, u(4,4)), max_abs_u (number), sum_u (number), "
      "residual_l2 (number, Euclidean norm of source-(-Laplace_h u) over interior nodes after sweep 12).",
      "Optimally over-relaxed stationary iteration for elliptic PDEs.")

_case("jacobi_preconditioned_conjugate_gradient", "20309", 1,
      _csv("i,diagonal,coupling,rhs", [(i, round(2.5 + 10 ** (i / 7), 8), (-1.0 if i < 11 else 0.0), round(1 + sin(i), 8)) for i in range(12)]),
      "Assemble the symmetric 12x12 matrix A with the given diagonal, A[i][i+1]=A[i+1][i]=coupling_i, and additionally "
      "A[i][i+4]=A[i+4][i]=0.5 whenever i+4<12. Solve A x=rhs by conjugate gradients with the diagonal (Jacobi) preconditioner, "
      "x0=0, exactly 4 iterations. Output one row per iteration k=1..4 with keys iteration (integer), alpha (number, step length "
      "used), residual_norm (number, Euclidean norm of the updated residual), energy (number, 0.5*x'Ax-rhs'x).",
      "Preconditioned Krylov solver for SPD systems.")

_case("crank_nicolson_heat_diffusion", "20309", 4,
      _csv("node,x,u0", [(i, i / 20, round((1.0 if 5 <= i <= 9 else 0.0) + 0.5 * sin(pi * i / 20), 10)) for i in range(21)]),
      "Solve u_t=u_xx on [0,1] with homogeneous Dirichlet conditions at nodes 0 and 20 using Crank-Nicolson with dx=0.05, dt=0.005, "
      "10 time steps, initial values u0. Output rows for nodes 2,5,7,10,15,18 in order with keys node (integer), u (number after 10 steps), "
      "explicit_stability_ratio (number, dt/dx^2).",
      "Second-order implicit time discretisation of diffusion.")

_nodes = [(0, 0), (1, 0), (2, 0), (0, 1), (.8, 1.1), (2, 1), (0, 2), (1.3, 1.9), (2, 2)]
_tri = [(0, 1, 4), (0, 4, 3), (1, 2, 5), (1, 5, 4), (3, 4, 7), (3, 7, 6), (4, 5, 8), (4, 8, 7)]
_case("linear_triangle_finite_element_poisson", "20387", 5,
      _csv("kind,id,a,b,c", [("node", i, x, y, 1 if i in (4, 7, 5) else 0) for i, (x, y) in enumerate(_nodes)] + [("triangle", i, *t) for i, t in enumerate(_tri)]),
      "Rows of kind node give a=x, b=y, c=free flag (1 unknown, 0 Dirichlet u=0); rows of kind triangle give node ids a,b,c. Solve "
      "-Laplace(u)=1+x with P1 finite elements: exact element stiffness, element load = area*f(centroid)/3 to each vertex. Output one "
      "row per free node in increasing id with keys node (integer), u (number), load (number, assembled load), diagonal_stiffness (number).",
      "Galerkin finite elements on an unstructured triangulation.")

_case("lanczos_tridiagonalization_ritz_values", "20387", 1,
      _csv("source,target,weight", [(0, 1, 2), (0, 2, 1), (1, 2, 3), (1, 3, 1), (2, 4, 2), (3, 4, 1), (3, 5, 4), (4, 6, 1), (5, 6, 2), (5, 7, 1), (6, 7, 3), (7, 8, 2), (8, 9, 5), (2, 9, 1), (0, 8, 1)]),
      "Form the weighted graph Laplacian L=D-W of the undirected 10-vertex graph. Run 4 steps of the Lanczos algorithm with full "
      "reorthogonalisation, starting vector proportional to v_i=i+1 (vertex i=0..9), normalised. Let T be the 4x4 tridiagonal matrix "
      "with diagonal alpha and positive off-diagonals beta. Output one row per Ritz value (eigenvalue of T) in increasing order with "
      "keys index (integer from 1), ritz_value (number), residual_bound (number, beta_4*|last component of the unit eigenvector of T|).",
      "Krylov subspace eigenvalue approximation with residual bounds.")

_case("levenberg_marquardt_sinusoid_fit", "27256", 3,
      _csv("x,y", [(round(0.3 * i, 4), round(2.4 * sin(1.7 * 0.3 * i + 0.6) + 0.15 * sin(7.1 * i), 8)) for i in range(22)]),
      "Fit y=A*sin(w*x+phi) by nonlinear least squares with Levenberg-Marquardt, starting at A=2, w=1.6, phi=0.4, and iterate to "
      "the fully converged local minimum near the start (damping strategy does not matter). Output a single row with keys amplitude, "
      "frequency, phase, rss (numbers) and se_frequency (number, sqrt of the frequency diagonal of s^2 (J'J)^-1, s^2=rss/(n-3), J the model Jacobian at the solution).",
      "Damped Gauss-Newton for nonlinear least squares.")

_case("golub_welsch_gauss_hermite_lognormal", "20501", 1,
      _csv("variable,mu,sigma,threshold", [(1, 0.0, 0.5, 1.0), (2, 0.3, 0.9, 2.0), (3, -0.5, 1.2, 0.5), (4, 1.0, 0.3, 3.0)]),
      "For X=exp(mu+sigma*Z), Z standard normal, estimate E[g(X)] with g(x)=x/(x+threshold) by 7-point Gauss-Hermite quadrature "
      "for the standard normal weight (probabilists' nodes: eigenvalues of the Jacobi matrix with zero diagonal and off-diagonals "
      "sqrt(1..6); weights summing to 1). Also compute Var[g(X)] with the same rule. Output rows in variable order with keys variable "
      "(integer), mean (number), variance (number), largest_node (number), largest_node_weight (number).",
      "Gaussian quadrature uncertainty propagation.")

_case("polynomial_chaos_hermite_projection", "20501", 1,
      _csv("model,a,b,c", [(1, 0.4, 0.2, 1.0), (2, 0.8, -0.5, 0.3), (3, 0.25, 1.0, -0.7), (4, 1.1, 0.0, 0.5)]),
      "For Y=exp(a*Z)+b*Z^2+c*sin(Z), Z standard normal, compute the exact Wiener-Hermite polynomial chaos coefficients "
      "y_k=E[Y He_k(Z)]/k! for k=0..4 (probabilists' Hermite polynomials; use analytic expectations). Output rows in model order with keys "
      "model (integer), y0, y1, y2, y3, y4 (numbers), truncated_variance (number, sum_{k=1}^4 k! y_k^2).",
      "Spectral stochastic expansion for uncertainty quantification.")


def reference(method, rows):
    c = {k: [r[k] for r in rows] for k in rows[0]}

    def num(k):
        return [float(v) for v in c[k]]

    if method == "romberg_richardson_integration":
        x, f = num("x"), num("f")
        T, out = [], []
        for k in range(6):
            step = 2 ** (5 - k)
            v = f[::step]
            row = [(x[-1] - x[0]) / 2 ** k * (fsum(v) - (v[0] + v[-1]) / 2)]
            for j in range(1, k + 1):
                row.append(row[j - 1] + (row[j - 1] - T[k - 1][j - 1]) / (4 ** j - 1))
            T.append(row)
            out.append({"level": k, "trapezoid": row[0], "romberg": row[k]})
        return out
    if method == "clenshaw_curtis_quadrature":
        f = num("f")
        h = [0.5 if i in (0, 16) else 1.0 for i in range(17)]
        a = [fsum(h[j] * f[j] * cos(pi * j * k / 16) for j in range(17)) / 8 for k in range(17)]
        s = fsum(h[k] * a[k] * 2 / (1 - k * k) for k in range(0, 17, 2))
        return [{"integral": s, "a0": a[0], "a8": a[8], "a16": a[16]}]
    if method == "adaptive_simpson_quadrature":
        P = list(zip(num("center"), num("width"), num("height")))
        pts, acc = set(), []

        def f(x):
            pts.add(x)
            return fsum(h / (1 + ((x - m) / w) ** 2) for m, w, h in P)

        def S(a, b):
            return (b - a) / 6 * (f(a) + 4 * f((a + b) / 2) + f(b))

        def rec(a, b, tol, d):
            m = (a + b) / 2
            s, s2 = S(a, b), S(a, m) + S(m, b)
            if abs(s2 - s) <= 15 * tol or d == 30:
                acc.append((s2 + (s2 - s) / 15, d))
            else:
                rec(a, m, tol / 2, d + 1)
                rec(m, b, tol / 2, d + 1)
        rec(0.0, 1.0, 1e-6, 0)
        return [{"integral": fsum(v for v, _ in acc), "accepted_intervals": len(acc),
                 "max_depth": max(d for _, d in acc), "function_points": len(pts)}]
    if method == "fornberg_finite_difference_weights":
        x, f = num("x"), num("f")
        A = [[v ** p for v in x] for p in range(6)]
        w1 = _solve(A, [0, 1, 0, 0, 0, 0])
        w2 = _solve(A, [0, 0, 2, 0, 0, 0])
        return [{"node": i, "weight_d1": w1[i], "weight_d2": w2[i], "contribution_d1": w1[i] * f[i],
                 "contribution_d2": w2[i] * f[i]} for i in range(6)]
    if method == "natural_cubic_spline_interpolation":
        x, y = num("x"), num("y")
        n = len(x)
        h = [x[i + 1] - x[i] for i in range(n - 1)]
        A = [[0.0] * n for _ in range(n)]
        b = [0.0] * n
        A[0][0] = A[-1][-1] = 1.0
        for i in range(1, n - 1):
            A[i][i - 1], A[i][i], A[i][i + 1] = h[i - 1], 2 * (h[i - 1] + h[i]), h[i]
            b[i] = 6 * ((y[i + 1] - y[i]) / h[i] - (y[i] - y[i - 1]) / h[i - 1])
        M = _solve(A, b)
        return [{"interval": i, "second_derivative_left": M[i],
                 "midpoint_value": (y[i] + y[i + 1]) / 2 - h[i] ** 2 * (M[i] + M[i + 1]) / 16,
                 "midpoint_slope": (y[i + 1] - y[i]) / h[i] - h[i] * (M[i + 1] - M[i]) / 24,
                 "integral": h[i] * (y[i] + y[i + 1]) / 2 - h[i] ** 3 * (M[i] + M[i + 1]) / 24} for i in range(n - 1)]
    if method == "fritsch_carlson_monotone_hermite":
        x, y = num("x"), num("y")
        n = len(x)
        h = [x[i + 1] - x[i] for i in range(n - 1)]
        d = [(y[i + 1] - y[i]) / h[i] for i in range(n - 1)]
        m = [d[0]] + [0.0 if d[k - 1] * d[k] <= 0 else (d[k - 1] + d[k]) / 2 for k in range(1, n - 1)] + [d[-1]]
        for k in range(n - 1):
            if d[k] == 0:
                m[k] = m[k + 1] = 0.0
                continue
            a, b = m[k] / d[k], m[k + 1] / d[k]
            if a * a + b * b > 9:
                t = 3 / sqrt(a * a + b * b)
                m[k], m[k + 1] = t * a * d[k], t * b * d[k]
        return [{"interval": k, "tangent_left": m[k], "tangent_right": m[k + 1],
                 "midpoint_value": (y[k] + y[k + 1]) / 2 + h[k] * (m[k] - m[k + 1]) / 8} for k in range(n - 1)]
    if method == "barycentric_lagrange_interpolation":
        x, f = num("x"), num("f")
        w = []
        for j in range(9):
            p = 1.0
            for k in range(9):
                if k != j:
                    p *= x[j] - x[k]
            w.append(1 / p)
        out = []
        for t in (-0.9, -0.5, 0.1, 0.6, 0.95):
            q = [w[j] / (t - x[j]) for j in range(9)]
            s = fsum(q)
            out.append({"t": t, "value": _dot(q, f) / s, "lebesgue_function": fsum(abs(v / s) for v in q)})
        return out
    if method == "keys_cubic_convolution_interpolation":
        G = [(int(r["i"]), int(r["j"]), float(r["value"])) for r in rows]

        def k(s):
            a = abs(s)
            if a <= 1:
                return 1.5 * a ** 3 - 2.5 * a * a + 1
            return -0.5 * a ** 3 + 2.5 * a * a - 4 * a + 2 if a < 2 else 0.0

        def dk(s):
            a, g = abs(s), (1 if s >= 0 else -1)
            if a <= 1:
                return g * (4.5 * a * a - 5 * a)
            return g * (-1.5 * a * a + 5 * a - 4) if a < 2 else 0.0
        return [{"u": u, "v": v, "value": fsum(z * k(u - i) * k(v - j) for i, j, z in G),
                 "du": fsum(z * dk(u - i) * k(v - j) for i, j, z in G)}
                for u, v in ((1.25, 2.75), (2.5, 2.5), (3.8, 1.1), (1.6, 3.4))]
    if method == "multiquadric_rbf_interpolation":
        x, y, z = num("x"), num("y"), num("z")
        n = len(x)

        def phi(a, b, i):
            return sqrt((a - x[i]) ** 2 + (b - y[i]) ** 2 + 0.25)
        A = [[phi(x[i], y[i], j) for j in range(n)] + [1, x[i], y[i]] for i in range(n)]
        A += [[1] * n + [0] * 3, x + [0] * 3, y + [0] * 3]
        s = _solve(A, z + [0] * 3)
        b = s[n:]
        return [{"x": float(a), "y": float(q), "value": fsum(s[i] * phi(a, q, i) for i in range(n)) + b[0] + b[1] * a + b[2] * q,
                 "b0": b[0], "b1": b[1], "b2": b[2]} for a, q in ((0, 0), (0.25, 0.25), (-0.2, 0.15))]
    if method == "logistic_superstable_newton_feigenbaum":
        out, rs = [], []
        for row in rows:
            k, P, r = int(row["k"]), int(row["period"]), float(row["initial_r"])
            for _ in range(40):
                x, d = 0.5, 0.0
                for _ in range(P):
                    x, d = r * x * (1 - x), x * (1 - x) + r * (1 - 2 * x) * d
                step = (x - 0.5) / d
                r -= step
                if abs(step) < 1e-15:
                    break
            x = 0.5
            for _ in range(P // 2):
                x = r * x * (1 - x)
            rs.append(r)
            out.append({"k": k, "r": r, "orbit_distance": x - 0.5 if k else 0.0,
                        "delta_estimate": (rs[-2] - rs[-3]) / (rs[-1] - rs[-2]) if k >= 2 else 0.0})
        return out
    if method == "steffensen_aitken_fixed_point":
        out = []
        for row in rows:
            r, x = float(row["r"]), float(row["x0"])
            n, second = 0, None
            while n < 2 or (abs(r * x * (1 - x) - x) >= 1e-13 and n < 100):
                a = r * x * (1 - x)
                b = r * a * (1 - a)
                den = b - 2 * a + x
                if den != 0:
                    x -= (a - x) ** 2 / den
                n += 1
                if n == 2:
                    second = x
            out.append({"case": int(row["case"]), "second_iterate": second, "fixed_point": x, "multiplier": r * (1 - 2 * x)})
        return out
    if method == "durand_kerner_simultaneous_roots":
        a = num("coefficient")
        z = [(0.4 + 0.9j) ** k for k in range(5)]

        def p(t):
            return sum(v * t ** i for i, v in enumerate(a))
        for _ in range(300):
            for i in range(5):
                den = 1 + 0j
                for j in range(5):
                    if i != j:
                        den *= z[i] - z[j]
                z[i] -= p(z[i]) / den
        z = [complex(t.real, 0 if abs(t.imag) < 1e-9 else t.imag) for t in z]
        z.sort(key=lambda t: (round(t.real, 7), t.imag))
        return [{"real": t.real, "imag": float(t.imag), "modulus": abs(t),
                 "derivative_modulus": abs(sum(i * v * t ** (i - 1) for i, v in enumerate(a) if i))} for t in z]
    if method == "illinois_false_position_level_set":
        out = []
        for row in rows:
            y, lv = float(row["y"]), float(row["level"])

            def g(t):
                return sin(t * t + y ** 3) - lv
            a, b = float(row["lower"]), float(row["upper"])
            fa, fb = g(a), g(b)
            third = None
            for n in range(1, 200):
                x = b - fb * (b - a) / (fb - fa)
                fx = g(x)
                if n == 3:
                    third = x
                if fx * fb < 0:
                    a, fa = b, fb
                else:
                    fa /= 2
                b, fb = x, fx
                if abs(fx) < 1e-13 and n >= 3:
                    break
            out.append({"ray": int(row["ray"]), "third_iterate": third, "root": b,
                        "gradient_norm": abs(cos(b * b + y ** 3)) * sqrt(4 * b * b + 9 * y ** 4)})
        return out
    if method == "marching_squares_isoline_length":
        G = {(int(r["i"]), int(r["j"])): float(r["value"]) for r in rows}
        out = []
        for lv in (-0.35, 0.15, 0.65):
            lengths, saddles = [], 0
            for i in range(6):
                for j in range(6):
                    cs = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
                    v = [G[q] for q in cs]
                    pts = {}
                    for e in range(4):
                        a, b = v[e], v[(e + 1) % 4]
                        if (a > lv) != (b > lv):
                            t = (lv - a) / (b - a)
                            p, q = cs[e], cs[(e + 1) % 4]
                            pts[e] = (0.5 * (p[0] + t * (q[0] - p[0])), 0.5 * (p[1] + t * (q[1] - p[1])))
                    if len(pts) == 2:
                        pairs = [tuple(pts)]
                    elif len(pts) == 4:
                        saddles += 1
                        centre = fsum(v) / 4 > lv
                        pairs = [((n - 1) % 4, n) for n in range(4) if (v[n] > lv) != centre]
                    else:
                        pairs = []
                    for a, b in pairs:
                        lengths.append(sqrt((pts[a][0] - pts[b][0]) ** 2 + (pts[a][1] - pts[b][1]) ** 2))
            out.append({"level": lv, "segments": len(lengths), "total_length": fsum(lengths), "saddle_cells": saddles})
        return out
    if method in ("dormand_prince_adaptive_step_control", "adams_bashforth_moulton_predictor_corrector",
                  "bdf2_implicit_newton_integration", "henon_poincare_section_crossings"):
        y = num("initial")
        sg, rho, beta = num("parameter")

        def f(u):
            return [sg * (u[1] - u[0]), u[0] * (rho - u[2]) - u[1], u[0] * u[1] - beta * u[2]]

        def add(u, h, ks, w):
            return [u[i] + h * sum(wj * k[i] for wj, k in zip(w, ks)) for i in range(len(u))]

        def rk4(g, u, h):
            k1 = g(u)
            k2 = g(add(u, h, [k1], [0.5]))
            k3 = g(add(u, h, [k2], [0.5]))
            k4 = g(add(u, h, [k3], [1]))
            return add(u, h / 6, [k1, k2, k3, k4], [1, 2, 2, 1])
        if method == "dormand_prince_adaptive_step_control":
            A = [[1 / 5], [3 / 40, 9 / 40], [44 / 45, -56 / 15, 32 / 9],
                 [19372 / 6561, -25360 / 2187, 64448 / 6561, -212 / 729],
                 [9017 / 3168, -355 / 33, 46732 / 5247, 49 / 176, -5103 / 18656],
                 [35 / 384, 0, 500 / 1113, 125 / 192, -2187 / 6784, 11 / 84]]
            b4 = [5179 / 57600, 0, 7571 / 16695, 393 / 640, -92097 / 339200, 187 / 2100, 1 / 40]
            t, h, na, nr = 0.0, 0.01, 0, 0
            while 0.5 - t >= 1e-12:
                h = min(h, 0.5 - t)
                ks = [f(y)]
                for row in A:
                    ks.append(f(add(y, h, ks, row)))
                y5 = add(y, h, ks[:6], A[-1])
                y4 = add(y, h, ks, b4)
                err = sqrt(fsum(((a - b) / (1e-6 + 1e-6 * max(abs(o), abs(a)))) ** 2 for a, b, o in zip(y5, y4, y)) / 3)
                if err <= 1:
                    t, y, na = t + h, y5, na + 1
                else:
                    nr += 1
                h *= min(5, max(0.2, 0.9 * err ** -0.2))
            return [{"accepted_steps": na, "rejected_steps": nr, "x": y[0], "y": y[1], "z": y[2]}]
        if method == "adams_bashforth_moulton_predictor_corrector":
            h, out = 0.005, []
            ys = [y]
            for _ in range(3):
                ys.append(rk4(f, ys[-1], h))
            F = [f(u) for u in ys]
            for n in range(4, 101):
                p = add(ys[-1], h / 24, [F[-1], F[-2], F[-3], F[-4]], [55, -59, 37, -9])
                q = add(ys[-1], h / 24, [f(p), F[-1], F[-2], F[-3]], [9, 19, -5, 1])
                ys.append(q)
                F.append(f(q))
                if n % 25 == 0:
                    out.append({"step": n, "x": q[0], "y": q[1], "z": q[2], "milne_error_x": 19 / 270 * abs(q[0] - p[0])})
            return out
        if method == "bdf2_implicit_newton_integration":
            def implicit(base, g, u):
                for _ in range(30):
                    x1, x2, x3 = u
                    J = [[-sg, sg, 0], [rho - x3, -1, -x1], [x2, x1, -beta]]
                    M = [[(i == j) - g * J[i][j] for j in range(3)] for i in range(3)]
                    res = [u[i] - base[i] - g * v for i, v in enumerate(f(u))]
                    d = _solve(M, res)
                    u = [a - b for a, b in zip(u, d)]
                    if max(map(abs, d)) < 1e-13:
                        break
                return u
            ys = [y, implicit(y, 0.01, y)]
            for n in range(2, 61):
                base = [(4 * a - b) / 3 for a, b in zip(ys[-1], ys[-2])]
                ys.append(implicit(base, 0.02 / 3, ys[-1]))
            return [{"step": n, "x": ys[n][0], "y": ys[n][1], "z": ys[n][2]} for n in (1, 15, 30, 45, 60)]
        out, h = [], 0.005
        for n in range(600):
            new = rk4(f, y, h)
            if y[2] < 27 <= new[2]:
                def g(u):
                    d = f([u[0], u[1], u[3]])
                    return [d[0] / d[2], d[1] / d[2], 1 / d[2], 1.0]
                s = rk4(g, [y[0], y[1], n * h, y[2]], 27 - y[2])
                out.append({"crossing": len(out) + 1, "time": s[2], "x": s[0], "y": s[1]})
            y = new
        return out
    if method == "lentz_continued_fraction_incomplete_gamma":
        out = []
        for row in rows:
            g, a, s, t = (float(row[k]) for k in ("gain", "shape", "scale", "time"))
            x = t / s
            pref = exp(-x + a * log(x) - lgamma(a))
            if x < a + 1:
                term = total = 1 / a
                for n in range(1, 500):
                    term *= x / (a + n)
                    total += term
                P, m = pref * total, "series"
            else:
                b = x + 1 - a
                C, D = 1e300, 1 / b
                h = D
                for i in range(1, 500):
                    an = -i * (i - a)
                    b += 2
                    D = 1 / (an * D + b)
                    C = b + an / C
                    h *= D * C
                    if abs(D * C - 1) < 1e-16:
                        break
                P, m = 1 - pref * h, "continued_fraction"
            out.append({"response": int(row["response"]), "method": m, "step": g * P, "impulse": g * pref / x / s})
        return out
    if method == "tanh_sinh_hantush_well_function":
        out = []
        for row in rows:
            u, b = float(row["u"]), float(row["beta"])

            def W(lo):
                # y = lo + exp((pi/2) sinh t), trapezoidal rule in t
                vals = []
                for i in range(-400, 401):
                    t = i / 80
                    e = exp(pi / 2 * sinh(t))
                    yv = lo + e
                    if yv > 0:
                        ex = -yv - b * b / (4 * yv)
                        if ex > -700:
                            vals.append(exp(ex) / yv * e * pi / 2 * cosh(t))
                return fsum(vals) / 80
            w = W(u)
            out.append({"well": int(row["well"]), "W": w, "fraction_of_steady": w / W(0.0)})
        return out
    if method == "gaver_stehfest_laplace_inversion":
        from math import factorial as fac
        out = []
        for row in rows:
            t, a, b = float(row["time"]), float(row["a"]), float(row["b"])

            def inv(N):
                M = N // 2
                tot = []
                for k in range(1, N + 1):
                    V = (-1) ** (k + M) * fsum(j ** M * fac(2 * j) / (fac(M - j) * fac(j) * fac(j - 1) * fac(k - j) * fac(2 * j - k))
                                               for j in range((k + 1) // 2, min(k, M) + 1))
                    s = k * log(2) / t
                    tot.append(V / ((s + a) * (s + b + sqrt(s))))
                return log(2) / t * fsum(tot)
            out.append({"evaluation": int(row["evaluation"]), "order10": inv(10), "order8": inv(8)})
        return out
    if method == "miller_backward_bessel_recurrence":
        out = []
        for row in rows:
            x = float(row["radius"])
            J = [0.0] * 62
            J[60] = 1e-30
            for n in range(60, 0, -1):
                J[n - 1] = 2 * n / x * J[n] - J[n + 1]
            s = J[0] + 2 * fsum(J[2:61:2])
            out.append({"point": int(row["point"]), "j0": J[0] / s, "j1": J[1] / s, "j5": J[5] / s, "j10": J[10] / s})
        return out
    if method == "successive_over_relaxation_poisson":
        f = {(int(r["i"]), int(r["j"])): float(r["source"]) for r in rows}
        u = {(i, j): 0.0 for i in range(9) for j in range(9)}
        w = 2 / (1 + sin(pi / 8))

        def nb(i, j):
            return u[i - 1, j] + u[i + 1, j] + u[i, j - 1] + u[i, j + 1]
        for _ in range(12):
            for i in range(1, 8):
                for j in range(1, 8):
                    u[i, j] += w * ((nb(i, j) + f[i, j] / 64) / 4 - u[i, j])
        res = [f[i, j] - 64 * (4 * u[i, j] - nb(i, j)) for i, j in f]
        return [{"center": u[4, 4], "max_abs_u": max(abs(v) for v in u.values()), "sum_u": fsum(u.values()),
                 "residual_l2": sqrt(_dot(res, res))}]
    if method == "jacobi_preconditioned_conjugate_gradient":
        d, e, b = num("diagonal"), num("coupling"), num("rhs")
        A = [[0.0] * 12 for _ in range(12)]
        for i in range(12):
            A[i][i] = d[i]
            if i < 11:
                A[i][i + 1] = A[i + 1][i] = e[i]
            if i < 8:
                A[i][i + 4] = A[i + 4][i] = 0.5
        x, r = [0.0] * 12, b[:]
        z = [a / q for a, q in zip(r, d)]
        p, out = z[:], []
        for k in range(1, 5):
            Ap = [_dot(row, p) for row in A]
            rz = _dot(r, z)
            al = rz / _dot(p, Ap)
            x = [a + al * q for a, q in zip(x, p)]
            r = [a - al * q for a, q in zip(r, Ap)]
            z = [a / q for a, q in zip(r, d)]
            bt = _dot(r, z) / rz
            p = [a + bt * q for a, q in zip(z, p)]
            out.append({"iteration": k, "alpha": al, "residual_norm": sqrt(_dot(r, r)),
                        "energy": 0.5 * _dot(x, [_dot(row, x) for row in A]) - _dot(b, x)})
        return out
    if method == "crank_nicolson_heat_diffusion":
        u = num("u0")[1:20]
        r = 2.0
        A = [[(1 + r) if i == j else (-r / 2 if abs(i - j) == 1 else 0) for j in range(19)] for i in range(19)]
        for _ in range(10):
            v = [0] + u + [0]
            u = _solve(A, [(1 - r) * v[i] + r / 2 * (v[i - 1] + v[i + 1]) for i in range(1, 20)])
        return [{"node": i, "u": u[i - 1], "explicit_stability_ratio": 2.0} for i in (2, 5, 7, 10, 15, 18)]
    if method == "linear_triangle_finite_element_poisson":
        N = {int(r["id"]): (float(r["a"]), float(r["b"]), int(float(r["c"]))) for r in rows if r["kind"] == "node"}
        K = [[0.0] * len(N) for _ in N]
        F = [0.0] * len(N)
        for r in rows:
            if r["kind"] != "triangle":
                continue
            ids = [int(float(r[k])) for k in "abc"]
            p = [N[i] for i in ids]
            bb = [p[(i + 1) % 3][1] - p[(i + 2) % 3][1] for i in range(3)]
            cc = [p[(i + 2) % 3][0] - p[(i + 1) % 3][0] for i in range(3)]
            area = abs((p[1][0] - p[0][0]) * (p[2][1] - p[0][1]) - (p[2][0] - p[0][0]) * (p[1][1] - p[0][1])) / 2
            for i in range(3):
                F[ids[i]] += area * (1 + fsum(q[0] for q in p) / 3) / 3
                for j in range(3):
                    K[ids[i]][ids[j]] += (bb[i] * bb[j] + cc[i] * cc[j]) / (4 * area)
        free = sorted(i for i in N if N[i][2])
        u = _solve([[K[i][j] for j in free] for i in free], [F[i] for i in free])
        return [{"node": i, "u": v, "load": F[i], "diagonal_stiffness": K[i][i]} for i, v in zip(free, u)]
    if method == "lanczos_tridiagonalization_ritz_values":
        L = [[0.0] * 10 for _ in range(10)]
        for r in rows:
            i, j, w = int(r["source"]), int(r["target"]), float(r["weight"])
            L[i][j] -= w
            L[j][i] -= w
            L[i][i] += w
            L[j][j] += w
        v = [i + 1.0 for i in range(10)]
        n = sqrt(_dot(v, v))
        Q = [[a / n for a in v]]
        al, be = [], []
        for k in range(4):
            w = [_dot(row, Q[k]) for row in L]
            al.append(_dot(w, Q[k]))
            for _ in range(2):
                for q in Q:
                    s = _dot(w, q)
                    w = [a - s * b for a, b in zip(w, q)]
            be.append(sqrt(_dot(w, w)))
            Q.append([a / be[-1] for a in w])

        def count(t):
            d, neg = 1.0, 0
            for i in range(4):
                d = al[i] - t - (be[i - 1] ** 2 / d if i else 0)
                d = d or 1e-300
                neg += d < 0
            return neg
        out = []
        for k in range(4):
            lo, hi = -10.0, 100.0
            for _ in range(100):
                m = (lo + hi) / 2
                if count(m) > k:
                    hi = m
                else:
                    lo = m
            vec = [1.0, (lo - al[0]) / be[0]]
            for i in (1, 2):
                vec.append(((lo - al[i]) * vec[i] - be[i - 1] * vec[i - 1]) / be[i])
            out.append({"index": k + 1, "ritz_value": lo, "residual_bound": be[3] * abs(vec[3]) / sqrt(_dot(vec, vec))})
        return out
    if method == "levenberg_marquardt_sinusoid_fit":
        x, y = num("x"), num("y")
        p, lam = [2.0, 1.6, 0.4], 1e-3

        def res(q):
            return [b - q[0] * sin(q[1] * a + q[2]) for a, b in zip(x, y)]

        def jac(q):
            return [[sin(q[1] * a + q[2]), q[0] * a * cos(q[1] * a + q[2]), q[0] * cos(q[1] * a + q[2])] for a in x]
        for it in range(100):
            J, r = list(zip(*jac(p))), res(p)
            H = [[_dot(a, b) for b in J] for a in J]
            g = [_dot(a, r) for a in J]
            d = _solve([[H[i][j] * (1 + lam * (i == j)) for j in range(3)] for i in range(3)], g)
            q = [a + b for a, b in zip(p, d)]
            if _dot(res(q), res(q)) <= _dot(r, r) or max(map(abs, d)) < 1e-7:
                p, lam = q, lam / 10
            else:
                lam *= 10
            if max(map(abs, d)) < 1e-13:
                break
        J, r = list(zip(*jac(p))), res(p)
        H = [[_dot(a, b) for b in J] for a in J]
        rss = _dot(r, r)
        return [{"amplitude": p[0], "frequency": p[1], "phase": p[2], "rss": rss,
                 "se_frequency": sqrt(rss / (len(x) - 3) * _solve(H, [0, 1, 0])[1])}]
    if method == "golub_welsch_gauss_hermite_lognormal":
        def he(n, t):
            a, b = 1.0, t
            for k in range(1, n):
                a, b = b, t * b - k * a
            return b, a
        nodes = []
        grid = [-6 + 0.0937 * i for i in range(130)]
        for lo, hi in zip(grid, grid[1:]):
            if he(7, lo)[0] * he(7, hi)[0] < 0:
                for _ in range(80):
                    m = (lo + hi) / 2
                    if he(7, lo)[0] * he(7, m)[0] <= 0:
                        hi = m
                    else:
                        lo = m
                nodes.append((lo + hi) / 2)
        W = [5040 / (49 * he(7, t)[1] ** 2) for t in nodes]
        out = []
        for row in rows:
            mu, s, c0 = float(row["mu"]), float(row["sigma"]), float(row["threshold"])
            g = [exp(mu + s * t) / (exp(mu + s * t) + c0) for t in nodes]
            m = _dot(W, g)
            out.append({"variable": int(row["variable"]), "mean": m, "variance": fsum(w * (v - m) ** 2 for w, v in zip(W, g)),
                        "largest_node": nodes[-1], "largest_node_weight": W[-1]})
        return out
    if method == "polynomial_chaos_hermite_projection":
        out = []
        for row in rows:
            a, b, cc = float(row["a"]), float(row["b"]), float(row["c"])
            y = [exp(a * a / 2) * a ** k for k in range(5)]
            y[0] += b
            y[2] += 2 * b
            y[1] += cc * exp(-0.5)
            y[3] -= cc * exp(-0.5)
            fact = [1, 1, 2, 6, 24]
            y = [v / f for v, f in zip(y, fact)]
            d = {"model": int(row["model"])}
            d.update({f"y{k}": y[k] for k in range(5)})
            d["truncated_variance"] = fsum(fact[k] * y[k] ** 2 for k in range(1, 5))
            out.append(d)
        return out
    raise KeyError(method)
