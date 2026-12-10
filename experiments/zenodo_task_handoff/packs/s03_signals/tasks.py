"""Synthetic signal, image, coding, communication and control method tasks."""
from fractions import Fraction
from math import atan2, ceil, cos, exp, factorial, floor, fsum, log, log2, pi, sin, sqrt

CASES = {}
INPUTS = {}


def _case(name, inp, notebook, cell, question, why):
    CASES[name] = {"data": "synthetic", "input": inp, "notebook": notebook,
                   "cell": cell, "question": question, "why": why}


def _csv(header, rows):
    return header + "\n" + "".join(",".join(str(v) for v in r) + "\n" for r in rows)


def _noise(i):
    return ((i * 37 + 11) % 23 - 11) / 11


# ---------------- audio ----------------
INPUTS["audio"] = _csv("n,x", [(i, round(0.6 * sin(2 * pi * i / 16) + 0.25 * sin(2 * pi * 3 * i / 16 + 0.7)
                                        + 0.05 * _noise(i), 4)) for i in range(64)])

_case("mu_law_companding_quantization", "audio", "824", 4,
      "Column x is an audio signal ordered by n, with |x|<1. Apply mu-law companding with mu=255: c=sign(x)*ln(1+mu*|x|)/ln(1+mu). Quantize c with a 4-bit uniform mid-rise quantizer on [-1,1]: step d=2/16, index k=min(15,max(0,floor((c+1)/d))), cq=-1+(k+0.5)*d. Expand y=sign(cq)*((1+mu)^|cq|-1)/mu. Return one row with sqnr_db (number, 10*log10(sum x^2 / sum (x-y)^2)), max_abs_error (number, max |x-y|), distinct_codes (integer, number of distinct k used).",
      "Logarithmic companding allocates quantizer resolution by amplitude.")

_case("adaptive_delta_modulation_jayant", "audio", "824", 4,
      "Encode column x (ordered by n) with Jayant one-bit adaptive delta modulation. State starts with estimate e=0, step s=0.1, previous bit undefined. For each sample: bit b=+1 if x>=e else -1. If a previous bit exists, multiply s by 1.5 when b equals it and by 1/1.5 otherwise, then clip s to [0.02,0.5]. Then set e=e+b*s and remember b. The reconstruction of that sample is the new e. Return one row with mse (number, mean squared x-e), final_step (number), plus_bits (integer, count of b=+1), bit_changes (integer, number of samples whose bit differs from the previous sample's bit).",
      "Step size is adapted backward from the transmitted bit pattern, a waveform coding scheme.")

_case("goertzel_tone_detection", "audio", "824", 4,
      "Treat column x (ordered by n, N samples) as one block. For each DFT bin k in 3,4,5,11,12 (in this order) run the Goertzel recursion s[n]=x[n]+2*cos(2*pi*k/N)*s[n-1]-s[n-2] with zero initial states, and compute power=s[N-1]^2+s[N-2]^2-2*cos(2*pi*k/N)*s[N-1]*s[N-2]. Return one row per bin with k (integer), power (number), energy_fraction (number, 2*power/(N*sum x^2)).",
      "A second-order resonator evaluates single DFT bins for tone detection.")

_case("yin_cumulative_mean_pitch_period", "audio", "824", 4,
      "Estimate the period of column x (ordered by n) with the YIN difference function. Use window W=32 starting at index 0 and lags tau=1..30: d(tau)=sum_{j=0}^{W-1} (x[j]-x[j+tau])^2. Cumulative mean normalized difference: dn(tau)=d(tau)*tau/sum_{i=1}^{tau} d(i). Choose the first lag with dn<0.2, then keep increasing the lag while the next dn is strictly smaller (never beyond 30); if no lag is below 0.2 choose the smallest lag with minimal dn. Refine by a parabola through dn at lag-1, lag, lag+1 (only if 2<=lag<=29): refined=lag+0.5*(a-c)/(a-2b+c). Return one row with lag (integer), dn_at_lag (number), refined_period (number).",
      "Cumulative-mean normalization suppresses the zero-lag bias of autocorrelation pitch detectors.")

# ---------------- FM ----------------
FS = 2000
INPUTS["fm"] = _csv("n,y", [(i, round(sin(2 * pi * 250 * i / FS + 1.5 * sin(2 * pi * 31.25 * i / FS)), 6)) for i in range(128)])

_case("hilbert_analytic_instantaneous_frequency", "fm", "20511", 1,
      "Column y (ordered by n, N=128 samples at 2000 Hz) is an FM signal. Build the analytic signal by the DFT method: Y[k]=sum y[n]exp(-2*pi*i*k*n/N); multiply Y[0] and Y[N/2] by 1, bins 1..N/2-1 by 2, bins above N/2 by 0; inverse DFT (divide by N) gives z. For n=0..N-2 the instantaneous frequency is f[n]=arg(z[n+1]*conj(z[n]))*2000/(2*pi) with arg in (-pi,pi]. Return one row with mean_frequency_hz, min_frequency_hz, max_frequency_hz, mean_envelope (mean |z| over all N samples), all numbers.",
      "The Hilbert transform yields instantaneous phase and envelope of a modulated carrier.")

_case("iq_quadrature_fm_discriminator", "fm", "20511", 1,
      "Column y (ordered by n, sample rate 2000 Hz) is an FM signal with carrier 250 Hz. Mix down: I[n]=2*y[n]*cos(2*pi*250*n/2000), Q[n]=-2*y[n]*sin(2*pi*250*n/2000). Low-pass both with a causal moving average of length 4 (the mean of samples n-3..n), producing outputs only for n>=3. For consecutive outputs m-1,m compute the cross-product discriminator f[m]=(I[m-1]*Q[m]-Q[m-1]*I[m])/(I[m]^2+Q[m]^2)*2000/(2*pi), using filtered I and Q (m>=4). Return one row with mean_deviation_hz (mean f), rms_deviation_hz (sqrt of mean f^2), peak_deviation_hz (max |f|), all numbers.",
      "A quadrature receiver recovers the message from the rotation rate of the baseband phasor.")

_case("second_order_phase_locked_loop", "fm", "20511", 1,
      "Track column y (ordered by n, sample rate 2000 Hz) with a digital phase-locked loop. Initialize theta=0 and integrator v=0. For each sample in order: phase error e=y[n]*cos(theta); v=v+0.02*e; u=0.2*e+v; then theta=theta+2*pi*250/2000+u (radians, no wrapping). Record u for each sample. Return one row with final_integrator (v), final_phase_rad (theta), mean_control_last64 (mean of the last 64 u), rms_error_last64 (sqrt of mean e^2 over the last 64 samples), all numbers.",
      "A feedback loop with proportional-integral filter synchronizes an oscillator to the carrier phase.")

INPUTS["tones"] = _csv("setting,carrier_hz,message_hz,beta", [(1, 220, 20, 0.5), (2, 220, 40, 1.0), (3, 400, 30, 2.0), (4, 600, 50, 3.5), (5, 900, 15, 5.0)])

_case("bessel_sideband_fm_bandwidth", "tones", "20511", 1,
      "Each row describes tone FM sin(2*pi*fc*t+beta*sin(2*pi*fm*t)) with fc=carrier_hz, fm=message_hz. Sideband n has amplitude J_n(beta), the Bessel function of the first kind (power series sum_m (-1)^m (beta/2)^(2m+n)/(m!(m+n)!), converged). Find the smallest integer K>=0 with J_0^2+2*sum_{n=1}^{K} J_n^2 >= 0.99. Return one row per setting in ascending setting with setting (integer), carrier_amplitude (number, J_0), significant_pairs (integer K), bandwidth_hz (number, 2*K*fm), carson_bandwidth_hz (number, 2*(beta+1)*fm).",
      "Exact Bessel sideband power gives the occupied bandwidth, compared with Carson's rule.")


# ---------------- grayscale image ----------------
def _img(i, j):
    v = 60 + (110 if 3 <= i <= 8 and 4 <= j <= 9 else 0) + 3 * j + 2 * i + (i * 7 + j * 13) % 9
    return v


INPUTS["gray"] = _csv("row,col,value", [(i, j, _img(i, j)) for i in range(12) for j in range(12)])
_G = "The CSV holds a 12x12 grayscale image (row, col, integer value). "

_case("harris_stephens_corner_response", "gray", "20363", 1,
      _G + "Compute Sobel derivatives at pixels with 1<=row,col<=10 using kernels gx=[[-1,0,1],[-2,0,2],[-1,0,1]] (as correlation, x along columns) and gy equal to its transpose (y along increasing row), without normalization. For each center with 2<=row,col<=9, sum gx^2, gy^2, gx*gy over its 3x3 neighbourhood with unit weights, giving the structure tensor M, and R=det(M)-0.04*trace(M)^2. Return the 4 centers with the largest R, ordered by R descending then row then col, with row, col (integers), response (number R).",
      "The structure tensor determinant-trace criterion detects corners rather than edges.")

_case("otsu_between_class_variance_threshold", "gray", "20363", 1,
      _G + "Find Otsu's threshold over integer t from min(value) to max(value)-1: class 0 is value<=t, class 1 is value>t, w0,w1 are pixel fractions and the criterion is w0*w1*(mu0-mu1)^2. Choose the smallest t attaining the maximum. Return one row with threshold (integer), between_class_variance (number), separability (number, criterion divided by the population variance of all values), foreground_pixels (integer, count value>t).",
      "Threshold selection maximizes between-class variance of the grey-level histogram.")

_case("keys_cubic_convolution_resampling", "gray", "20363", 1,
      _G + "Interpolate the image with Keys cubic convolution, a=-0.5: W(s)=(a+2)|s|^3-(a+3)|s|^2+1 for |s|<=1, a|s|^3-5a|s|^2+8a|s|-4a for 1<|s|<2, else 0. The value at (r,c) is sum over the 4x4 neighbours i=floor(r)-1..floor(r)+2, j=floor(c)-1..floor(c)+2 of value[i][j]*W(r-i)*W(c-j). Evaluate in this order at (2.5,3.5), (3.25,4.75), (7.5,9.25), (8.75,3.5), (5.4,5.6). Return one row per point with point (integer 1..5), cubic_value (number), bilinear_difference (number, cubic value minus standard bilinear interpolation).",
      "A piecewise-cubic interpolation kernel with third-order accuracy resamples images.")

_case("loco_i_median_edge_prediction", "gray", "20363", 1,
      _G + "Apply the LOCO-I (JPEG-LS) median edge detector predictor to pixels with row>=1 and col>=1 (using original values): a=left, b=above, c=above-left; prediction=min(a,b) if c>=max(a,b), max(a,b) if c<=min(a,b), else a+b-c. Residual e=value-prediction. Return one row with mean_abs_residual (number), residual_entropy_bits (number, base-2 plug-in entropy of the residual histogram), raw_entropy_bits (number, same entropy of the original values of those same pixels), zero_residuals (integer).",
      "Context-switching nonlinear prediction decorrelates images for lossless coding.")

# ---------------- second image ----------------
INPUTS["texture"] = _csv("row,col,level", [(i, j, (i * i + 3 * j + (i * j) // 3) % 8 if (i < 5 or j < 6) else (i + j) // 3 % 8) for i in range(10) for j in range(10)])
_T = "The CSV holds a 10x10 image of intensity levels 0..7 (row, col, level). "

_case("histogram_equalization_cdf_mapping", "texture", "20314", 1,
      _T + "Apply global histogram equalization: with cdf(k) the number of pixels <=k and cdf_min the cdf of the smallest occurring level, map T(k)=floor((cdf(k)-cdf_min)/(N-cdf_min)*7+0.5). Return one row per level 0..7 in order, with level (integer), count (integer), mapped_level (integer; use 0 for levels below the smallest occurring one), cdf_fraction (number, cdf(k)/N).",
      "A monotone transform from the empirical CDF flattens the intensity distribution.")

_case("haralick_glcm_texture_features", "texture", "20314", 1,
      _T + "Build the grey-level co-occurrence matrix for horizontal offset (0,1), counted symmetrically (each adjacent pair adds to (a,b) and (b,a)), normalized to probabilities p. Return one row with contrast (sum p*(a-b)^2), homogeneity (sum p/(1+(a-b)^2)), angular_second_moment (sum p^2), entropy_bits (-sum p*log2 p over p>0), correlation (sum p*(a-m)*(b-m)/v, with m and v the marginal mean and variance), all numbers.",
      "Second-order co-occurrence statistics quantify image texture.")

_case("bilateral_edge_preserving_filter", "texture", "20314", 1,
      _T + "Apply a bilateral filter with a 3x3 window, spatial sigma 1.0 and range sigma 1.5: output at p is sum_q w*I[q]/sum_q w with w=exp(-||p-q||^2/(2*1.0^2)-(I[p]-I[q])^2/(2*1.5^2)); windows are truncated at the borders, one pass. Return one row for each of the pixels (1,1), (3,7), (5,5), (7,2), (8,8) in that order with row, col (integers), filtered (number).",
      "Weights combining spatial and intensity proximity smooth noise while keeping edges.")


# ---------------- binary mask ----------------
def _mask(i, j):
    body = ((i - 6) ** 2) / 20 + ((j - 6) ** 2) / 12 <= 1 or (5 <= i <= 7 and 8 <= j <= 13) or (i <= 3 and 10 <= j <= 11 and i >= 1)
    hole = (i, j) in ((6, 5), (4, 6))
    speck = (i, j) in ((1, 1), (11, 12), (12, 2))
    return int((body and not hole) or speck)


INPUTS["mask"] = _csv("row,col,inside", [(i, j, _mask(i, j)) for i in range(14) for j in range(15)])
_M = "The CSV holds a 14x15 binary image (row, col, inside=1 foreground). "

_case("morphological_opening_closing", "mask", "20433", 1,
      _M + "Use the plus-shaped structuring element (center and 4 neighbours); pixels outside the image count as background. Erosion keeps a pixel if all 5 positions are foreground; dilation sets a pixel if any of the 5 is foreground (result restricted to the image). Compute opening (erosion then dilation) and closing (dilation then erosion) of the original. Return rows for operation original, opening, closing in that order with operation (string), foreground (integer), components (integer, 4-connected foreground components).",
      "Set-based morphological filters remove specks or fill holes according to a structuring element.")

_case("chamfer_3_4_distance_transform", "mask", "20433", 1,
      _M + "Compute the 3-4 chamfer distance of every foreground pixel to the nearest background pixel: the length of the shortest 8-connected path with step cost 3 horizontally/vertically and 4 diagonally; background pixels have 0, and all positions outside the image are also background. Return one row with max_distance (integer), sum_distance (integer, over foreground), max_row, max_col (integers, first maximal pixel in row-major order), pixels_at_distance_3 (integer).",
      "Integer local costs approximate Euclidean distance to the object boundary.")

_case("zhang_suen_skeleton_thinning", "mask", "20433", 1,
      _M + "Thin the foreground with the Zhang-Suen algorithm (outside is background). Neighbours P2..P9 run clockwise from north (N,NE,E,SE,S,SW,W,NW). B=number of foreground neighbours, A=number of 0-to-1 transitions in the cyclic sequence P2..P9,P2. Subiteration 1 deletes foreground pixels with 2<=B<=6, A=1, P2*P4*P6=0, P4*P6*P8=0; subiteration 2 uses P2*P4*P8=0 and P2*P6*P8=0. Deletions in each subiteration are simultaneous. Repeat both until a full pass deletes nothing. Return one row with skeleton_pixels (integer), passes_with_deletions (integer), endpoints (integer, skeleton pixels with B=1), row_sum, col_sum (integers, sums of skeleton coordinates).",
      "Topology-preserving parallel thinning extracts a one-pixel skeleton.")

_case("hu_moment_shape_invariants", "mask", "20433", 1,
      _M + "Using all foreground pixels (x=col, y=row), compute central moments mu_pq=sum (x-xbar)^p (y-ybar)^q and normalized eta_pq=mu_pq/mu00^(1+(p+q)/2). Return one row with hu1=eta20+eta02, hu2=(eta20-eta02)^2+4*eta11^2, hu3=(eta30-3*eta12)^2+(3*eta21-eta03)^2, hu4=(eta30+eta12)^2+(eta21+eta03)^2, orientation_rad (0.5*atan2(2*mu11, mu20-mu02)), all numbers.",
      "Moment invariants describe shape independently of translation, scale and rotation.")

# ---------------- digit image coding ----------------
_digit = ["00055000", "00ceff50", "05f00af0", "04c008f0", "058009c0", "04b01c70", "02e5ac00", "006da000"]
_PIX = [int(ch, 16) for line in _digit for ch in line]
INPUTS["digit"] = _csv("index,intensity", list(enumerate(_PIX)))
_D = "The CSV holds an 8x8 digit image flattened row-major (index, integer intensity 0..16 scale). "

_case("huffman_prefix_code_lengths", "digit", "4422", 4,
      _D + "Build a binary Huffman code for the symbol distribution of intensities (only occurring values). Return one row with symbols (integer, distinct values), total_encoded_bits (integer, sum count*code length over the image; this is unique regardless of tie-breaking), average_length (number, bits per pixel), entropy_bits (number, base 2), redundancy_bits (number, average_length minus entropy).",
      "Greedy merging yields an optimal prefix code approaching the source entropy.")

_case("static_arithmetic_coding_interval", "digit", "4422", 4,
      _D + "Binarize each pixel: bit=1 if intensity>0 else 0. Arithmetic-code the first 24 bits in index order with a fixed model P(0)=5/8, P(1)=3/8, using exact arithmetic on [0,1): symbol 0 takes the lower 5/8 of the current interval, symbol 1 the upper 3/8. Let L be the final low and w the width. Return one row with ones (integer), low (number), ideal_bits (number, -log2 w), code_length (integer, the smallest k such that some integer m has [m/2^k,(m+1)/2^k) inside [L,L+w)).",
      "Arithmetic coding maps a whole message to one subinterval with near-entropy length.")

_case("lzw_dictionary_compression", "digit", "4422", 4,
      _D + "Compress the intensity sequence with LZW. The initial dictionary maps single symbols 0..16 to codes 0..16; new phrases receive codes 17,18,... with no size limit. Standard greedy parsing: while w+k is in the dictionary extend w, else emit code(w), add w+k, set w=k; emit the final w. Return one row with emitted_codes (integer), dictionary_size (integer), longest_phrase_emitted (integer, symbols), sum_of_codes (integer), compression_ratio (number, 64*5 divided by emitted_codes*ceil(log2(dictionary_size))).",
      "Dictionary-based universal coding learns repeated phrases adaptively.")

_case("golomb_rice_run_length_coding", "digit", "4422", 4,
      _D + "Binarize (1 if intensity>0). Form the lengths of zero-runs preceding each 1: for every 1, the number of 0s since the previous 1 (or since the start); ignore trailing zeros. Rice-code each length r with parameter k, costing floor(r/2^k)+1+k bits. Return one row per k=0,1,2,3 in order with k (integer), total_bits (integer), bits_per_run (number).",
      "Golomb-Rice codes are tuned prefix codes for geometrically distributed run lengths.")


# ---------------- piecewise signals ----------------
def _level(i):
    return 0.0 if i < 20 else 2.0 if i < 40 else -1.0 if i < 52 else 1.0


_sig = [round(_level(i) + 0.4 * _noise(i) + (5 if i in (9, 33) else -4 if i == 47 else 0), 4) for i in range(64)]
INPUTS["steps"] = _csv("t,signal", list(enumerate(_sig)))

_case("donoho_johnstone_visushrink_haar", "steps", "4867", 1,
      "Denoise column signal (ordered by t, 64 samples) with an orthonormal Haar wavelet transform of 3 levels: a=(x0+x1)/sqrt2, d=(x0-x1)/sqrt2 on consecutive pairs, repeated on a. Estimate sigma=median(|finest-level d|)/0.6745. Soft-threshold all detail coefficients at all 3 levels with lambda=sigma*sqrt(2*ln 64); keep approximations; invert. Return one row with sigma, threshold (numbers), nonzero_details (integer after thresholding), removed_energy (number, sum (x-xhat)^2), xhat_first, xhat_t30 (numbers, reconstruction at t=0 and t=30).",
      "Universal soft thresholding of wavelet coefficients performs adaptive nonlinear denoising.")

_case("hampel_identifier_impulse_filter", "steps", "4867", 1,
      "Apply a Hampel filter to column signal (ordered by t) with half-window 3, truncated at the edges, always using original values: m=median of window, S=1.4826*median(|x_j-m|) over the window. If |x_t-m|>3*S replace x_t by m. Return one row per replaced sample in ascending t with t (integer), original, replacement, robust_scale (numbers).",
      "A moving median/MAD rule removes impulsive outliers while preserving steps.")

INPUTS["pulse"] = _csv("t,received,template", [(i, round(0.8 * _noise(i) + ([1, 1, 1, -1, -1, 1, -1][i - 23] * 1.5 if 23 <= i < 30 else 0), 4),
                                               [1, 1, 1, -1, -1, 1, -1][i] if i < 7 else "") for i in range(48)])

_case("matched_filter_barker_detection", "pulse", "4867", 1,
      "Column template is non-empty only in the first rows and holds a Barker-7 pulse h (in order of t); column received is the signal r (ordered by t). For each lag k with k+len(h)<=len(r) compute y[k]=sum_j h[j]*r[k+j] and normalized correlation rho[k]=y[k]/sqrt(sum h^2 * sum_j r[k+j]^2). Return one row with peak_lag (integer, smallest k maximizing y), peak_output (number), peak_correlation (rho at peak_lag), largest_sidelobe (number, max |y[k]| over |k-peak_lag|>=7), amplitude_estimate (number, peak_output/sum h^2).",
      "Correlating with the known waveform maximizes output SNR in white noise.")

_u = [round(sin(0.9 * i) + 0.6 * _noise(i * 3 + 1), 4) for i in range(60)]
_d = [round(0.8 * _u[i] - 0.5 * (_u[i - 1] if i else 0) + 0.25 * (_u[i - 2] if i > 1 else 0) + 0.05 * _noise(i + 5), 4) for i in range(60)]
INPUTS["adaptive"] = _csv("t,reference,desired", [(i, _u[i], _d[i]) for i in range(60)])

_case("normalized_lms_system_identification", "adaptive", "4867", 1,
      "Identify a 3-tap FIR filter from reference u to desired d (ordered by t) with normalized LMS. Start w=(0,0,0). For each t from 0: regressor v=(u_t,u_{t-1},u_{t-2}) with u at negative times 0; e=d_t-w.v; w=w+0.5*e*v/(0.001+v.v). One pass. Return one row with w0, w1, w2 (final weights), mse_first20 and mse_last20 (mean squared a-priori error e over the first and last 20 samples), all numbers.",
      "Stochastic-gradient adaptation with power normalization identifies an unknown channel online.")


# ---------------- Lorenz control ----------------
INPUTS["lorenz"] = _csv("parameter,value", [("sigma", 10), ("rho", 14), ("beta", 2.5)])
_L = "Rows give Lorenz parameters sigma, rho, beta for x'=sigma(y-x), y'=x(rho-z)-y, z'=xy-beta z. "

_case("ackermann_pole_placement_lorenz", "lorenz", "20434", 1,
      _L + "Linearize at the equilibrium x=y=+sqrt(beta(rho-1)), z=rho-1, giving A. The control enters the y equation, B=(0,1,0)^T, with u=-K*(state deviation). Choose K so the eigenvalues of A-BK are -2, -3, -4. Return one row with k_x, k_y, k_z (the gain K), controllability_determinant (det[B, AB, A^2 B]), all numbers.",
      "State-feedback pole assignment stabilizes a chosen equilibrium.")

_case("lyapunov_h2_norm_lorenz", "lorenz", "20434", 1,
      _L + "Linearize at the equilibrium x=y=+sqrt(beta(rho-1)), z=rho-1, giving A (stable for these values). With disturbance input B=(0,1,0)^T and output C=(1,0,0), solve A P + P A^T + B B^T = 0 for the controllability Gramian P. Return one row with p_xx, p_yy, p_zz (diagonal of P), trace_p, h2_norm (sqrt(C P C^T)), all numbers.",
      "The Lyapunov-equation Gramian gives the H2 gain from noise to output.")

_case("discrete_lqr_riccati_lorenz_origin", "lorenz", "20434", 1,
      _L + "Linearize at the origin giving A (use the given rho), discretize by forward Euler with h=0.05: Ad=I+h*A, Bd=h*(0,1,0)^T. Solve the discrete-time LQR problem with Q=I (3x3) and R=0.1 (no factor h): P is the stabilizing solution of P=Q+Ad^T P Ad - Ad^T P Bd (R+Bd^T P Bd)^-1 Bd^T P Ad, iterated to full convergence, and K=(R+Bd^T P Bd)^-1 Bd^T P Ad. Return one row with k_x, k_y, k_z, trace_p, closed_loop_trace (trace of Ad-Bd K), all numbers.",
      "Optimal quadratic regulation from the Riccati fixed point balances state error and effort.")


def _median(v):
    s = sorted(v)
    n = len(s)
    return s[n // 2] if n % 2 else (s[n // 2 - 1] + s[n // 2]) / 2


def _entropy(values):
    c = {}
    for v in values:
        c[v] = c.get(v, 0) + 1
    n = len(values)
    return -fsum(k / n * log2(k / n) for k in c.values())


def _solve(a, b):
    n = len(b)
    m = [list(a[i]) + [b[i]] for i in range(n)]
    for i in range(n):
        p = max(range(i, n), key=lambda r: abs(m[r][i]))
        m[i], m[p] = m[p], m[i]
        for r in range(n):
            if r != i:
                f = m[r][i] / m[i][i]
                m[r] = [x - f * y for x, y in zip(m[r], m[i])]
    return [m[i][n] / m[i][i] for i in range(n)]


def _mm(a, b):
    return [[fsum(a[i][k] * b[k][j] for k in range(len(b))) for j in range(len(b[0]))] for i in range(len(a))]


def _tr(a):
    return [list(r) for r in zip(*a)]


def _audio(method, x):
    n = len(x)
    if method == "mu_law_companding_quantization":
        ys, ks = [], []
        for v in x:
            c = (1 if v >= 0 else -1) * log(1 + 255 * abs(v)) / log(256)
            k = min(15, max(0, floor((c + 1) * 8)))
            q = -1 + (k + 0.5) / 8
            ys.append((1 if q >= 0 else -1) * (256 ** abs(q) - 1) / 255)
            ks.append(k)
        err = fsum((a - b) ** 2 for a, b in zip(x, ys))
        return [{"sqnr_db": 10 * log(fsum(a * a for a in x) / err) / log(10),
                 "max_abs_error": max(abs(a - b) for a, b in zip(x, ys)), "distinct_codes": len(set(ks))}]
    if method == "adaptive_delta_modulation_jayant":
        e, s, prev, plus, changes, errs = 0.0, 0.1, None, 0, 0, []
        for v in x:
            b = 1 if v >= e else -1
            if prev is not None:
                s = min(0.5, max(0.02, s * 1.5 if b == prev else s / 1.5))
                changes += b != prev
            e += b * s
            prev = b
            plus += b == 1
            errs.append((v - e) ** 2)
        return [{"mse": fsum(errs) / n, "final_step": s, "plus_bits": plus, "bit_changes": changes}]
    if method == "goertzel_tone_detection":
        out = []
        for k in (3, 4, 5, 11, 12):
            c = 2 * cos(2 * pi * k / n)
            s1 = s2 = 0.0
            for v in x:
                s1, s2 = v + c * s1 - s2, s1
            p = s1 * s1 + s2 * s2 - c * s1 * s2
            out.append({"k": k, "power": p, "energy_fraction": 2 * p / (n * fsum(v * v for v in x))})
        return out
    d = [0.0] + [fsum((x[j] - x[j + t]) ** 2 for j in range(32)) for t in range(1, 31)]
    dn = [1.0] + [d[t] * t / fsum(d[1:t + 1]) for t in range(1, 31)]
    lag = next((t for t in range(1, 31) if dn[t] < 0.2), None)
    if lag is None:
        lag = min(range(1, 31), key=lambda t: dn[t])
    else:
        while lag < 30 and dn[lag + 1] < dn[lag]:
            lag += 1
    ref = float(lag)
    if 2 <= lag <= 29:
        a, b, c = dn[lag - 1], dn[lag], dn[lag + 1]
        ref = lag + 0.5 * (a - c) / (a - 2 * b + c)
    return [{"lag": lag, "dn_at_lag": dn[lag], "refined_period": ref}]


def _fm(method, rows):
    if method == "bessel_sideband_fm_bandwidth":
        out = []
        for r in sorted(rows, key=lambda r: int(r["setting"])):
            b, fm = float(r["beta"]), float(r["message_hz"])

            def j(k):
                return fsum((-1) ** m * (b / 2) ** (2 * m + k) / (factorial(m) * factorial(m + k)) for m in range(40))

            total, k = j(0) ** 2, 0
            while total < 0.99:
                k += 1
                total += 2 * j(k) ** 2
            out.append({"setting": int(r["setting"]), "carrier_amplitude": j(0), "significant_pairs": k,
                        "bandwidth_hz": 2 * k * fm, "carson_bandwidth_hz": 2 * (b + 1) * fm})
        return out
    y = [float(r["y"]) for r in rows]
    n = len(y)
    if method == "hilbert_analytic_instantaneous_frequency":
        tw = [complex(cos(2 * pi * k / n), -sin(2 * pi * k / n)) for k in range(n)]
        spec = [sum(y[t] * tw[k * t % n] for t in range(n)) for k in range(n)]
        for k in range(n):
            spec[k] *= 1 if k in (0, n // 2) else 2 if k < n // 2 else 0
        z = [sum(spec[k] * tw[k * t % n].conjugate() for k in range(n)) / n for t in range(n)]
        f = []
        for t in range(n - 1):
            p = z[t + 1] * z[t].conjugate()
            f.append(atan2(p.imag, p.real) * 2000 / (2 * pi))
        return [{"mean_frequency_hz": fsum(f) / len(f), "min_frequency_hz": min(f), "max_frequency_hz": max(f),
                 "mean_envelope": fsum(abs(v) for v in z) / n}]
    if method == "iq_quadrature_fm_discriminator":
        i = [2 * y[t] * cos(2 * pi * 250 * t / 2000) for t in range(n)]
        q = [-2 * y[t] * sin(2 * pi * 250 * t / 2000) for t in range(n)]
        a = [fsum(i[t - 3:t + 1]) / 4 for t in range(3, n)]
        b = [fsum(q[t - 3:t + 1]) / 4 for t in range(3, n)]
        f = [(a[m - 1] * b[m] - b[m - 1] * a[m]) / (a[m] ** 2 + b[m] ** 2) * 2000 / (2 * pi) for m in range(1, len(a))]
        return [{"mean_deviation_hz": fsum(f) / len(f), "rms_deviation_hz": sqrt(fsum(v * v for v in f) / len(f)),
                 "peak_deviation_hz": max(abs(v) for v in f)}]
    th = v = 0.0
    us, es = [], []
    for s in y:
        e = s * cos(th)
        v += 0.02 * e
        u = 0.2 * e + v
        th += 2 * pi * 250 / 2000 + u
        us.append(u)
        es.append(e)
    return [{"final_integrator": v, "final_phase_rad": th, "mean_control_last64": fsum(us[-64:]) / 64,
             "rms_error_last64": sqrt(fsum(e * e for e in es[-64:]) / 64)}]


def _gray(method, g):
    if method == "harris_stephens_corner_response":
        gx, gy = {}, {}
        for i in range(1, 11):
            for j in range(1, 11):
                gx[i, j] = sum(w * (g[i + o, j + 1] - g[i + o, j - 1]) for o, w in ((-1, 1), (0, 2), (1, 1)))
                gy[i, j] = sum(w * (g[i + 1, j + o] - g[i - 1, j + o]) for o, w in ((-1, 1), (0, 2), (1, 1)))
        res = []
        for i in range(2, 10):
            for j in range(2, 10):
                nb = [(i + a, j + b) for a in (-1, 0, 1) for b in (-1, 0, 1)]
                xx = sum(gx[p] ** 2 for p in nb)
                yy = sum(gy[p] ** 2 for p in nb)
                xy = sum(gx[p] * gy[p] for p in nb)
                res.append((-(25 * (xx * yy - xy * xy) - (xx + yy) ** 2), i, j))
        return [{"row": i, "col": j, "response": -r / 25} for r, i, j in sorted(res)[:4]]
    vals = list(g.values())
    n = len(vals)
    if method == "otsu_between_class_variance_threshold":
        best = None
        for t in range(min(vals), max(vals)):
            a = [v for v in vals if v <= t]
            b = [v for v in vals if v > t]
            c = Fraction(len(a) * len(b), n * n) * (Fraction(sum(a), len(a)) - Fraction(sum(b), len(b))) ** 2
            if best is None or c > best[0]:
                best = (c, t, len(b))
        mean = Fraction(sum(vals), n)
        var = sum((v - mean) ** 2 for v in vals) / n
        return [{"threshold": best[1], "between_class_variance": float(best[0]),
                 "separability": float(best[0] / var), "foreground_pixels": best[2]}]
    if method == "keys_cubic_convolution_resampling":
        def w(s):
            s = abs(s)
            if s <= 1:
                return 1.5 * s ** 3 - 2.5 * s ** 2 + 1
            return -0.5 * s ** 3 + 2.5 * s ** 2 - 4 * s + 2 if s < 2 else 0.0

        out = []
        for k, (r, c) in enumerate([(2.5, 3.5), (3.25, 4.75), (7.5, 9.25), (8.75, 3.5), (5.4, 5.6)], 1):
            i0, j0 = floor(r), floor(c)
            cub = fsum(g[i, j] * w(r - i) * w(c - j) for i in range(i0 - 1, i0 + 3) for j in range(j0 - 1, j0 + 3))
            a, b = r - i0, c - j0
            lin = (g[i0, j0] * (1 - a) * (1 - b) + g[i0 + 1, j0] * a * (1 - b)
                   + g[i0, j0 + 1] * (1 - a) * b + g[i0 + 1, j0 + 1] * a * b)
            out.append({"point": k, "cubic_value": cub, "bilinear_difference": cub - lin})
        return out
    res, raw = [], []
    for i in range(1, 12):
        for j in range(1, 12):
            a, b, c = g[i, j - 1], g[i - 1, j], g[i - 1, j - 1]
            p = min(a, b) if c >= max(a, b) else max(a, b) if c <= min(a, b) else a + b - c
            res.append(g[i, j] - p)
            raw.append(g[i, j])
    return [{"mean_abs_residual": sum(map(abs, res)) / len(res), "residual_entropy_bits": _entropy(res),
             "raw_entropy_bits": _entropy(raw), "zero_residuals": res.count(0)}]


def _texture(method, g):
    n = len(g)
    if method == "histogram_equalization_cdf_mapping":
        counts = [list(g.values()).count(k) for k in range(8)]
        cmin = next(c for c in counts if c)
        out, cdf = [], 0
        for k, c in enumerate(counts):
            cdf += c
            out.append({"level": k, "count": c,
                        "mapped_level": floor(Fraction((cdf - cmin) * 7, n - cmin) + Fraction(1, 2)) if cdf else 0,
                        "cdf_fraction": cdf / n})
        return out
    if method == "haralick_glcm_texture_features":
        p = {}
        for (i, j), a in g.items():
            if (i, j + 1) in g:
                b = g[i, j + 1]
                for key in ((a, b), (b, a)):
                    p[key] = p.get(key, 0) + 1
        t = sum(p.values())
        p = {k: v / t for k, v in p.items()}
        m = fsum(a * v for (a, _), v in p.items())
        var = fsum((a - m) ** 2 * v for (a, _), v in p.items())
        return [{"contrast": fsum(v * (a - b) ** 2 for (a, b), v in p.items()),
                 "homogeneity": fsum(v / (1 + (a - b) ** 2) for (a, b), v in p.items()),
                 "angular_second_moment": fsum(v * v for v in p.values()),
                 "entropy_bits": -fsum(v * log2(v) for v in p.values()),
                 "correlation": fsum(v * (a - m) * (b - m) for (a, b), v in p.items()) / var}]
    out = []
    for i, j in [(1, 1), (3, 7), (5, 5), (7, 2), (8, 8)]:
        num, den = [], []
        for a in (-1, 0, 1):
            for b in (-1, 0, 1):
                q = (i + a, j + b)
                if q in g:
                    w = exp(-(a * a + b * b) / 2 - (g[i, j] - g[q]) ** 2 / 4.5)
                    num.append(w * g[q])
                    den.append(w)
        out.append({"row": i, "col": j, "filtered": fsum(num) / fsum(den)})
    return out


def _binary(method, g):
    fg = {p for p, v in g.items() if v}
    plus = ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1))
    if method == "morphological_opening_closing":
        def ero(s):
            return {p for p in g if all((p[0] + a, p[1] + b) in s for a, b in plus)}

        def dil(s):
            return {p for p in g if any((p[0] + a, p[1] + b) in s for a, b in plus)}

        def comps(s):
            left, count = set(s), 0
            while left:
                stack = [left.pop()]
                count += 1
                while stack:
                    i, j = stack.pop()
                    for a, b in plus[1:]:
                        if (i + a, j + b) in left:
                            left.remove((i + a, j + b))
                            stack.append((i + a, j + b))
            return count

        return [{"operation": k, "foreground": len(s), "components": comps(s)}
                for k, s in (("original", fg), ("opening", dil(ero(fg))), ("closing", ero(dil(fg))))]
    if method == "chamfer_3_4_distance_transform":
        full = [(i, j) for i in range(-1, 15) for j in range(-1, 16)]
        d = {p: 10 ** 6 if p in fg else 0 for p in full}
        for order, offs in ((full, ((-1, -1, 4), (-1, 0, 3), (-1, 1, 4), (0, -1, 3))),
                            (full[::-1], ((1, 1, 4), (1, 0, 3), (1, -1, 4), (0, 1, 3)))):
            for i, j in order:
                for a, b, c in offs:
                    if (i + a, j + b) in d:
                        d[i, j] = min(d[i, j], d[i + a, j + b] + c)
        top = max(d[p] for p in fg)
        first = min(p for p in fg if d[p] == top)
        return [{"max_distance": top, "sum_distance": sum(d[p] for p in fg), "max_row": first[0],
                 "max_col": first[1], "pixels_at_distance_3": sum(d[p] == 3 for p in fg)}]
    if method == "zhang_suen_skeleton_thinning":
        ring = ((-1, 0), (-1, 1), (0, 1), (1, 1), (1, 0), (1, -1), (0, -1), (-1, -1))
        s, passes = set(fg), 0

        def nbs(p):
            return [int((p[0] + a, p[1] + b) in s) for a, b in ring]

        while True:
            deleted = 0
            for step in (0, 1):
                kill = []
                for p in s:
                    v = nbs(p)
                    p2, p4, p6, p8 = v[0], v[2], v[4], v[6]
                    trans = sum(v[k] == 0 and v[(k + 1) % 8] == 1 for k in range(8))
                    cond = (p2 * p4 * p6 == 0 and p4 * p6 * p8 == 0) if step == 0 else (p2 * p4 * p8 == 0 and p2 * p6 * p8 == 0)
                    if 2 <= sum(v) <= 6 and trans == 1 and cond:
                        kill.append(p)
                s.difference_update(kill)
                deleted += len(kill)
            if not deleted:
                break
            passes += 1
        return [{"skeleton_pixels": len(s), "passes_with_deletions": passes,
                 "endpoints": sum(sum(nbs(p)) == 1 for p in s),
                 "row_sum": sum(p[0] for p in s), "col_sum": sum(p[1] for p in s)}]
    n = len(fg)
    xb = sum(j for _, j in fg) / n
    yb = sum(i for i, _ in fg) / n

    def mu(p, q):
        return fsum((j - xb) ** p * (i - yb) ** q for i, j in fg)

    def eta(p, q):
        return mu(p, q) / n ** (1 + (p + q) / 2)

    a, b, c = eta(2, 0), eta(0, 2), eta(1, 1)
    d, e, f, h = eta(3, 0), eta(1, 2), eta(2, 1), eta(0, 3)
    return [{"hu1": a + b, "hu2": (a - b) ** 2 + 4 * c * c, "hu3": (d - 3 * e) ** 2 + (3 * f - h) ** 2,
             "hu4": (d + e) ** 2 + (f + h) ** 2, "orientation_rad": 0.5 * atan2(2 * mu(1, 1), mu(2, 0) - mu(0, 2))}]


def _coding(method, x):
    if method == "huffman_prefix_code_lengths":
        heap = sorted(x.count(v) for v in set(x))
        total = 0
        while len(heap) > 1:
            s = heap[0] + heap[1]
            total += s
            heap = sorted(heap[2:] + [s])
        h = _entropy(x)
        return [{"symbols": len(set(x)), "total_encoded_bits": total, "average_length": total / len(x),
                 "entropy_bits": h, "redundancy_bits": total / len(x) - h}]
    bits = [int(v > 0) for v in x]
    if method == "static_arithmetic_coding_interval":
        low, w = Fraction(0), Fraction(1)
        for b in bits[:24]:
            if b:
                low += w * Fraction(5, 8)
                w *= Fraction(3, 8)
            else:
                w *= Fraction(5, 8)
        k = 0
        while Fraction(ceil(low * 2 ** k) + 1, 2 ** k) > low + w:
            k += 1
        return [{"ones": sum(bits[:24]), "low": float(low), "ideal_bits": log2(w.denominator) - log2(w.numerator),
                 "code_length": k}]
    if method == "lzw_dictionary_compression":
        table = {(i,): i for i in range(17)}
        w, out, longest = (), [], 0
        for k in x:
            if w + (k,) in table:
                w += (k,)
            else:
                out.append(table[w])
                longest = max(longest, len(w))
                table[w + (k,)] = len(table)
                w = (k,)
        out.append(table[w])
        longest = max(longest, len(w))
        return [{"emitted_codes": len(out), "dictionary_size": len(table), "longest_phrase_emitted": longest,
                 "sum_of_codes": sum(out), "compression_ratio": 320 / (len(out) * ceil(log2(len(table))))}]
    runs, r = [], 0
    for b in bits:
        if b:
            runs.append(r)
            r = 0
        else:
            r += 1
    return [{"k": k, "total_bits": sum((v >> k) + 1 + k for v in runs),
             "bits_per_run": sum((v >> k) + 1 + k for v in runs) / len(runs)} for k in range(4)]


def _signals(method, rows):
    if method == "matched_filter_barker_detection":
        r = [float(v["received"]) for v in rows]
        h = [float(v["template"]) for v in rows if v["template"] != ""]
        m = len(h)
        y = [fsum(h[j] * r[k + j] for j in range(m)) for k in range(len(r) - m + 1)]
        p = max(range(len(y)), key=lambda k: y[k])
        e = fsum(v * v for v in h)
        return [{"peak_lag": p, "peak_output": y[p],
                 "peak_correlation": y[p] / sqrt(e * fsum(v * v for v in r[p:p + m])),
                 "largest_sidelobe": max(abs(y[k]) for k in range(len(y)) if abs(k - p) >= 7),
                 "amplitude_estimate": y[p] / e}]
    if method == "normalized_lms_system_identification":
        u = [float(v["reference"]) for v in rows]
        w, errs = [0.0] * 3, []
        for t, row in enumerate(rows):
            v = [u[t - k] if t >= k else 0.0 for k in range(3)]
            e = float(row["desired"]) - fsum(a * b for a, b in zip(w, v))
            g = 0.5 * e / (0.001 + fsum(a * a for a in v))
            w = [a + g * b for a, b in zip(w, v)]
            errs.append(e * e)
        return [{"w0": w[0], "w1": w[1], "w2": w[2], "mse_first20": fsum(errs[:20]) / 20,
                 "mse_last20": fsum(errs[-20:]) / 20}]
    x = [float(v["signal"]) for v in rows]
    if method == "hampel_identifier_impulse_filter":
        out = []
        for t, v in enumerate(x):
            win = x[max(0, t - 3):t + 4]
            m = _median(win)
            s = 1.4826 * _median([abs(a - m) for a in win])
            if abs(v - m) > 3 * s:
                out.append({"t": t, "original": v, "replacement": m, "robust_scale": s})
        return out
    a, details = x, []
    for _ in range(3):
        details.append([(a[i] - a[i + 1]) / sqrt(2) for i in range(0, len(a), 2)])
        a = [(a[i] + a[i + 1]) / sqrt(2) for i in range(0, len(a), 2)]
    sig = _median([abs(v) for v in details[0]]) / 0.6745
    lam = sig * sqrt(2 * log(64))
    shr = [[(1 if v > 0 else -1) * max(abs(v) - lam, 0.0) for v in d] for d in details]
    for d in reversed(shr):
        a = [v for s, t in zip(a, d) for v in ((s + t) / sqrt(2), (s - t) / sqrt(2))]
    return [{"sigma": sig, "threshold": lam, "nonzero_details": sum(v != 0 for d in shr for v in d),
             "removed_energy": fsum((p - q) ** 2 for p, q in zip(x, a)), "xhat_first": a[0], "xhat_t30": a[30]}]


def _control(method, rows):
    p = {r["parameter"]: float(r["value"]) for r in rows}
    s, rho, beta = p["sigma"], p["rho"], p["beta"]
    if method == "discrete_lqr_riccati_lorenz_origin":
        h = 0.05
        a = [[1 - h * s, h * s, 0], [h * rho, 1 - h, 0], [0, 0, 1 - h * beta]]
        b = [0, h, 0]
        q = [[float(i == j) for j in range(3)] for i in range(3)]
        m = q
        for _ in range(5000):
            pa = _mm(m, a)
            pb = [fsum(m[i][k] * b[k] for k in range(3)) for i in range(3)]
            den = 0.1 + fsum(b[i] * pb[i] for i in range(3))
            k = [fsum(pb[i] * a[i][j] for i in range(3)) / den for j in range(3)]
            apa = _mm(_tr(a), pa)
            new = [[q[i][j] + apa[i][j] - den * k[i] * k[j] for j in range(3)] for i in range(3)]
            done = max(abs(new[i][j] - m[i][j]) for i in range(3) for j in range(3)) < 1e-13
            m = new
            if done:
                break
        return [{"k_x": k[0], "k_y": k[1], "k_z": k[2], "trace_p": m[0][0] + m[1][1] + m[2][2],
                 "closed_loop_trace": a[0][0] + a[1][1] + a[2][2] - h * k[1]}]
    x = sqrt(beta * (rho - 1))
    a = [[-s, s, 0], [1, -1, -x], [x, x, -beta]]
    if method == "ackermann_pole_placement_lorenz":
        b = [[0], [1], [0]]
        ab = _mm(a, b)
        aab = _mm(a, ab)
        c = [[b[i][0], ab[i][0], aab[i][0]] for i in range(3)]
        a2 = _mm(a, a)
        a3 = _mm(a2, a)
        phi = [[a3[i][j] + 9 * a2[i][j] + 26 * a[i][j] + 24 * (i == j) for j in range(3)] for i in range(3)]
        w = _solve(_tr(c), [0, 0, 1])
        k = [fsum(w[i] * phi[i][j] for i in range(3)) for j in range(3)]
        det = (c[0][0] * (c[1][1] * c[2][2] - c[1][2] * c[2][1]) - c[0][1] * (c[1][0] * c[2][2] - c[1][2] * c[2][0])
               + c[0][2] * (c[1][0] * c[2][1] - c[1][1] * c[2][0]))
        return [{"k_x": k[0], "k_y": k[1], "k_z": k[2], "controllability_determinant": det}]
    mat = [[(a[i][k] if j == l else 0) + (a[j][l] if i == k else 0) for k in range(3) for l in range(3)]
           for i in range(3) for j in range(3)]
    sol = _solve(mat, [-1.0 if i == j == 1 else 0.0 for i in range(3) for j in range(3)])
    return [{"p_xx": sol[0], "p_yy": sol[4], "p_zz": sol[8], "trace_p": sol[0] + sol[4] + sol[8],
             "h2_norm": sqrt(sol[0])}]


def reference(method, rows):
    kind = CASES[method]["input"]
    if kind == "audio":
        return _audio(method, [float(r["x"]) for r in rows])
    if kind in ("fm", "tones"):
        return _fm(method, rows)
    if kind in ("gray", "texture", "mask"):
        key = {"gray": "value", "texture": "level", "mask": "inside"}[kind]
        g = {(int(r["row"]), int(r["col"])): int(r[key]) for r in rows}
        return {"gray": _gray, "texture": _texture, "mask": _binary}[kind](method, g)
    if kind == "digit":
        return _coding(method, [int(r["intensity"]) for r in sorted(rows, key=lambda r: int(r["index"]))])
    if kind == "lorenz":
        return _control(method, rows)
    return _signals(method, rows)
