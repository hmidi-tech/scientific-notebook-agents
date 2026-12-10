"""Physics methods on SYNTHETIC inputs tied to real notebook cells."""
from math import acos, asin, atan, atan2, cos, cosh, exp, fsum, hypot, log, log10, pi, sin, sqrt, tan, tanh

CASES = {}
INPUTS = {}


def add(name, notebook, cell, csv_text, question, why):
    INPUTS[name] = csv_text.strip().replace(" ", "") + "\n"
    CASES[name] = {"data": "synthetic", "input": name, "notebook": notebook, "cell": cell,
                   "question": " ".join(question.split()), "why": why}


add("thin_film_characteristic_matrix_reflectance", "1714", 2, """
layer,refractive_index,thickness_nm
1,2.35,58.5
2,1.46,94.2
3,2.35,58.5
4,1.46,94.2
5,2.35,61.0
6,1.38,99.6
""", """Rows are lossless dielectric layers listed in increasing 'layer' order from the incidence
medium (air, index 1.0) to the substrate (index 1.52). Using the optical characteristic-matrix
(Abeles) method at normal incidence, for each layer delta = 2*pi*n*d/wavelength and
M = [[cos(delta), i*sin(delta)/n], [i*n*sin(delta), cos(delta)]]; multiply the matrices in layer
order, then [B, C] = M_total [1, 1.52], r = (B - C)/(B + C), R = |r|^2, T = 1 - R. Evaluate vacuum
wavelengths 450, 550 and 650 nm. Output one object per wavelength in ascending order with keys
wavelength_nm (integer), reflectance (number), transmittance (number).""",
    "Multilayer interference through complex 2x2 transfer matrices.")

add("slab_waveguide_te_mode_solver", "1714", 2, """
guide,core_index,clad_index,half_width_um,wavelength_um
a,1.50,1.45,2.0,1.55
b,2.20,1.45,0.40,1.31
c,3.48,1.44,0.35,1.55
d,1.60,1.50,3.0,0.85
""", """Each row is a symmetric dielectric slab waveguide with full core thickness 2*half_width_um.
Solve the guided TE modes exactly. Let V = (2*pi/wavelength)*half_width*sqrt(n_core^2 - n_clad^2).
The number of guided TE modes is floor(2V/pi) + 1. The fundamental (even) mode has u in
(0, min(V, pi/2)) solving u*tan(u) = sqrt(V^2 - u^2). Its effective index is
n_eff = sqrt(n_core^2 - (u/(k0*half_width))^2), k0 = 2*pi/wavelength, and with w = sqrt(V^2-u^2)
the fraction of guided power inside the core is
Gamma = (1 + sin(2u)/(2u)) / (1 + sin(2u)/(2u) + cos(u)^2/w). Solve to full double precision.
Output rows in input order with keys guide (string), mode_count (integer),
effective_index (number), core_confinement (number).""",
    "Transcendental eigenvalue problem of guided-wave optics with modal power confinement.")

add("bruggeman_effective_medium_permittivity", "1714", 2, """
mixture,phase,volume_fraction,permittivity
m1,1,0.55,1.0
m1,2,0.30,2.89
m1,3,0.15,12.0
m2,1,0.20,1.77
m2,2,0.45,5.5
m2,3,0.35,11.7
m3,1,0.70,2.25
m3,2,0.20,16.0
m3,3,0.10,1.0
""", """For every mixture compute the symmetric Bruggeman effective permittivity e for spherical
inclusions: the unique positive root of sum_i f_i*(e_i - e)/(e_i + 2e) = 0, where f_i are volume
fractions (they sum to 1). Also compute the isotropic Hashin-Shtrikman bounds
HS(e_h) = 1/(sum_i f_i/(e_i + 2*e_h)) - 2*e_h with e_h equal to the smallest phase permittivity
(lower bound) and the largest (upper bound). Output rows sorted by mixture with keys
mixture (string), bruggeman (number), hs_lower (number), hs_upper (number).""",
    "Self-consistent effective-medium homogenisation with variational bounds.")

add("cauchy_dispersion_abbe_group_index", "1714", 2, """
wavelength_nm,refractive_index
404.7,1.53024
435.8,1.52668
486.1,1.52238
546.1,1.51872
587.6,1.51680
632.8,1.51509
656.3,1.51432
706.5,1.51289
852.1,1.50980
""", """Fit the Cauchy dispersion law n(L) = A + B/L^2 + C/L^4 (L = wavelength in micrometres) to
all rows by unweighted linear least squares. From the fitted curve compute
Abbe number V_d = (n(0.5876) - 1)/(n(0.4861) - n(0.6563)), the group index
n_g = n - L*dn/dL at L = 0.5876, and the Brewster angle in degrees atan(n(0.5876)) for incidence
from vacuum. Output a single object with keys A, B, C, abbe_number, group_index,
brewster_deg (all numbers; B in um^2, C in um^4).""",
    "Optical dispersion fit yielding derived glass constants.")

add("cooper_jacob_pumping_test", "22860", 4, """
time_min,drawdown_m
1,0.12
2,0.19
5,0.36
10,0.52
20,0.68
40,0.87
60,0.97
100,1.11
200,1.30
400,1.49
800,1.69
1440,1.84
""", """Analyse this confined-aquifer constant-rate pumping test with the Cooper-Jacob straight-line
method. Pumping rate Q = 0.015 m^3/s, observation distance r = 30 m. Use only rows with
time_min >= 10. Fit drawdown = a + b*log10(time in seconds) by least squares. Then
transmissivity T = ln(10)*Q/(4*pi*b), zero-drawdown time t0 = 10^(-a/b) seconds, storativity
S = 2.25*T*t0/r^2. Also report u_max = r^2*S/(4*T*t) at the earliest used time (seconds).
Output one object with keys n_used (integer), transmissivity_m2_s, t0_s, storativity, u_max
(numbers).""",
    "Hydrogeological late-time asymptotic inversion for aquifer properties.")

add("theis_variable_rate_superposition", "22860", 4, """
start_h,rate_m3_h
0,40
6,65
14,20
24,0
30,50
""", """A well in a confined aquifer (transmissivity T = 12 m^2/h, storativity S = 0.0004) follows
the piecewise-constant pumping schedule in the rows (each rate applies from start_h until the next
start; the last continues). Using the Theis solution with time superposition, the drawdown at
radius r = 50 m and time t is the sum over rate steps with start_h < t of
(Q_k - Q_(k-1))/(4*pi*T) * W(u_k), Q before the first step = 0, u_k = r^2*S/(4*T*(t - start_k)),
and W(u) is the exponential integral E1(u) = -0.5772156649015329 - ln(u) + sum_(m>=1)
(-1)^(m+1) u^m/(m*m!), summed to machine precision. Evaluate t = 5, 12, 20, 28 and 36 h.
Output one object per time in ascending order with keys time_h (integer), drawdown_m (number).""",
    "Linear superposition of the transient well function for variable stress.")

add("state_vector_orbital_elements", "20487", 1, """
body,x_au,y_au,vx_au_per_day,vy_au_per_day
b1,1.20,0.10,-0.0021,0.0162
b2,-0.55,0.80,-0.0150,-0.0085
b3,0.30,-1.90,0.0118,0.0034
b4,2.60,1.40,-0.0058,0.0079
""", """Each row is a heliocentric planar state vector of a bound two-body orbit with
mu = 0.0002959122082855911 AU^3/day^2. Compute semi-major axis from vis-viva
1/a = 2/r - v^2/mu, eccentricity vector e = ((v^2 - mu/r)*r_vec - (r_vec.v_vec)*v_vec)/mu,
eccentricity |e|, argument of periapsis atan2(e_y, e_x) in degrees in [0,360), and period
2*pi*sqrt(a^3/mu) in days. Output rows in input order with keys body (string),
semi_major_axis_au, eccentricity, periapsis_deg, period_days (numbers).""",
    "Orbit determination from a state vector via the Laplace-Runge-Lenz vector.")

add("kepler_equation_ephemeris", "20487", 1, """
object,a_au,eccentricity,mean_anomaly0_deg,elapsed_days
c1,1.52,0.093,19.4,200
c2,5.20,0.048,100.0,1500
c3,2.77,0.62,5.0,90
c4,17.8,0.967,0.4,400
c5,0.72,0.007,300.0,55
""", """Propagate each Keplerian orbit. Mean motion n = k*a^(-1.5) rad/day with
k = 0.01720209895. Mean anomaly M = M0 + n*elapsed, reduced to [0, 2*pi). Solve Kepler's equation
M = E - e*sin(E) to full double precision. Report radius r = a*(1 - e*cos E) and true anomaly
nu = 2*atan2(sqrt(1+e)*sin(E/2), sqrt(1-e)*cos(E/2)) expressed in degrees in [0,360). Output rows
in input order with keys object (string), eccentric_anomaly_rad (number, in [0,2*pi)),
radius_au (number), true_anomaly_deg (number).""",
    "Nonlinear time-to-position solution of Kepler motion.")

add("polar_conic_orbit_fit", "20487", 1, """
theta_deg,r
0,1.0911
30,0.9703
60,0.9226
90,0.9494
125,1.0897
160,1.3262
195,1.5400
230,1.6010
270,1.5103
315,1.3002
""", """The rows are polar positions (focus at origin) on a Keplerian ellipse. Fit
1/r = c0 + c1*cos(theta) + c2*sin(theta) by unweighted linear least squares in 1/r. Derive
semi-latus rectum p = 1/c0, eccentricity e = sqrt(c1^2+c2^2)/c0, periapsis angle atan2(c2,c1) in
degrees in [0,360), periapsis distance p/(1+e), apoapsis distance p/(1-e). Output one object with
keys semi_latus_rectum, eccentricity, periapsis_deg, periapsis_distance, apoapsis_distance
(numbers).""",
    "Linearised focal-conic fit to astrometric positions.")

add("gibbs_three_position_orbit_determination", "20487", 1, """
index,x_km,y_km,z_km
1,5887.0,3400.0,1200.0
2,2630.5,6215.0,2193.5
3,-1590.0,6700.0,2364.7
""", """Apply Gibbs' method to the three coplanar geocentric position vectors r1, r2, r3 (rows
by index), mu = 398600.4418 km^3/s^2. Let N = |r1|(r2 x r3) + |r2|(r3 x r1) + |r3|(r1 x r2),
D = r1 x r2 + r2 x r3 + r3 x r1, S = r1(|r2|-|r3|) + r2(|r3|-|r1|) + r3(|r1|-|r2|). Velocity at r2
is v2 = sqrt(mu/(|N||D|)) * ((D x r2)/|r2| + S). Then compute from r2, v2: speed, semi-major axis
(vis-viva), eccentricity |S|/|D|, and inclination in degrees acos(h_z/|h|), h = r2 x v2. Output one
object with keys vx_km_s, vy_km_s, vz_km_s, speed_km_s, semi_major_axis_km, eccentricity,
inclination_deg (numbers).""",
    "Initial orbit determination from three position fixes.")

add("zernike_wavefront_least_squares", "20428", 1, """
rho,theta_deg,wavefront_waves
0.25,0,0.118
0.25,90,0.012
0.25,180,-0.071
0.25,270,0.034
0.60,30,0.096
0.60,100,-0.085
0.60,170,-0.152
0.60,240,-0.047
0.60,310,0.121
1.00,0,0.602
1.00,45,0.431
1.00,90,0.117
1.00,135,0.043
1.00,180,0.214
1.00,225,0.322
1.00,270,0.188
1.00,315,0.355
""", """Fit the wavefront samples by unweighted least squares with the unnormalised Zernike basis
Z1=1, Z2=r*cos(t), Z3=r*sin(t), Z4=2r^2-1, Z5=r^2*cos(2t), Z6=r^2*sin(2t),
Z7=(3r^3-2r)*cos(t), Z8=(3r^3-2r)*sin(t), Z9=6r^4-6r^2+1 (r = rho, t = theta). Output nine objects
in order j = 1..9 with keys j (integer), coefficient (number), rms_contribution (number), where
rms_contribution = |coefficient|*(norm) with norm the disk RMS of that basis function:
1, 1/2, 1/2, 1/sqrt(3), 1/sqrt(6), 1/sqrt(6), 1/sqrt(8), 1/sqrt(8), 1/sqrt(5).""",
    "Modal decomposition of an optical wavefront into aberration terms.")

add("strain_rosette_principal_stress", "20428", 1, """
gauge,eps_0,eps_45,eps_90
g1,420,180,-110
g2,-250,60,300
g3,800,650,120
g4,90,-340,-60
""", """Each row is a rectangular (0/45/90 degree) strain rosette reading in microstrain on a free
surface of an isotropic solid with Young modulus 70000 MPa and Poisson ratio 0.33. Compute
eps_x = eps_0, eps_y = eps_90, gamma_xy = 2*eps_45 - eps_0 - eps_90 (convert to strain by 1e-6),
plane-stress Hooke law, principal stresses s1 >= s2, von Mises stress sqrt(s1^2-s1*s2+s2^2),
Tresca equivalent max(s1,s2,0) - min(s1,s2,0), and angle of the s1 direction from the 0-degree
gauge 0.5*atan2(gamma_xy, eps_x-eps_y) in degrees. Output rows in input order with keys gauge
(string), s1_mpa, s2_mpa, von_mises_mpa, tresca_mpa, angle_deg (numbers).""",
    "Experimental stress analysis from rosette gauges.")

add("lame_thick_cylinder_inverse_pressure", "20428", 1, """
radius_mm,hoop_stress_mpa
50,131.2
55,112.9
60,99.1
68,83.0
76,72.4
85,63.9
92,59.1
100,54.6
""", """A thick-walled cylinder with inner radius 50 mm and outer radius 100 mm obeys the Lame
solution sigma_theta(r) = A + B/r^2 and sigma_r(r) = A - B/r^2. Fit A and B to the measured hoop
stresses by unweighted least squares (regressor 1/r^2). Infer internal pressure p_i = -sigma_r(50)
and external pressure p_o = -sigma_r(100), the maximum in-plane shear stress at the inner wall
|B|/50^2, and the RMS fit residual sqrt(mean(residual^2)). Output one object with keys A_mpa, B_n,
p_inner_mpa, p_outer_mpa, max_shear_mpa, rmse_mpa (numbers; B in MPa*mm^2).""",
    "Inverse elasticity: boundary pressures from interior hoop stress.")

add("coulomb_superposition_field_probes", "20365", 1, """
kind,id,x_m,y_m,charge_nc
charge,q1,0.0,0.0,5.0
charge,q2,0.4,0.1,-3.0
charge,q3,-0.2,0.3,2.0
charge,q4,0.1,-0.35,-1.5
probe,p1,0.2,0.2,0
probe,p2,-0.3,-0.1,0
probe,p3,0.6,-0.2,0
probe,p4,0.05,0.5,0
""", """Rows of kind 'charge' are point charges (nanocoulomb) in a plane; rows of kind 'probe'
are field points. With k = 8.9875517923e9 N m^2/C^2, compute at each probe by superposition the
electric potential (zero at infinity), field components, field magnitude, and field direction
atan2(Ey,Ex) in degrees in [0,360). Output probes in input order with keys id (string),
potential_v, ex_v_per_m, ey_v_per_m, magnitude_v_per_m, angle_deg (numbers).""",
    "Electrostatic superposition of vector field and scalar potential.")

add("biot_savart_polygon_loop_field", "20365", 1, """
vertex,x_m,y_m
1,0.20,0.00
2,0.10,0.18
3,-0.15,0.12
4,-0.18,-0.09
5,0.04,-0.21
""", """The vertices (in order, closed back to vertex 1) form a planar polygonal wire loop in
z = 0 carrying 12 A in vertex order. Using the exact Biot-Savart result for finite straight
segments, B = (mu0*I/(4*pi)) * (a x b)*(|a|+|b|)/(|a||b|(|a||b| + a.b)), where a and b are vectors
from the field point to segment start and end, and mu0 = 4*pi*1e-7, compute the total field at
points (0,0,0), (0,0,0.1) and (0.05,0.02,0.25) m. Output rows in that order with keys point
(integer 1..3), bx_ut, by_ut, bz_ut (numbers, in microtesla).""",
    "Magnetostatic field of a segmented current loop.")

add("cartesian_multipole_moments", "20365", 1, """
q_nc,x_cm,y_cm,z_cm
2.0,1.0,0.0,0.5
-1.0,0.0,1.5,-0.5
3.0,-1.0,-0.5,1.0
-2.5,0.5,-1.0,-1.5
0.5,2.0,1.0,0.0
""", """For the point-charge distribution (convert nC and cm to C and m) compute about the origin
the total charge Q, dipole vector p = sum q r, and traceless quadrupole
Q_ij = sum q (3 x_i x_j - r^2 delta_ij). Then evaluate the potential at R = (0.30, 0.20, 0.40) m
from the multipole expansion k*(Q/R + p.Rhat/R^2 + (1/2) Rhat.Qij.Rhat/R^3), k = 8.9875517923e9,
and the exact Coulomb potential. Output one object with keys total_charge_nc, dipole_magnitude_nc_cm, qxx, qyy, qxy, qxz, qyz, potential_multipole_v, potential_exact_v (numbers). Report the charge in nC, the dipole magnitude in nC*cm and the quadrupole components in nC*cm^2; potentials in volts.""",
    "Multipole expansion truncated at quadrupole order versus exact potential.")

add("magnetic_dipole_assembly_energy", "20365", 1, """
id,x_nm,y_nm,mx,my
d1,0,0,1.0,0.0
d2,12,1,0.6,0.8
d3,3,11,-0.8,0.6
d4,15,13,0.0,-1.0
d5,-9,7,0.28,0.96
""", """Each row is a point magnetic dipole with moment (mx,my)*2e-19 A m^2 at (x,y) nanometres.
The pair energy is U = -(mu0/(4*pi r^3)) * (3 (m1.rhat)(m2.rhat) - m1.m2), mu0 = 4*pi*1e-7.
Compute for each dipole the interaction energy summed over all other dipoles (the sum of pair
energies involving that dipole), and the z component of the torque tau = m x B, where B at dipole i is the sum of
(mu0/(4 pi r^3))*(3(m_j.rhat)rhat - m_j) from other dipoles. Output rows in input order with keys
id (string), interaction_energy_zj, torque_z_zj (numbers; both converted to units of 1e-21 J = 1e-21 N*m).""",
    "Pairwise dipolar interactions with local-field torque.")

add("cylinder_surface_pressure_force_integration", "20437", 1, """
theta_deg,cp
0,0.98
20,0.62
40,-0.31
60,-1.52
80,-2.30
100,-2.05
120,-1.35
140,-1.10
160,-1.02
180,-1.00
200,-1.05
220,-1.20
240,-1.90
260,-3.10
280,-3.40
300,-2.35
320,-0.80
340,0.45
""", """Pressure coefficients are measured around a circular cylinder at equally spaced angles
(theta from the front stagnation direction, i.e. the surface outward normal is
(-cos theta, sin theta) with the free stream along +x). Integrate by the periodic trapezoidal rule:
drag coefficient Cd = (1/2) * integral of Cp*cos(theta) dtheta and lift coefficient
Cl = -(1/2) * integral of Cp*sin(theta) dtheta, theta in radians over [0,2 pi). Also, using the
Kutta-Joukowski theorem, give the equivalent nondimensional circulation Gamma/(U*D) = Cl/2.
Output one object with keys cd, cl, circulation_ud (numbers).""",
    "Aerodynamic loads from surface pressure integration.")

add("boundary_layer_integral_thicknesses", "20437", 1, """
y_mm,u_m_s
0.0,0.0
0.2,3.9
0.4,6.8
0.7,9.6
1.0,11.4
1.5,13.5
2.0,15.1
3.0,17.4
4.0,18.9
5.0,19.7
6.0,20.0
""", """From this boundary-layer velocity profile with edge velocity U = 20 m/s compute by the
trapezoidal rule on the (non-uniform) y points: displacement thickness integral(1-u/U),
momentum thickness integral((u/U)(1-u/U)), kinetic-energy thickness integral((u/U)(1-(u/U)^2)),
shape factor H = displacement/momentum, and momentum-thickness Reynolds number U*theta/nu with
nu = 1.5e-5 m^2/s. Output one object with keys displacement_mm, momentum_mm, energy_mm,
shape_factor, re_theta (numbers).""",
    "Von Karman integral parameters of a shear layer.")

add("schiller_naumann_terminal_velocity", "20437", 1, """
particle,diameter_um,particle_density,fluid_density,viscosity
s1,80,2650,998,0.001
s2,300,2650,998,0.001
s3,1000,1200,998,0.001
s4,50,1000,1.2,0.000018
s5,400,7800,1260,0.05
""", """For each sphere (SI densities and dynamic viscosity; diameter in micrometres; g = 9.81)
solve the steady settling force balance v = sqrt(4 g d (rho_p - rho_f)/(3 Cd rho_f)) with the
Schiller-Naumann drag law Cd = (24/Re)(1 + 0.15 Re^0.687), Re = rho_f v d/mu (use this law for all
rows). Solve to full convergence. Also report the Stokes-law velocity
g d^2 (rho_p-rho_f)/(18 mu). Output rows in input order with keys particle (string),
terminal_velocity_m_s, reynolds, stokes_velocity_m_s (numbers).""",
    "Implicit drag-law solution for particle settling.")

add("stokes_polarimetry_ellipse", "20479", 1, """
beam,i0,i45,i90,i135,ircp,ilcp
b1,0.82,0.61,0.20,0.40,0.70,0.31
b2,0.33,0.15,0.69,0.88,0.40,0.62
b3,0.50,0.92,0.52,0.11,0.55,0.48
b4,0.74,0.30,0.28,0.71,0.15,0.88
""", """Reconstruct Stokes parameters from six analyser intensities: S0 = ((i0+i90) + (i45+i135)
+ (ircp+ilcp))/3, S1 = i0-i90, S2 = i45-i135, S3 = ircp-ilcp. Report degree of polarisation
sqrt(S1^2+S2^2+S3^2)/S0, azimuth psi = 0.5*atan2(S2,S1) in degrees, ellipticity angle
chi = 0.5*asin(S3/sqrt(S1^2+S2^2+S3^2)) in degrees. Output rows in input order with keys beam
(string), s0, dop, azimuth_deg, ellipticity_deg (numbers).""",
    "Polarisation-state reconstruction on the Poincare sphere.")

add("jones_calculus_waveplate_train", "20479", 1, """
order,element,angle_deg,retardance_deg
1,polarizer,10,0
2,retarder,45,90
3,retarder,-20,180
4,retarder,70,63
5,polarizer,55,0
""", """Propagate horizontally polarised light E = (1, 0) through the elements in 'order'.
A polarizer at angle a has Jones matrix [[c^2, cs],[cs, s^2]]. A retarder with fast axis angle a
and retardance d is R(a) diag(exp(-i d/2), exp(i d/2)) R(-a), R(a) = [[c,-s],[s,c]]. After each
element report intensity |Ex|^2+|Ey|^2 and Stokes ratios s1 = (|Ex|^2-|Ey|^2)/I,
s2 = 2 Re(Ex* Ey)/I, s3 = 2 Im(Ex* Ey)/I. Output one object per element with keys order (integer),
intensity, s1, s2, s3 (numbers).""",
    "Coherent polarisation optics with complex 2x2 operators.")

add("water_wave_dispersion_group_velocity", "824", 4, """
case,period_s,depth_m
w1,4,2
w2,8,10
w3,12,5
w4,6,50
w5,15,25
w6,2,0.5
""", """For each linear surface gravity wave solve the dispersion relation omega^2 = g k tanh(k h)
(g = 9.81, omega = 2 pi / period) for k to full precision. Report wavelength 2 pi/k, phase speed
omega/k, group speed (c/2)(1 + 2kh/sinh(2kh)), and the shoaling coefficient
sqrt(c0g/cg) where c0g = g*period/(4 pi) is the deep-water group speed. Output rows
in input order with keys case (string), wavelength_m, phase_speed, group_speed,
shoaling_coefficient (numbers).""",
    "Finite-depth dispersive wave kinematics.")

add("ising_lattice_energy_flip_acceptance", "983", 4, """
row,c0,c1,c2,c3,c4,c5
0,1,1,-1,1,-1,-1
1,1,1,1,-1,-1,1
2,-1,1,1,1,-1,-1
3,-1,-1,1,-1,1,-1
4,1,-1,-1,-1,1,1
5,1,1,-1,1,1,1
""", """The rows form a 6x6 Ising spin lattice with periodic boundaries, J = 1, external field
h = 0.25, H = -J sum_<ij> s_i s_j - h sum s_i (each bond once). Compute total energy, magnetisation
per spin, and for temperatures T = 1.5, 2.269 and 4.0 (k_B = 1) the mean over all 36 sites of the
Metropolis single-flip acceptance probability min(1, exp(-dE/T)) from this fixed configuration.
Output one object per temperature ascending with keys temperature, energy, magnetization,
mean_acceptance (numbers).""",
    "Statistical-mechanics Hamiltonian and Markov transition rates.")

add("canonical_ensemble_level_thermodynamics", "983", 4, """
energy_mev,degeneracy
0,2
6.5,4
18,2
31,6
55,4
90,8
""", """For a system with the listed energy levels (meV) and degeneracies in the canonical ensemble,
with k_B = 0.08617333262 meV/K, compute at T = 50, 150, 300 and 900 K: partition function
Z = sum g exp(-E/kT), mean energy U, heat capacity (<E^2>-<E>^2)/(k T^2) in units of k_B (i.e.
divide by k_B), entropy S/k_B = ln Z + U/(kT). Output one object per temperature ascending with
keys temperature_k (integer), partition_function, mean_energy_mev, heat_capacity_kb,
entropy_kb (numbers).""",
    "Partition-function thermodynamics with fluctuation heat capacity.")

add("finite_square_well_bound_states", "20521", 1, """
well,depth_ev,width_nm,mass_ratio
a,0.30,10,0.067
b,1.00,2,1.0
c,5.00,1,1.0
d,0.20,8,0.40
""", """For each symmetric finite square well find all bound states. With half-width L = width/2,
effective mass m = mass_ratio*9.1093837015e-31 kg, V = depth*1.602176634e-19 J,
hbar = 1.054571817e-34, let z0 = L sqrt(2 m V)/hbar. State n (n = 1,2,...) exists if
(n-1) pi/2 < z0, and its z lies in ((n-1) pi/2, min(n pi/2, z0)), solving z tan z = sqrt(z0^2-z^2)
for odd n and -z cot z = sqrt(z0^2 - z^2) for even n. Energy above the well bottom is
(hbar z/L)^2/(2m) in eV. Output one object per well in input order with keys well (string),
state_count (integer), ground_ev (number), highest_ev (number).""",
    "Quantum bound-state spectrum from matching conditions.")

add("detuned_rabi_level_dynamics", "20253", 1, """
pulse,rabi_mhz,detuning_mhz,duration_us
p1,2.0,0.0,0.20
p2,2.0,1.5,0.35
p3,0.8,-2.2,0.90
p4,5.0,3.0,0.12
""", """Apply the pulses sequentially in row order, coherently and without relaxation, to a
two-level atom starting in the ground state (amplitudes cg=1, ce=0). Frequencies are ordinary
MHz, so multiply by 2 pi (rad/us). In the rotating frame H/hbar = (1/2)[[Delta, Omega],
[Omega, -Delta]] in basis (cg, ce) ordering, and U = cos(W t/2) I - i sin(W t/2)(Delta sz +
Omega sx)/W with W = sqrt(Omega^2+Delta^2), where sz = diag(1,-1), sx = [[0,1],[1,0]] and
t is the pulse duration. After each pulse report
excited population and Bloch components u = 2 Re(cg* ce), v = 2 Im(cg* ce). Output one object per
pulse with keys pulse (string), excited_population, u, v (numbers).""",
    "Unitary SU(2) evolution of a driven qubit through a pulse sequence.")

add("nelson_riley_cubic_lattice_parameter", "20458", 1, """
h,k,l,two_theta_deg
1,1,1,38.405
2,0,0,44.633
2,2,0,64.968
3,1,1,78.047
2,2,2,82.249
4,0,0,98.917
3,3,1,111.834
4,2,0,116.407
""", """Powder diffraction peaks of a cubic crystal measured with wavelength 1.5406 angstrom. For
each peak a_hkl = wavelength*sqrt(h^2+k^2+l^2)/(2 sin theta). Extrapolate by ordinary least squares
of a_hkl against the Nelson-Riley function F = 0.5*(cos^2 theta/sin theta + cos^2 theta/theta),
theta in radians; the intercept is the lattice parameter. Output one object with keys
lattice_parameter_a, slope, rmse_a (numbers; rmse = sqrt(mean residual^2)).""",
    "Systematic-error extrapolation for precision lattice constants.")

add("williamson_hall_size_strain", "20458", 1, """
two_theta_deg,fwhm_measured_deg,fwhm_instrument_deg
28.44,0.231,0.080
47.30,0.268,0.085
56.12,0.292,0.088
69.13,0.335,0.093
76.38,0.362,0.097
88.03,0.414,0.104
""", """Separate crystallite size and microstrain by Williamson-Hall analysis with wavelength
0.15406 nm. Correct instrumental broadening in quadrature, beta = sqrt(measured^2 - instrument^2)
in radians. Fit beta*cos(theta) = K*wavelength/D + 4*eps*sin(theta) by ordinary least squares,
K = 0.9. Also report the single-peak Scherrer size K*wavelength/(beta cos theta) of the first row.
Output one object with keys crystallite_size_nm, microstrain, scherrer_first_nm (numbers).""",
    "Line-profile decomposition into size and strain broadening.")

add("virial_theorem_cluster_mass", "20506", 1, """
galaxy,x_mpc,y_mpc,velocity_km_s
g01,0.12,0.05,6820
g02,-0.30,0.22,7450
g03,0.55,-0.10,6310
g04,0.02,-0.41,7980
g05,-0.62,-0.33,6650
g06,0.25,0.60,7120
g07,-0.15,0.08,5890
g08,0.80,0.45,7300
g09,-0.48,0.57,6980
g10,0.33,-0.72,6540
""", """Estimate a galaxy-cluster mass with the projected virial estimator. Line-of-sight velocity
dispersion sigma uses the sample variance (n-1) of velocities. Harmonic projected radius
R_H = N(N-1)/2 / sum_(i<j) 1/R_ij using projected separations. Mass
M = 3 pi sigma^2 R_H/(2 G), G = 4.30091e-9 Mpc (km/s)^2 / Msun. Also report the crossing time
R_H/(sqrt(3) sigma) in Gyr using 1 Mpc/(km/s) = 977.79222 Gyr. Output one object with keys
sigma_km_s, harmonic_radius_mpc, virial_mass_msun, crossing_time_gyr (numbers).""",
    "Dynamical mass inference from the virial theorem.")


def solve(matrix, vector):
    n = len(vector)
    a = [list(row) + [v] for row, v in zip(matrix, vector)]
    for i in range(n):
        p = max(range(i, n), key=lambda r: abs(a[r][i]))
        a[i], a[p] = a[p], a[i]
        for r in range(n):
            if r != i:
                f = a[r][i] / a[i][i]
                a[r] = [x - f * y for x, y in zip(a[r], a[i])]
    return [a[i][n] / a[i][i] for i in range(n)]


def lsq(design, y):
    p = len(design[0])
    return solve([[fsum(r[i] * r[j] for r in design) for j in range(p)] for i in range(p)],
                 [fsum(r[i] * v for r, v in zip(design, y)) for i in range(p)])


def bisect(f, lo, hi):
    positive = f(lo) > 0
    for _ in range(200):
        mid = (lo + hi) / 2
        if (f(mid) > 0) == positive:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def cross(a, b):
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]


def dot(a, b):
    return fsum(x * y for x, y in zip(a, b))


def norm(a):
    return sqrt(dot(a, a))


def deg(x):
    return x * 180 / pi


def rad(x):
    return x * pi / 180


def reference(method, rows):
    def col(name):
        return [float(r[name]) for r in rows]

    out = []
    if method == "thin_film_characteristic_matrix_reflectance":
        for wl in (450, 550, 650):
            m = [[1, 0], [0, 1]]
            for r in sorted(rows, key=lambda r: int(r["layer"])):
                n = float(r["refractive_index"])
                d = 2 * pi * n * float(r["thickness_nm"]) / wl
                t = [[cos(d), 1j * sin(d) / n], [1j * n * sin(d), cos(d)]]
                m = [[sum(m[i][k] * t[k][j] for k in range(2)) for j in range(2)] for i in range(2)]
            b, c = m[0][0] + m[0][1] * 1.52, m[1][0] + m[1][1] * 1.52
            refl = abs((b - c) / (b + c)) ** 2
            out.append({"wavelength_nm": wl, "reflectance": refl, "transmittance": 1 - refl})
    elif method == "slab_waveguide_te_mode_solver":
        for r in rows:
            n1, n2, a, wl = (float(r[k]) for k in ("core_index", "clad_index", "half_width_um", "wavelength_um"))
            k0 = 2 * pi / wl
            v = k0 * a * sqrt(n1**2 - n2**2)
            u = bisect(lambda u: u * sin(u) - sqrt(max(v * v - u * u, 0)) * cos(u), 0.0, min(v, pi / 2))
            w = sqrt(v * v - u * u)
            top = 1 + sin(2 * u) / (2 * u)
            out.append({"guide": r["guide"], "mode_count": int(2 * v / pi) + 1,
                        "effective_index": sqrt(n1**2 - (u / (k0 * a)) ** 2),
                        "core_confinement": top / (top + cos(u) ** 2 / w)})
    elif method == "bruggeman_effective_medium_permittivity":
        for m in sorted({r["mixture"] for r in rows}):
            p = [(float(r["volume_fraction"]), float(r["permittivity"])) for r in rows if r["mixture"] == m]
            lo, hi = min(e for _, e in p), max(e for _, e in p)
            root = bisect(lambda e: fsum(f * (x - e) / (x + 2 * e) for f, x in p), lo, hi)

            def hs(h):
                return 1 / fsum(f / (x + 2 * h) for f, x in p) - 2 * h

            out.append({"mixture": m, "bruggeman": root, "hs_lower": hs(lo), "hs_upper": hs(hi)})
    elif method == "cauchy_dispersion_abbe_group_index":
        ls = [x / 1000 for x in col("wavelength_nm")]
        a, b, c = lsq([[1, x**-2, x**-4] for x in ls], col("refractive_index"))

        def n(x):
            return a + b / x**2 + c / x**4

        x = 0.5876
        out = [{"A": a, "B": b, "C": c, "abbe_number": (n(x) - 1) / (n(0.4861) - n(0.6563)),
                "group_index": n(x) + 2 * b / x**2 + 4 * c / x**4, "brewster_deg": deg(atan(n(x)))}]
    elif method == "cooper_jacob_pumping_test":
        used = [(60 * float(r["time_min"]), float(r["drawdown_m"])) for r in rows if float(r["time_min"]) >= 10]
        a, b = lsq([[1, log10(t)] for t, _ in used], [s for _, s in used])
        tr = log(10) * 0.015 / (4 * pi * b)
        t0 = 10 ** (-a / b)
        s = 2.25 * tr * t0 / 900
        out = [{"n_used": len(used), "transmissivity_m2_s": tr, "t0_s": t0, "storativity": s,
                "u_max": 900 * s / (4 * tr * min(t for t, _ in used))}]
    elif method == "theis_variable_rate_superposition":
        def e1(u):
            term, total = 1.0, -0.5772156649015329 - log(u)
            for m in range(1, 80):
                term *= -u / m
                total -= term / m
            return total

        for t in (5, 12, 20, 28, 36):
            prev, s = 0.0, 0.0
            for r in rows:
                start, q = float(r["start_h"]), float(r["rate_m3_h"])
                if start < t:
                    s += (q - prev) / (4 * pi * 12) * e1(2500 * 0.0004 / (4 * 12 * (t - start)))
                prev = q
            out.append({"time_h": t, "drawdown_m": s})
    elif method == "state_vector_orbital_elements":
        mu = 0.0002959122082855911
        for r in rows:
            x, y, vx, vy = (float(r[k]) for k in ("x_au", "y_au", "vx_au_per_day", "vy_au_per_day"))
            d, v2, rv = hypot(x, y), vx * vx + vy * vy, x * vx + y * vy
            a = 1 / (2 / d - v2 / mu)
            ex = ((v2 - mu / d) * x - rv * vx) / mu
            ey = ((v2 - mu / d) * y - rv * vy) / mu
            out.append({"body": r["body"], "semi_major_axis_au": a, "eccentricity": hypot(ex, ey),
                        "periapsis_deg": deg(atan2(ey, ex)) % 360, "period_days": 2 * pi * sqrt(a**3 / mu)})
    elif method == "kepler_equation_ephemeris":
        for r in rows:
            a, e = float(r["a_au"]), float(r["eccentricity"])
            m = (rad(float(r["mean_anomaly0_deg"])) + 0.01720209895 * a**-1.5 * float(r["elapsed_days"])) % (2 * pi)
            ea = bisect(lambda x: x - e * sin(x) - m, 0.0, 2 * pi)
            nu = 2 * atan2(sqrt(1 + e) * sin(ea / 2), sqrt(1 - e) * cos(ea / 2))
            out.append({"object": r["object"], "eccentric_anomaly_rad": ea,
                        "radius_au": a * (1 - e * cos(ea)), "true_anomaly_deg": deg(nu) % 360})
    elif method == "polar_conic_orbit_fit":
        t = [rad(x) for x in col("theta_deg")]
        c0, c1, c2 = lsq([[1, cos(x), sin(x)] for x in t], [1 / x for x in col("r")])
        p, e = 1 / c0, hypot(c1, c2) / c0
        out = [{"semi_latus_rectum": p, "eccentricity": e, "periapsis_deg": deg(atan2(c2, c1)) % 360,
                "periapsis_distance": p / (1 + e), "apoapsis_distance": p / (1 - e)}]
    elif method == "gibbs_three_position_orbit_determination":
        mu = 398600.4418
        v = [[float(r[k]) for k in ("x_km", "y_km", "z_km")] for r in sorted(rows, key=lambda r: int(r["index"]))]
        r1, r2, r3 = v
        m1, m2, m3 = map(norm, v)
        c12, c23, c31 = cross(r1, r2), cross(r2, r3), cross(r3, r1)
        big_n = [m1 * c23[i] + m2 * c31[i] + m3 * c12[i] for i in range(3)]
        d = [c12[i] + c23[i] + c31[i] for i in range(3)]
        s = [r1[i] * (m2 - m3) + r2[i] * (m3 - m1) + r3[i] * (m1 - m2) for i in range(3)]
        dxr = cross(d, r2)
        vel = [sqrt(mu / (norm(big_n) * norm(d))) * (dxr[i] / m2 + s[i]) for i in range(3)]
        h = cross(r2, vel)
        out = [{"vx_km_s": vel[0], "vy_km_s": vel[1], "vz_km_s": vel[2], "speed_km_s": norm(vel),
                "semi_major_axis_km": 1 / (2 / m2 - dot(vel, vel) / mu), "eccentricity": norm(s) / norm(d),
                "inclination_deg": deg(acos(h[2] / norm(h)))}]
    elif method == "zernike_wavefront_least_squares":
        design = []
        for p, t in zip(col("rho"), map(rad, col("theta_deg"))):
            design.append([1, p * cos(t), p * sin(t), 2 * p * p - 1, p * p * cos(2 * t), p * p * sin(2 * t),
                           (3 * p**3 - 2 * p) * cos(t), (3 * p**3 - 2 * p) * sin(t), 6 * p**4 - 6 * p * p + 1])
        scale = [1, .5, .5, 1 / sqrt(3), 1 / sqrt(6), 1 / sqrt(6), 1 / sqrt(8), 1 / sqrt(8), 1 / sqrt(5)]
        for j, c in enumerate(lsq(design, col("wavefront_waves"))):
            out.append({"j": j + 1, "coefficient": c, "rms_contribution": abs(c) * scale[j]})
    elif method == "strain_rosette_principal_stress":
        for r in rows:
            a, b, c = (float(r[k]) * 1e-6 for k in ("eps_0", "eps_45", "eps_90"))
            g = 2 * b - a - c
            q = 70000 / (1 - 0.33**2)
            sx, sy = q * (a + 0.33 * c), q * (c + 0.33 * a)
            txy = 70000 / (2 * 1.33) * g
            mid, radius = (sx + sy) / 2, hypot((sx - sy) / 2, txy)
            s1, s2 = mid + radius, mid - radius
            out.append({"gauge": r["gauge"], "s1_mpa": s1, "s2_mpa": s2,
                        "von_mises_mpa": sqrt(s1 * s1 - s1 * s2 + s2 * s2),
                        "tresca_mpa": max(s1, s2, 0) - min(s1, s2, 0), "angle_deg": deg(0.5 * atan2(g, a - c))})
    elif method == "lame_thick_cylinder_inverse_pressure":
        r, s = col("radius_mm"), col("hoop_stress_mpa")
        a, b = lsq([[1, x**-2] for x in r], s)
        out = [{"A_mpa": a, "B_n": b, "p_inner_mpa": -(a - b / 2500), "p_outer_mpa": -(a - b / 10000),
                "max_shear_mpa": abs(b) / 2500,
                "rmse_mpa": sqrt(fsum((y - a - b / x**2) ** 2 for x, y in zip(r, s)) / len(r))}]
    elif method == "coulomb_superposition_field_probes":
        k = 8.9875517923e9
        qs = [(float(r["x_m"]), float(r["y_m"]), float(r["charge_nc"]) * 1e-9) for r in rows if r["kind"] == "charge"]
        for r in rows:
            if r["kind"] != "probe":
                continue
            parts = [(float(r["x_m"]) - x, float(r["y_m"]) - y, q) for x, y, q in qs]
            v = k * fsum(q / hypot(x, y) for x, y, q in parts)
            ex = k * fsum(q * x / hypot(x, y) ** 3 for x, y, q in parts)
            ey = k * fsum(q * y / hypot(x, y) ** 3 for x, y, q in parts)
            out.append({"id": r["id"], "potential_v": v, "ex_v_per_m": ex, "ey_v_per_m": ey,
                        "magnitude_v_per_m": hypot(ex, ey), "angle_deg": deg(atan2(ey, ex)) % 360})
    elif method == "biot_savart_polygon_loop_field":
        v = [(float(r["x_m"]), float(r["y_m"]), 0.0) for r in sorted(rows, key=lambda r: int(r["vertex"]))]
        for index, p in enumerate([(0, 0, 0), (0, 0, 0.1), (0.05, 0.02, 0.25)]):
            total = [0.0, 0.0, 0.0]
            for i in range(len(v)):
                a = [v[i][j] - p[j] for j in range(3)]
                b = [v[(i + 1) % len(v)][j] - p[j] for j in range(3)]
                na, nb = norm(a), norm(b)
                f = 1e-7 * 12 * (na + nb) / (na * nb * (na * nb + dot(a, b)))
                total = [t + f * c for t, c in zip(total, cross(a, b))]
            out.append({"point": index + 1, "bx_ut": total[0] * 1e6, "by_ut": total[1] * 1e6, "bz_ut": total[2] * 1e6})
    elif method == "cartesian_multipole_moments":
        k = 8.9875517923e9
        qs = [(float(r["q_nc"]) * 1e-9, [float(r[n]) / 100 for n in ("x_cm", "y_cm", "z_cm")]) for r in rows]
        total = fsum(q for q, _ in qs)
        p = [fsum(q * x[i] for q, x in qs) for i in range(3)]
        quad = [[fsum(q * (3 * x[i] * x[j] - (i == j) * dot(x, x)) for q, x in qs) for j in range(3)] for i in range(3)]
        big = [0.30, 0.20, 0.40]
        d = norm(big)
        n = [x / d for x in big]
        approx = k * (total / d + dot(p, n) / d**2 + 0.5 * fsum(n[i] * quad[i][j] * n[j] for i in range(3) for j in range(3)) / d**3)
        exact = k * fsum(q / norm([big[i] - x[i] for i in range(3)]) for q, x in qs)
        out = [{"total_charge_nc": total * 1e9, "dipole_magnitude_nc_cm": norm(p) * 1e11, "qxx": quad[0][0] * 1e13, "qyy": quad[1][1] * 1e13,
                "qxy": quad[0][1] * 1e13, "qxz": quad[0][2] * 1e13, "qyz": quad[1][2] * 1e13,
                "potential_multipole_v": approx, "potential_exact_v": exact}]
    elif method == "magnetic_dipole_assembly_energy":
        d = [(float(r["x_nm"]) * 1e-9, float(r["y_nm"]) * 1e-9, float(r["mx"]) * 2e-19, float(r["my"]) * 2e-19) for r in rows]
        for i, (x, y, mx, my) in enumerate(d):
            bx, by = [], []
            for j, (u, w, ax, ay) in enumerate(d):
                if i != j:
                    dist = hypot(x - u, y - w)
                    nx, ny = (x - u) / dist, (y - w) / dist
                    proj = ax * nx + ay * ny
                    bx.append(1e-7 / dist**3 * (3 * proj * nx - ax))
                    by.append(1e-7 / dist**3 * (3 * proj * ny - ay))
            b0, b1 = fsum(bx), fsum(by)
            out.append({"id": rows[i]["id"], "interaction_energy_zj": -(mx * b0 + my * b1) * 1e21,
                        "torque_z_zj": (mx * b1 - my * b0) * 1e21})
    elif method == "cylinder_surface_pressure_force_integration":
        t, cp = [rad(x) for x in col("theta_deg")], col("cp")
        step = 2 * pi / len(t)
        cd = 0.5 * step * fsum(c * cos(x) for x, c in zip(t, cp))
        cl = -0.5 * step * fsum(c * sin(x) for x, c in zip(t, cp))
        out = [{"cd": cd, "cl": cl, "circulation_ud": cl / 2}]
    elif method == "boundary_layer_integral_thicknesses":
        y, u = col("y_mm"), [x / 20 for x in col("u_m_s")]

        def integral(f):
            return fsum((y[i + 1] - y[i]) * (f(u[i]) + f(u[i + 1])) / 2 for i in range(len(y) - 1))

        a = integral(lambda s: 1 - s)
        b = integral(lambda s: s * (1 - s))
        out = [{"displacement_mm": a, "momentum_mm": b, "energy_mm": integral(lambda s: s * (1 - s * s)),
                "shape_factor": a / b, "re_theta": 20 * b / 1000 / 1.5e-5}]
    elif method == "schiller_naumann_terminal_velocity":
        for r in rows:
            d, rp, rf, mu = float(r["diameter_um"]) * 1e-6, float(r["particle_density"]), float(r["fluid_density"]), float(r["viscosity"])
            stokes = 9.81 * d * d * (rp - rf) / (18 * mu)
            v = bisect(lambda v: v * (1 + 0.15 * (rf * v * d / mu) ** 0.687) - stokes, 0.0, stokes)
            out.append({"particle": r["particle"], "terminal_velocity_m_s": v, "reynolds": rf * v * d / mu,
                        "stokes_velocity_m_s": stokes})
    elif method == "stokes_polarimetry_ellipse":
        for r in rows:
            a, b, c, d, e, f = (float(r[k]) for k in ("i0", "i45", "i90", "i135", "ircp", "ilcp"))
            s0, s1, s2, s3 = (a + c + b + d + e + f) / 3, a - c, b - d, e - f
            pol = sqrt(s1 * s1 + s2 * s2 + s3 * s3)
            out.append({"beam": r["beam"], "s0": s0, "dop": pol / s0, "azimuth_deg": deg(0.5 * atan2(s2, s1)),
                        "ellipticity_deg": deg(0.5 * asin(s3 / pol))})
    elif method == "jones_calculus_waveplate_train":
        ex, ey = 1 + 0j, 0j
        for r in sorted(rows, key=lambda r: int(r["order"])):
            a = rad(float(r["angle_deg"]))
            c, s = cos(a), sin(a)
            if r["element"] == "polarizer":
                ex, ey = c * c * ex + c * s * ey, c * s * ex + s * s * ey
            else:
                h = rad(float(r["retardance_deg"])) / 2
                u, v = c * ex + s * ey, -s * ex + c * ey
                u, v = u * complex(cos(h), -sin(h)), v * complex(cos(h), sin(h))
                ex, ey = c * u - s * v, s * u + c * v
            i = abs(ex) ** 2 + abs(ey) ** 2
            m = ex.conjugate() * ey
            out.append({"order": int(r["order"]), "intensity": i, "s1": (abs(ex) ** 2 - abs(ey) ** 2) / i,
                        "s2": 2 * m.real / i, "s3": 2 * m.imag / i})
    elif method == "water_wave_dispersion_group_velocity":
        for r in rows:
            period, h = float(r["period_s"]), float(r["depth_m"])
            w = 2 * pi / period
            k = bisect(lambda k: 9.81 * k * tanh(k * h) - w * w, 0.0, w * w / 9.81 + w / sqrt(9.81 * h) + 1)
            c = w / k
            x = 2 * k * h
            cg = c / 2 * (1 + (2 * x * exp(-x) / (1 - exp(-2 * x))))
            out.append({"case": r["case"], "wavelength_m": 2 * pi / k, "phase_speed": c, "group_speed": cg,
                        "shoaling_coefficient": sqrt(9.81 * period / (4 * pi) / cg)})
    elif method == "ising_lattice_energy_flip_acceptance":
        g = [[int(r[f"c{j}"]) for j in range(6)] for r in sorted(rows, key=lambda r: int(r["row"]))]
        energy = -sum(g[i][j] * (g[(i + 1) % 6][j] + g[i][(j + 1) % 6]) for i in range(6) for j in range(6))
        m = sum(map(sum, g))
        energy -= 0.25 * m
        de = [2 * g[i][j] * (g[(i + 1) % 6][j] + g[i - 1][j] + g[i][(j + 1) % 6] + g[i][j - 1] + 0.25)
              for i in range(6) for j in range(6)]
        for t in (1.5, 2.269, 4.0):
            out.append({"temperature": t, "energy": float(energy), "magnetization": m / 36,
                        "mean_acceptance": fsum(min(1.0, exp(-d / t)) for d in de) / 36})
    elif method == "canonical_ensemble_level_thermodynamics":
        levels = list(zip(col("energy_mev"), col("degeneracy")))
        for t in (50, 150, 300, 900):
            kt = 0.08617333262 * t
            z = fsum(g * exp(-e / kt) for e, g in levels)
            u = fsum(g * e * exp(-e / kt) for e, g in levels) / z
            var = fsum(g * (e - u) ** 2 * exp(-e / kt) for e, g in levels) / z
            out.append({"temperature_k": t, "partition_function": z, "mean_energy_mev": u,
                        "heat_capacity_kb": var / kt**2, "entropy_kb": log(z) + u / kt})
    elif method == "finite_square_well_bound_states":
        hbar, q = 1.054571817e-34, 1.602176634e-19
        for r in rows:
            half = float(r["width_nm"]) * 1e-9 / 2
            mass = float(r["mass_ratio"]) * 9.1093837015e-31
            z0 = half * sqrt(2 * mass * float(r["depth_ev"]) * q) / hbar
            energies, n = [], 1
            while (n - 1) * pi / 2 < z0:
                def f(z, odd=n % 2):
                    w = sqrt(max(z0 * z0 - z * z, 0))
                    return z * sin(z) - w * cos(z) if odd else -z * cos(z) - w * sin(z)

                z = bisect(f, (n - 1) * pi / 2, min(n * pi / 2, z0))
                energies.append((hbar * z / half) ** 2 / (2 * mass) / q)
                n += 1
            out.append({"well": r["well"], "state_count": len(energies), "ground_ev": energies[0],
                        "highest_ev": energies[-1]})
    elif method == "detuned_rabi_level_dynamics":
        g, e = 1 + 0j, 0j
        for r in rows:
            om, de = 2 * pi * float(r["rabi_mhz"]), 2 * pi * float(r["detuning_mhz"])
            w = hypot(om, de)
            a = w * float(r["duration_us"]) / 2
            c, x, z = cos(a), sin(a) * om / w, sin(a) * de / w
            g, e = (c - 1j * z) * g - 1j * x * e, -1j * x * g + (c + 1j * z) * e
            m = g.conjugate() * e
            out.append({"pulse": r["pulse"], "excited_population": abs(e) ** 2, "u": 2 * m.real, "v": 2 * m.imag})
    elif method == "nelson_riley_cubic_lattice_parameter":
        x, y = [], []
        for r in rows:
            t = rad(float(r["two_theta_deg"]) / 2)
            x.append(0.5 * (cos(t) ** 2 / sin(t) + cos(t) ** 2 / t))
            y.append(1.5406 * sqrt(sum(int(r[k]) ** 2 for k in "hkl")) / (2 * sin(t)))
        a, b = lsq([[1, v] for v in x], y)
        out = [{"lattice_parameter_a": a, "slope": b,
                "rmse_a": sqrt(fsum((q - a - b * v) ** 2 for v, q in zip(x, y)) / len(x))}]
    elif method == "williamson_hall_size_strain":
        t = [rad(v / 2) for v in col("two_theta_deg")]
        beta = [rad(sqrt(a * a - b * b)) for a, b in zip(col("fwhm_measured_deg"), col("fwhm_instrument_deg"))]
        a, b = lsq([[1, 4 * sin(v)] for v in t], [w * cos(v) for v, w in zip(t, beta)])
        out = [{"crystallite_size_nm": 0.9 * 0.15406 / a, "microstrain": b,
                "scherrer_first_nm": 0.9 * 0.15406 / (beta[0] * cos(t[0]))}]
    elif method == "virial_theorem_cluster_mass":
        x, y, v = col("x_mpc"), col("y_mpc"), col("velocity_km_s")
        n = len(v)
        mean = fsum(v) / n
        sigma = sqrt(fsum((a - mean) ** 2 for a in v) / (n - 1))
        radius = n * (n - 1) / 2 / fsum(1 / hypot(x[i] - x[j], y[i] - y[j]) for i in range(n) for j in range(i + 1, n))
        out = [{"sigma_km_s": sigma, "harmonic_radius_mpc": radius,
                "virial_mass_msun": 3 * pi * sigma**2 * radius / (2 * 4.30091e-9),
                "crossing_time_gyr": radius / (sqrt(3) * sigma) * 977.79222}]
    else:
        raise ValueError(method)
    return out
