"""Synthetic cases grounded in numerical cells: iterated maps, Lorenz, distributions, responses."""
import cmath
from math import atan, acos, cos, sin, exp, log, sqrt, pi, erf, erfc, lgamma, fsum

CASES = {}
INPUTS = {}


def case(name, nb, cell, csv, question, why):
    INPUTS[name] = csv.strip() + "\n"
    CASES[name] = {"data": "synthetic", "input": name, "notebook": nb, "cell": cell,
                   "question": question, "why": why}


case("mandelbrot_exterior_distance_estimate", "20430", 1,
     "id,cre,cim\n1,0.5,0.5\n2,-0.75,0.2\n3,0.3,0.0\n4,-1.0,0.0\n5,-1.8,0.1\n6,0.0,1.1\n7,-0.1,0.9\n8,0.36,0.36",
     "Each row is a parameter c = cre + i*cim of the Mandelbrot map z <- z^2 + c. Compute the exterior distance estimate. Start z=0, dz=0. For n=1..200 update dz <- 2*z*dz + 1 using the old z, then z <- z^2 + c; stop at the first n with |z| > 1000000. If the orbit escapes: escaped=1, iterations=n, distance = |z|*ln|z|/|dz|. Otherwise escaped=0, iterations=200, distance=0. Output one row per input row in input order with keys id (integer), escaped (integer), iterations (integer), distance (number).",
     "Derivative-propagating estimate of the distance from a parameter to the Mandelbrot set.")

case("mandelbrot_smooth_escape_potential", "20430", 1,
     "id,cre,cim\n1,0.4,0.4\n2,-0.8,0.3\n3,0.26,0.0\n4,1.0,1.0\n5,-2.1,0.0\n6,0.1,0.8\n7,-1.5,0.2\n8,0.45,-0.2",
     "For each c = cre + i*cim iterate z <- z^2 + c from z=0, counting n=1,2,... until |z| > 256 (at most 1000 iterations; every row escapes). Report the escape iteration n, the continuous (normalized) iteration count nu = n + 1 - log2(ln|z_n|/ln 2), and the Douady-Hubbard potential estimate G = ln|z_n| / 2^n. Output rows in input order with keys id (integer), iterations (integer), smooth_count (number), potential (number).",
     "Continuous potential-theoretic escape measure instead of integer escape time.")

case("mandelbrot_component_nucleus_newton", "20430", 1,
     "id,period,guess_re,guess_im\n1,2,-0.9,0.05\n2,3,-0.1,0.8\n3,3,-1.7,0.02\n4,4,-1.3,0.01\n5,4,0.3,0.55\n6,4,-0.15,1.0\n7,5,-0.5,0.55",
     "Locate nuclei of Mandelbrot hyperbolic components. For period p, F(c)=z_p where z_0=0 and z_{k+1}=z_k^2+c; its derivative follows d_0=0, d_{k+1}=2*z_k*d_k+1. Run complex Newton iteration c <- c - F(c)/d_p(c) from the guess until the step modulus is below 1e-14 or 60 iterations. Then report the modulus |c| and the derivative modulus |d_p(c)| at the converged c. Output rows in input order with keys id (integer), nucleus_re, nucleus_im, modulus, derivative_modulus (numbers).",
     "Newton solution of the superattracting-parameter polynomial of the complex quadratic family.")

case("logistic_ulam_invariant_density", "20430", 1,
     "growth\n3.7\n3.8\n4.0",
     "Approximate the invariant density of the logistic map f(x)=r*x*(1-x) for each growth r by Ulam's method with 8 equal cells I_j=[j/8,(j+1)/8], j=0..7. Transition P[i][j] = length{x in I_i : f(x) in I_j} / (1/8), computed exactly from the inverse branches x=0.5 -/+ sqrt(0.25 - y/r) (for y >= r/4 both inverse branches equal 0.5). Find the stationary row vector m (m=mP, sum 1) by starting uniform and applying m <- mP 5000 times, renormalizing the sum each time. The density in cell j is 8*m_j. Output rows ordered by input row then cell, with keys growth (number), cell (integer 0..7), density (number).",
     "Transfer-operator (Ulam) discretization yields the statistical steady state of a chaotic map.")

case("logistic_periodic_orbit_multiplier", "20473", 1,
     "id,growth,period,guess\n1,2.8,1,0.6\n2,3.2,2,0.5\n3,3.5,4,0.38\n4,3.5,2,0.43\n5,3.835,3,0.15\n6,3.835,3,0.17\n7,3.7,1,0.7",
     "For the logistic map f(x)=r*x*(1-x), solve g(x)=f^p(x)-x=0 by Newton iteration from the guess, with g'(x) = product over the p orbit points of r*(1-2*x_k), minus 1. Stop when |step|<1e-14 or after 60 iterations. At the root compute the Floquet multiplier (product of r*(1-2*x_k) along the orbit), the per-iterate Lyapunov value ln|multiplier|/p, and stable=1 if |multiplier|<1 else 0. Output rows in input order with keys id (integer), point (number, converged x), multiplier, exponent (numbers), stable (integer).",
     "Linear stability of periodic orbits, including unstable ones that forward iteration cannot show.")

case("logistic_lap_number_topological_entropy", "20473", 1,
     "growth\n2.8\n3.2\n3.5\n3.7\n3.9\n4.0",
     "Estimate the topological entropy of the logistic map f(x)=r*x*(1-x) on [0,1] by the Misiurewicz-Szlenk lap number of f^12. The turning points of f^12 are the distinct points x with f^k(x)=0.5 for some k in 0..11. Build them by backward iteration: level 0 is {0.5}; each level k+1 contains 0.5 -/+ sqrt(0.25 - y/r) for every y of level k with y < r/4. Levels do not overlap for these inputs except that repeated points must be counted once (treat points closer than 1e-12 as identical). laps = 1 + number of distinct turning points; entropy = ln(laps)/12. Output rows in input order with keys growth (number), laps (integer), entropy (number).",
     "Lap-number growth measures orbit complexity combinatorially, independent of trajectory averaging.")


def lz(s, x, rho, beta):
    return [s * (x[1] - x[0]), x[0] * (rho - x[2]) - x[1], x[0] * x[1] - beta * x[2]]


def rk4(f, y, h):
    k1 = f(y)
    k2 = f([a + h / 2 * b for a, b in zip(y, k1)])
    k3 = f([a + h / 2 * b for a, b in zip(y, k2)])
    k4 = f([a + h * b for a, b in zip(y, k3)])
    return [a + h / 6 * (b + 2 * c + 2 * d + e) for a, b, c, d, e in zip(y, k1, k2, k3, k4)]


def tangent(s, rho, beta, m):
    def f(y):
        x, yy, z = y[:3]
        out = lz(s, y[:3], rho, beta)
        for j in range(m):
            u, v, w = y[3 + 3 * j:6 + 3 * j]
            out += [s * (v - u), (rho - z) * u - v - x * w, yy * u + x * v - beta * w]
        return out
    return f


case("lorenz_benettin_largest_exponent", "20434", 1,
     "id,rho,x0,y0,z0\n1,28,-10,-7,35\n2,28,1,1,20\n3,15,5,5,15\n4,35,-5,-8,30\n5,10,2,3,8",
     "Estimate the largest Lyapunov exponent of the Lorenz system (sigma=10, beta=8/3, rho per row) by the Benettin renormalization method. Integrate the state together with one tangent vector obeying the variational equation, using classical RK4 with h=0.01 on the joint 6-vector, from the row's initial state and tangent (1,0,0). Take 600 steps; after every 10 steps record ln of the tangent Euclidean norm and rescale the tangent to norm 1. exponent = sum of the logs / 6.0. Output rows in input order with keys id (integer), exponent (number), final_x (number).",
     "Tangent-space renormalization quantifies sensitivity of the flow.")

case("lorenz_routh_hurwitz_hopf_threshold", "20434", 1,
     "id,sigma,beta,rho\n1,10,2.6666666666666665,28\n2,10,2.6666666666666665,20\n3,16,4,45.92\n4,10,1,15\n5,14,2,30\n6,6,1.5,12",
     "For the Lorenz system apply the Routh-Hurwitz criterion at the nontrivial equilibria x=y=+/-sqrt(beta*(rho-1)), z=rho-1. Write the Jacobian characteristic polynomial as l^3 + a2*l^2 + a1*l + a0. Report a2, a1, a0, the Hurwitz margin a2*a1-a0, stable=1 if all a_i>0 and margin>0 else 0, the critical Hopf value rho_H of rho (same sigma, beta; every row has sigma>beta+1) at which the margin vanishes, and the angular frequency sqrt(a1) evaluated at rho=rho_H. Output rows in input order with keys id (integer), a2, a1, a0, margin (numbers), stable (integer), rho_hopf, hopf_frequency (numbers).",
     "Algebraic stability boundary and onset frequency of the subcritical Hopf bifurcation.")

case("lorenz_taylor_series_integrator", "20434", 1,
     "id,x0,y0,z0,steps\n1,-10,-7,35,25\n2,-10,-7,35,50\n3,1,1,1,50\n4,5,5,25,40\n5,-3,2,20,60",
     "Integrate the Lorenz system (sigma=10, rho=28, beta=8/3) with a fixed-order Taylor series method of order 10 and step h=0.01. At each step set the order-0 coefficients to the state and build X[k+1]=sigma*(Y[k]-X[k])/(k+1), Y[k+1]=(rho*X[k]-Y[k]-sum_{j=0..k} X[j]*Z[k-j])/(k+1), Z[k+1]=(sum_{j=0..k} X[j]*Y[k-j]-beta*Z[k])/(k+1) for k=0..9, then advance each variable by sum_{k=0..10} coefficient*h^k. Output rows in input order with keys id (integer), x, y, z (numbers) after the row's number of steps.",
     "Recursive automatic Taylor coefficients give a high-order one-step integrator.")

case("lorenz_kaplan_yorke_qr_spectrum", "20476", 1,
     "id,rho,x0,y0,z0\n1,28,-10,-7,35\n2,28,3,4,22\n3,40,-8,-8,40\n4,32,1,2,25",
     "Compute the finite-time Lyapunov spectrum of the Lorenz system (sigma=10, beta=8/3) by the QR method and the Kaplan-Yorke dimension. Integrate state plus three tangent vectors (initially the identity columns) with classical RK4, h=0.005, 1000 steps. After every 10 steps apply modified Gram-Schmidt to the tangent vectors in order, add ln of each norm (diagonal of R) to its accumulator, and continue with the orthonormal vectors. exponent_i = accumulator_i/5.0 in column order. With j the largest index such that the sum of the first j exponents is >= 0, dimension = j + (that sum)/|exponent_{j+1}| (for these inputs 1<=j<3). Output rows in input order with keys id (integer), lambda1, lambda2, lambda3, dimension (numbers).",
     "Full Lyapunov spectrum and attractor fractal dimension.")

case("lorenz_implicit_midpoint_newton", "20476", 1,
     "id,x0,y0,z0,h,steps\n1,-10,-7,35,0.01,100\n2,-10,-7,35,0.02,50\n3,1,1,1,0.02,60\n4,6,8,27,0.015,80",
     "Integrate the Lorenz system (sigma=10, rho=28, beta=8/3) with the implicit midpoint rule y_new = y + h*f((y+y_new)/2). Solve each step by Newton's method with the exact Jacobian, initial guess y, until the maximum absolute update is below 1e-13 (at most 30 iterations). Output rows in input order with keys id (integer), x, y, z (numbers) after the given steps.",
     "A symmetric A-stable implicit Runge-Kutta scheme applied to the attractor.")


def traj(x, h, n):
    out = [x]
    for _ in range(n):
        x = rk4(lambda v: lz(10.0, v, 28.0, 8 / 3), x, h)
        out.append(x)
    return out


_pts = ["x,y,z,dx,dy,dz"]
for p in traj([-10.0, -7.0, 35.0], 0.01, 200)[::10]:
    p = [round(v, 3) for v in p]
    d = lz(10.0, p, 28.0, 8 / 3)
    d = [round(v + 0.05 * sin(7 * p[0] + 3 * i), 4) for i, v in enumerate(d)]
    _pts.append(",".join(map(str, p + d)))
case("lorenz_sindy_sequential_thresholding", "20476", 1, "\n".join(_pts),
     "The rows are states (x,y,z) of a Lorenz-type system with noisy time derivatives (dx,dy,dz). Recover the equations by SINDy with sequentially thresholded least squares. Library columns in order: 1, x, y, z, x^2, x*y, x*z, y^2, y*z, z^2 (no scaling or centering). For each derivative: fit ordinary least squares on all columns; then repeat 10 times: set coefficients with absolute value < 0.5 to zero and refit ordinary least squares using only the remaining columns. Output one row per nonzero coefficient, ordered by equation (dx, dy, dz) then library order, with keys equation (string dx/dy/dz), term (string, exactly as listed above), coefficient (number).",
     "Sparse regression discovers governing equations from state-derivative data.")


def solve(a, b):
    n = len(b)
    m = [list(r) + [v] for r, v in zip(a, b)]
    for c in range(n):
        p = max(range(c, n), key=lambda r: abs(m[r][c]))
        m[c], m[p] = m[p], m[c]
        for r in range(c + 1, n):
            f = m[r][c] / m[c][c]
            m[r] = [u - f * v for u, v in zip(m[r], m[c])]
    x = [0.0] * n
    for i in range(n - 1, -1, -1):
        x[i] = (m[i][n] - fsum(m[i][j] * x[j] for j in range(i + 1, n))) / m[i][i]
    return x


def lstsq(X, y):
    """Householder QR least squares."""
    A = [list(r) + [v] for r, v in zip(X, y)]
    n, k = len(A), len(X[0])
    for c in range(k):
        nr = sqrt(fsum(A[i][c] ** 2 for i in range(c, n)))
        al = -nr if A[c][c] >= 0 else nr
        v = [A[i][c] for i in range(c, n)]
        v[0] -= al
        vv = fsum(t * t for t in v)
        for j in range(c, k + 1):
            f = 2 * fsum(v[i - c] * A[i][j] for i in range(c, n)) / vv
            for i in range(c, n):
                A[i][j] -= f * v[i - c]
    x = [0.0] * k
    for i in range(k - 1, -1, -1):
        x[i] = (A[i][k] - fsum(A[i][j] * x[j] for j in range(i + 1, k))) / A[i][i]
    return x


case("weibull_median_rank_regression", "20501", 1,
     "value\n0.42\n1.31\n0.87\n2.05\n0.19\n1.02\n0.66\n1.58\n0.93\n2.71\n0.55\n1.17\n0.31\n1.84\n0.76",
     "Fit a two-parameter Weibull distribution by median rank regression on the probability plot. Sort the values ascending, give rank i=1..n the Benard median rank F_i=(i-0.3)/(n+0.4), and regress Y=ln(-ln(1-F_i)) on X=ln(value) by ordinary least squares with intercept (Y on X). shape = slope, scale = exp(-intercept/slope). Also report r_squared of that line. Output one row with keys shape, scale, r_squared (numbers).",
     "Linearized quantile-based estimation of Weibull parameters.")

case("gamma_minka_generalized_newton_ml", "20501", 1,
     "value\n1.9\n0.4\n3.2\n5.1\n0.9\n2.4\n7.8\n1.3\n2.9\n0.7\n4.0\n1.6\n3.6\n0.2\n2.1\n6.2",
     "Compute the maximum likelihood shape k and scale theta of a gamma distribution (location 0). Let s = ln(mean(x)) - mean(ln x). Initialize k=(3-s+sqrt((s-3)^2+24*s))/(12*s) and iterate Minka's generalized Newton update 1/k_new = 1/k + (mean(ln x) - ln(mean x) + ln k - digamma(k)) / (k^2*(1/k - trigamma(k))) to convergence (relative change below 1e-14). theta = mean(x)/k. digamma and trigamma must be accurate to 1e-13. Also report the maximized total log likelihood. Output one row with keys shape, scale, log_likelihood (numbers).",
     "Fast fixed-point maximum likelihood for the gamma shape.")

case("lognormal_finney_umvu_mean", "20501", 1,
     "value\n0.71\n1.45\n0.93\n2.30\n0.55\n1.08\n0.82\n1.77\n3.10\n0.64\n1.21\n0.98",
     "Assume the values are lognormal. With y=ln x, n values, ybar the mean of y and s2 the sample variance with denominator n-1, compute Finney's uniformly minimum variance unbiased estimator of the lognormal mean: exp(ybar)*g(s2/2), where g(t) = 1 + (n-1)*t/n + sum_{k>=2} (n-1)^(2k-1) * t^k / (n^k * (n+1)*(n+3)*...*(n+2k-3) * k!). Sum until a term is below 1e-17. Also report the plug-in ML estimate exp(ybar + s2*(n-1)/(2n)). Output one row with keys umvu_mean, ml_mean (numbers).",
     "Exact unbiased back-transformation for lognormal means.")
case("cramer_von_mises_specified_normal", "20501", 1,
     "value\n-0.61\n0.12\n0.45\n-0.08\n0.93\n-0.33\n0.27\n1.10\n-0.95\n0.05\n0.58\n-0.19\n0.71\n0.36\n-0.47\n0.22",
     "Test the sample against the fully specified normal distribution with mu=0 and sigma=0.5 (no parameters estimated) with the Cramer-von Mises statistic W2 = 1/(12n) + sum_i (F(x_(i)) - (2i-1)/(2n))^2 over the ascending order statistics, with F the normal CDF via erf. Also report Stephens' modified statistic (W2 - 0.4/n + 0.6/n^2)*(1 + 1/n). Output one row with keys w2, w2_modified (numbers).",
     "Integrated squared EDF discrepancy from a theoretical CDF.")


def digamma(x):
    r = 0.0
    while x < 12:
        r -= 1 / x
        x += 1
    f = 1 / (x * x)
    return r + log(x) - 0.5 / x - f * (1 / 12 - f * (1 / 120 - f * (1 / 252 - f * (1 / 240 - f * (1 / 132 - f * 691 / 32760)))))


def trigamma(x):
    r = 0.0
    while x < 12:
        r += 1 / (x * x)
        x += 1
    f = 1 / (x * x)
    return r + 1 / x + f / 2 + f / x * (1 / 6 - f * (1 / 30 - f * (1 / 42 - f * (1 / 30 - f * (5 / 66 - f * 691 / 2730)))))


case("polder_leakage_response_functions", "22860", 8,
     "id,gain,a,b,time\n1,1.0,100,1.0,5\n2,1.0,100,1.0,50\n3,1.0,100,1.0,200\n4,2.5,40,0.25,10\n5,2.5,40,0.25,80\n6,0.8,300,4.0,30\n7,0.8,300,4.0,150",
     "Evaluate a Polder leaky-aquifer response to a step in boundary water level at each time t in days, with parameters gain A, a and b. With u=sqrt(t/a) and q=sqrt(b), the step response is S(t) = (A/2)*( exp(2q)*erfc(q/u + u) + exp(-2q)*erfc(q/u - u) ), which tends to A*exp(-2q) for large t. Report S(t), the one-day block response B(t)=S(t)-S(t-1) (all t>1), and the fraction S(t)/(A*exp(-2q)). Output rows in input order with keys id (integer), step, block, fraction (numbers).",
     "Leaky-aquifer analytical response to a boundary water-level change.")
_stress = [3, 0, 0, 5, 1, 0, 0, 0, 8, 2, 0, 0, 4, 0, 0, 0, 0, 6, 0, 1, 0, 0, 7, 0, 0, 0, 2, 0, 0, 0]
_heads, _h = [], 0.0
for i, r in enumerate(_stress):
    _h = _h * exp(-1 / 6) + 0.4 * 6 * (1 - exp(-1 / 6)) * r
    _heads.append(round(12 + _h + 0.08 * sin(2.3 * i), 3))
case("exponential_response_variable_projection_fit", "22860", 8,
     "day,recharge,head\n" + "\n".join(f"{i},{r},{h}" for i, (r, h) in enumerate(zip(_stress, _heads))),
     "Calibrate a transfer-function noise-free groundwater model with exponential response: head_t = d + A*c_t(a), where c_t(a)=sum_{k=0..t} (exp(-k/a) - exp(-(k+1)/a))*recharge_{t-k} (zero recharge before day 0). Use least squares over all days with variable projection: for fixed a, obtain d and A by ordinary linear regression; minimize the resulting residual sum of squares over a in [1,30] to full double precision (the profile is unimodal), locating the minimizer by solving for the zero of its derivative rather than relying on flat function values: d SSE/da = -2*A*sum_t resid_t * dc_t/da. Output one row with keys a, gain, base, sse (numbers).",
     "Separable nonlinear least squares for impulse-response calibration.")

case("four_parameter_response_step_quadrature", "22860", 8,
     "id,n,a,b,time\n1,1.5,10,1,5\n2,1.5,10,1,20\n3,2.0,15,2,40\n4,0.5,30,1,10\n5,3.0,5,0.5,25\n6,1.0,20,3,60",
     "Pastas' four-parameter response has impulse shape theta(t) = t^(n-1)*exp(-t/a - a*b/t), t>0. For each row compute the normalized step value S(time) = integral_0^time theta / integral_0^infinity theta, accurate to 1e-11 relative (for example by substituting t=exp(v) and using a fine trapezoidal rule or adaptive quadrature). Also report the mean response time of theta over (0,infinity), integral t*theta / integral theta. Output rows in input order with keys id (integer), step_fraction, mean_time (numbers).",
     "Generalized inverse Gaussian shaped response evaluated by quadrature.")

case("dragon_lsystem_perron_frobenius_growth", "20493", 1,
     "iterations\n4\n7\n10\n13\n16\n24",
     "The dragon-curve L-system has axiom FX and productions X -> X+YF+ and Y -> -FX-Y (F, +, - unchanged). Without building strings, use the substitution (incidence) matrix on symbol counts to obtain, after each number of iterations, the counts of F, X, Y, plus and minus signs, the total string length, and the ratio length(n)/length(n-1). Output rows in input order with keys iterations, forward_count, x_count, y_count, plus_count, minus_count, length (integers), growth_ratio (number).",
     "Matrix analysis of a substitution system gives its asymptotic growth rate.")

case("dragon_curve_box_counting_dimension", "20493", 1,
     "iterations,box\n12,1\n12,2\n12,4\n12,8\n12,16",
     "Generate the dragon-curve L-system (axiom FX; X -> X+YF+, Y -> -FX-Y) for the given iterations. A turtle starts at (0,0) heading 0 degrees; F moves one unit, + turns by -90 degrees, - turns by +90 degrees, X and Y do nothing. Use exact integer coordinates. Take the midpoints of all unit segments and, for each box side s, count distinct boxes (floor((mx+0.25)/s), floor((my+0.25)/s)). Estimate the box-counting dimension as minus the least-squares slope (with intercept) of ln(count) on ln(s). Output one row per box size in input order with keys box (integer), occupied (integer), dimension (number, the same fitted value on every row).",
     "Scaling of occupied boxes quantifies the space-filling character of the curve.")


_fm = [sin(2 * pi * 40 * i / 2000 + 1.0 * sin(2 * pi * 20 * i / 2000)) for i in range(40)]
case("teager_kaiser_desa2_demodulation", "20511", 1,
     "n,signal\n" + "\n".join(f"{i},{v:.10f}" for i, v in enumerate(_fm)),
     "The signal is a frequency-modulated sinusoid sampled at 2000 Hz. Demodulate it with the DESA-2 energy separation algorithm. Teager-Kaiser operator: Psi[x](n)=x(n)^2 - x(n-1)*x(n+1). Let y(n)=x(n+1)-x(n-1). Omega(n)=0.5*arccos(1 - Psi[y](n)/(2*Psi[x](n))), frequency_hz=Omega*2000/(2*pi), amplitude=2*Psi[x](n)/sqrt(Psi[y](n)). Apply no smoothing. Output rows for n = 4, 8, 12, 16, 20, 24, 28, 32 with keys n (integer), frequency_hz, amplitude (numbers).",
     "Nonlinear energy operator estimates instantaneous frequency and amplitude from five samples.")

case("complex_step_derivative_gradient", "21573", 4,
     "id,x,y,z\n1,0.5,1.0,0.3\n2,-1.2,0.4,2.0\n3,2.5,-1.0,-0.7\n4,0.1,3.0,1.4\n5,-3.0,0.0,4.0",
     "For f(x,y,z) = x^2 + 2*y + sin(z), compute the gradient at each point by the complex-step method, df/dv = Im f(v + i*h)/h with h=1e-20 in one variable at a time. For comparison also compute the forward-difference estimate of df/dz with step 0.001 and its absolute error against the complex-step value. Output rows in input order with keys id (integer), dfdx, dfdy, dfdz, forward_dfdz_error (numbers).",
     "Subtraction-free numerical differentiation to machine precision.")


def reference(method, rows):
    F = [{k: (v if k in ("equation",) else float(v)) for k, v in r.items()} for r in rows]
    out = []
    if method.startswith("mandelbrot"):
        for r in F:
            i = int(r["id"])
            if method == "mandelbrot_component_nucleus_newton":
                c = complex(r["guess_re"], r["guess_im"])
                p = int(r["period"])

                def ev(c):
                    z = d = 0j
                    for _ in range(p):
                        d = 2 * z * d + 1
                        z = z * z + c
                    return z, d
                for _ in range(60):
                    z, d = ev(c)
                    s = z / d
                    c -= s
                    if abs(s) < 1e-14:
                        break
                out.append({"id": i, "nucleus_re": c.real, "nucleus_im": c.imag, "modulus": abs(c), "derivative_modulus": abs(ev(c)[1])})
                continue
            c = complex(r["cre"], r["cim"])
            z = d = 0j
            esc = 0
            dist = method.endswith("estimate")
            for n in range(1, (200 if dist else 1000) + 1):
                d = 2 * z * d + 1 if dist else 0j
                z = z * z + c
                if abs(z) > (1e6 if dist else 256):
                    esc = 1
                    break
            if dist:
                out.append({"id": i, "escaped": esc, "iterations": n, "distance": abs(z) * log(abs(z)) / abs(d) if esc else 0.0})
            else:
                out.append({"id": i, "iterations": n, "smooth_count": n + 1 - log(log(abs(z)) / log(2)) / log(2), "potential": log(abs(z)) / 2 ** n})
    elif method == "logistic_ulam_invariant_density":
        for row in F:
            r = row["growth"]

            def inv(y):
                s = sqrt(max(0.0, 0.25 - y / r))
                return 0.5 - s, 0.5 + s

            def ov(a, b, c, d):
                return max(0.0, min(b, d) - max(a, c))
            P = []
            for i in range(8):
                line = []
                for j in range(8):
                    a, b = inv(j / 8)
                    c, d = inv((j + 1) / 8)
                    line.append(8 * (ov(i / 8, (i + 1) / 8, a, c) + ov(i / 8, (i + 1) / 8, d, b)))
                P.append(line)
            m = [0.125] * 8
            for _ in range(5000):
                m = [fsum(m[i] * P[i][j] for i in range(8)) for j in range(8)]
                t = fsum(m)
                m = [v / t for v in m]
            out += [{"growth": r, "cell": j, "density": 8 * m[j]} for j in range(8)]
    elif method == "logistic_periodic_orbit_multiplier":
        for row in F:
            r, p, x = row["growth"], int(row["period"]), row["guess"]

            def ev(x):
                m = 1.0
                for _ in range(p):
                    m *= r * (1 - 2 * x)
                    x = r * x * (1 - x)
                return x, m
            for _ in range(60):
                v, m = ev(x)
                s = (v - x) / (m - 1)
                x -= s
                if abs(s) < 1e-14:
                    break
            m = ev(x)[1]
            out.append({"id": int(row["id"]), "point": x, "multiplier": m, "exponent": log(abs(m)) / p, "stable": int(abs(m) < 1)})
    elif method == "logistic_lap_number_topological_entropy":
        for row in F:
            r = row["growth"]
            level, pts = [0.5], [0.5]
            for _ in range(11):
                level = [v for y in level if y < r / 4 for v in (0.5 - sqrt(.25 - y / r), 0.5 + sqrt(.25 - y / r))]
                pts += level
            pts.sort()
            n = 1 + sum(b - a >= 1e-12 for a, b in zip(pts, pts[1:]))
            out.append({"growth": r, "laps": n + 1, "entropy": log(n + 1) / 12})
    elif method == "lorenz_benettin_largest_exponent":
        for r in F:
            f = tangent(10.0, r["rho"], 8 / 3, 1)
            y = [r["x0"], r["y0"], r["z0"], 1.0, 0.0, 0.0]
            s = []
            for k in range(1, 601):
                y = rk4(f, y, 0.01)
                if k % 10 == 0:
                    n = sqrt(sum(v * v for v in y[3:]))
                    s.append(log(n))
                    y[3:] = [v / n for v in y[3:]]
            out.append({"id": int(r["id"]), "exponent": fsum(s) / 6.0, "final_x": y[0]})
    elif method == "lorenz_routh_hurwitz_hopf_threshold":
        for r in F:
            s, b, p = r["sigma"], r["beta"], r["rho"]
            a2, a1, a0 = s + b + 1, b * (s + p), 2 * s * b * (p - 1)
            rh = s * (s + b + 3) / (s - b - 1)
            out.append({"id": int(r["id"]), "a2": a2, "a1": a1, "a0": a0, "margin": a2 * a1 - a0,
                        "stable": int(a0 > 0 and a2 * a1 - a0 > 0), "rho_hopf": rh, "hopf_frequency": sqrt(b * (s + rh))})
    elif method == "lorenz_taylor_series_integrator":
        for r in F:
            v = [r["x0"], r["y0"], r["z0"]]
            for _ in range(int(r["steps"])):
                X, Y, Z = [v[0]], [v[1]], [v[2]]
                for k in range(10):
                    xz = sum(X[j] * Z[k - j] for j in range(k + 1))
                    xy = sum(X[j] * Y[k - j] for j in range(k + 1))
                    X.append(10 * (Y[k] - X[k]) / (k + 1))
                    Y.append((28 * X[k] - Y[k] - xz) / (k + 1))
                    Z.append((xy - 8 / 3 * Z[k]) / (k + 1))
                v = [fsum(c * 0.01 ** k for k, c in enumerate(C)) for C in (X, Y, Z)]
            out.append({"id": int(r["id"]), "x": v[0], "y": v[1], "z": v[2]})
    elif method == "lorenz_kaplan_yorke_qr_spectrum":
        for r in F:
            f = tangent(10.0, r["rho"], 8 / 3, 3)
            y = [r["x0"], r["y0"], r["z0"], 1.0, 0, 0, 0, 1.0, 0, 0, 0, 1.0]
            acc = [0.0] * 3
            for k in range(1, 1001):
                y = rk4(f, y, 0.005)
                if k % 10 == 0:
                    Q = []
                    for j in range(3):
                        v = y[3 + 3 * j:6 + 3 * j]
                        for q in Q:
                            d = sum(a * b for a, b in zip(q, v))
                            v = [a - d * b for a, b in zip(v, q)]
                        n = sqrt(sum(a * a for a in v))
                        acc[j] += log(n)
                        Q.append([a / n for a in v])
                    y[3:] = [a for q in Q for a in q]
            l = [a / 5.0 for a in acc]
            j = max(j for j in range(1, 4) if sum(l[:j]) >= 0)
            out.append({"id": int(r["id"]), "lambda1": l[0], "lambda2": l[1], "lambda3": l[2], "dimension": j + sum(l[:j]) / abs(l[j])})
    elif method == "lorenz_implicit_midpoint_newton":
        for r in F:
            y = [r["x0"], r["y0"], r["z0"]]
            h = r["h"]
            for _ in range(int(r["steps"])):
                w = y[:]
                for _ in range(30):
                    m = [(a + b) / 2 for a, b in zip(y, w)]
                    f = lz(10.0, m, 28.0, 8 / 3)
                    G = [w[i] - y[i] - h * f[i] for i in range(3)]
                    J = [[-10, 10, 0], [28 - m[2], -1, -m[0]], [m[1], m[0], -8 / 3]]
                    A = [[(i == j) - h / 2 * J[i][j] for j in range(3)] for i in range(3)]
                    d = solve(A, G)
                    w = [a - b for a, b in zip(w, d)]
                    if max(map(abs, d)) < 1e-13:
                        break
                y = w
            out.append({"id": int(r["id"]), "x": y[0], "y": y[1], "z": y[2]})
    elif method == "lorenz_sindy_sequential_thresholding":
        names = ["1", "x", "y", "z", "x^2", "x*y", "x*z", "y^2", "y*z", "z^2"]
        X = []
        for r in F:
            x, y, z = r["x"], r["y"], r["z"]
            X.append([1.0, x, y, z, x * x, x * y, x * z, y * y, y * z, z * z])
        for eq in ("dx", "dy", "dz"):
            t = [r[eq] for r in F]
            c = lstsq(X, t)
            for _ in range(10):
                act = [j for j in range(10) if abs(c[j]) >= 0.5]
                b = lstsq([[row[j] for j in act] for row in X], t)
                c = [0.0] * 10
                for j, v in zip(act, b):
                    c[j] = v
            out += [{"equation": eq, "term": names[j], "coefficient": c[j]} for j in range(10) if c[j] != 0]
    elif method == "weibull_median_rank_regression":
        v = sorted(r["value"] for r in F)
        n = len(v)
        x = [log(a) for a in v]
        y = [log(-log(1 - (i + 0.7) / (n + 0.4))) for i in range(n)]
        mx, my = fsum(x) / n, fsum(y) / n
        sxx = fsum((a - mx) ** 2 for a in x)
        sxy = fsum((a - mx) * (b - my) for a, b in zip(x, y))
        syy = fsum((b - my) ** 2 for b in y)
        k = sxy / sxx
        out = [{"shape": k, "scale": exp(-(my - k * mx) / k), "r_squared": sxy * sxy / sxx / syy}]
    elif method == "gamma_minka_generalized_newton_ml":
        v = [r["value"] for r in F]
        n = len(v)
        m = fsum(v) / n
        ml = fsum(map(log, v)) / n
        s = log(m) - ml
        k = (3 - s + sqrt((s - 3) ** 2 + 24 * s)) / (12 * s)
        for _ in range(100):
            new = 1 / (1 / k + (ml - log(m) + log(k) - digamma(k)) / (k * k * (1 / k - trigamma(k))))
            done = abs(new - k) < 1e-14 * k
            k = new
            if done:
                break
        th = m / k
        out = [{"shape": k, "scale": th, "log_likelihood": n * ((k - 1) * ml - m / th - k * log(th) - lgamma(k))}]
    elif method == "lognormal_finney_umvu_mean":
        y = [log(r["value"]) for r in F]
        n = len(y)
        m = fsum(y) / n
        s2 = fsum((a - m) ** 2 for a in y) / (n - 1)
        t = s2 / 2
        term = (n - 1) * t / n
        g = 1 + term
        k = 2
        while abs(term) > 1e-17:
            if k == 2:
                term = (n - 1) ** 3 * t * t / (n * n * (n + 1) * 2)
            else:
                term *= (n - 1) ** 2 * t / (n * (n + 2 * k - 3) * k)
            g += term
            k += 1
        out = [{"umvu_mean": exp(m) * g, "ml_mean": exp(m + s2 * (n - 1) / (2 * n))}]
    elif method == "cramer_von_mises_specified_normal":
        v = sorted(r["value"] for r in F)
        n = len(v)
        w = 1 / (12 * n) + fsum(((1 + erf(a / (0.5 * sqrt(2)))) / 2 - (2 * i + 1) / (2 * n)) ** 2 for i, a in enumerate(v))
        out = [{"w2": w, "w2_modified": (w - 0.4 / n + 0.6 / n ** 2) * (1 + 1 / n)}]
    elif method == "polder_leakage_response_functions":
        for r in F:
            A, a, q = r["gain"], r["a"], sqrt(r["b"])

            def S(t):
                u = sqrt(t / a)
                return A / 2 * (exp(2 * q) * erfc(q / u + u) + exp(-2 * q) * erfc(q / u - u))
            t = r["time"]
            out.append({"id": int(r["id"]), "step": S(t), "block": S(t) - S(t - 1), "fraction": S(t) / (A * exp(-2 * q))})
    elif method == "exponential_response_variable_projection_fit":
        P = [r["recharge"] for r in F]
        h = [r["head"] for r in F]
        n = len(h)

        def ev(a):
            c = [fsum((exp(-k / a) - exp(-(k + 1) / a)) * P[t - k] for k in range(t + 1)) for t in range(n)]
            dc = [fsum((k * exp(-k / a) - (k + 1) * exp(-(k + 1) / a)) / a ** 2 * P[t - k] for k in range(t + 1)) for t in range(n)]
            mc, mh = fsum(c) / n, fsum(h) / n
            g = fsum((x - mc) * (y - mh) for x, y in zip(c, h)) / fsum((x - mc) ** 2 for x in c)
            d = mh - g * mc
            res = [y - d - g * x for x, y in zip(c, h)]
            return -2 * g * fsum(e * x for e, x in zip(res, dc)), g, d, fsum(e * e for e in res)
        lo, hi = 1.0, 30.0
        for _ in range(60):
            mid = (lo + hi) / 2
            if ev(mid)[0] < 0:
                lo = mid
            else:
                hi = mid
        a = (lo + hi) / 2
        _, g, d, s = ev(a)
        out = [{"a": a, "gain": g, "base": d, "sse": s}]
    elif method == "four_parameter_response_step_quadrature":
        for r in F:
            n, a, b, T = r["n"], r["a"], r["b"], r["time"]

            def integ(p, lo, hi):
                m = 3000
                w = (hi - lo) / m

                def f(v):
                    t = exp(v)
                    return exp(p * v - t / a - a * b / t)
                return w / 3 * fsum((1 if i in (0, m) else 4 if i % 2 else 2) * f(lo + i * w) for i in range(m + 1))
            lo, top = log(a * b / 800), log(a * 60)
            tot = integ(n, lo, top)
            out.append({"id": int(r["id"]), "step_fraction": integ(n, lo, log(T)) / tot, "mean_time": integ(n + 1, lo, top) / tot})
    elif method == "dragon_lsystem_perron_frobenius_growth":
        for r in F:
            def counts(k):
                f, x, y, p, m = 1, 1, 0, 0, 0
                for _ in range(k):
                    f, x, y, p, m = f + x + y, x + y, x + y, p + 2 * x, m + 2 * y
                return f, x, y, p, m
            k = int(r["iterations"])
            c = counts(k)
            out.append({"iterations": k, "forward_count": c[0], "x_count": c[1], "y_count": c[2], "plus_count": c[3],
                        "minus_count": c[4], "length": sum(c), "growth_ratio": sum(c) / sum(counts(k - 1))})
    elif method == "dragon_curve_box_counting_dimension":
        s = "FX"
        for _ in range(int(F[0]["iterations"])):
            s = "".join({"X": "X+YF+", "Y": "-FX-Y"}.get(c, c) for c in s)
        x = y = h = 0
        mids = []
        for c in s:
            if c == "F":
                dx, dy = [(1, 0), (0, 1), (-1, 0), (0, -1)][h]
                mids.append((x + dx / 2, y + dy / 2))
                x += dx
                y += dy
            elif c == "+":
                h = (h - 1) % 4
            elif c == "-":
                h = (h + 1) % 4
        sizes = [int(r["box"]) for r in F]
        cnt = [len({((a + .25) // q, (b + .25) // q) for a, b in mids}) for q in sizes]
        X = [log(q) for q in sizes]
        Y = [log(c) for c in cnt]
        mx, my = fsum(X) / len(X), fsum(Y) / len(Y)
        d = -fsum((a - mx) * (b - my) for a, b in zip(X, Y)) / fsum((a - mx) ** 2 for a in X)
        out = [{"box": q, "occupied": c, "dimension": d} for q, c in zip(sizes, cnt)]
    elif method == "teager_kaiser_desa2_demodulation":
        x = [r["signal"] for r in F]

        def psi(f, n):
            return f(n) ** 2 - f(n - 1) * f(n + 1)

        def y(n):
            return x[n + 1] - x[n - 1]
        for n in range(4, 33, 4):
            px, py = psi(x.__getitem__, n), psi(y, n)
            out.append({"n": n, "frequency_hz": 0.5 * acos(1 - py / (2 * px)) * 2000 / (2 * pi), "amplitude": 2 * px / sqrt(py)})
    elif method == "complex_step_derivative_gradient":
        for r in F:
            v = [r["x"], r["y"], r["z"]]
            f = lambda a, b, c: a * a + 2 * b + cmath.sin(c)
            g = []
            for j in range(3):
                w = [complex(t) for t in v]
                w[j] += 1e-20j
                g.append(f(*w).imag / 1e-20)
            fd = (f(v[0], v[1], v[2] + .001) - f(*v)).real / .001
            out.append({"id": int(r["id"]), "dfdx": g[0], "dfdy": g[1], "dfdz": g[2], "forward_dfdz_error": abs(fd - g[2])})
    return out
