"""Independent oracle for the s01_physics pack (SYNTHETIC inputs)."""

import cmath
import math

import numpy as np
from scipy import constants, integrate, optimize, special

K_COULOMB = 8.9875517923e9
RTOL = 4 * np.finfo(float).eps


def _col(rows, key):
    return np.array([float(r[key]) for r in rows])


def _root(f, a, b):
    return optimize.brentq(f, a, b, xtol=1e-300, rtol=RTOL, maxiter=2000)


def _lstsq(columns, y):
    a = np.column_stack(columns)
    return [float(c) for c in np.linalg.lstsq(a, y, rcond=None)[0]]


def _deg360(y, x):
    return float(math.degrees(math.atan2(y, x)) % 360.0)


def thin_film(rows):
    layers = sorted(rows, key=lambda r: int(r["layer"]))
    out = []
    for wl in (450, 550, 650):
        # Propagate the substrate field vector backwards through the stack.
        b, c = 1 + 0j, 1.52 + 0j
        for r in reversed(layers):
            n = float(r["refractive_index"])
            d = 2 * math.pi * n * float(r["thickness_nm"]) / wl
            b, c = (math.cos(d) * b + 1j * math.sin(d) / n * c,
                    1j * n * math.sin(d) * b + math.cos(d) * c)
        refl = abs((b - c) / (b + c)) ** 2
        out.append({"wavelength_nm": wl, "reflectance": float(refl),
                    "transmittance": float(1 - refl)})
    return out


def slab_waveguide(rows):
    out = []
    for r in rows:
        n1, n2 = float(r["core_index"]), float(r["clad_index"])
        h, wl = float(r["half_width_um"]), float(r["wavelength_um"])
        k0 = 2 * math.pi / wl
        v = k0 * h * math.sqrt(n1**2 - n2**2)
        u = _root(lambda u: u * math.sin(u) - math.sqrt(max(v * v - u * u, 0)) * math.cos(u),
                  0.0, min(v, math.pi / 2))
        w = math.sqrt(v * v - u * u)
        s = 1 + math.sin(2 * u) / (2 * u)
        out.append({"guide": r["guide"], "mode_count": int(math.floor(2 * v / math.pi) + 1),
                    "effective_index": math.sqrt(n1**2 - (u / (k0 * h)) ** 2),
                    "core_confinement": s / (s + math.cos(u) ** 2 / w)})
    return out


def bruggeman(rows):
    out = []
    for name in sorted({r["mixture"] for r in rows}):
        sub = [r for r in rows if r["mixture"] == name]
        f, e = _col(sub, "volume_fraction"), _col(sub, "permittivity")
        root = _root(lambda x: float(np.sum(f * (e - x) / (e + 2 * x))), e.min(), e.max())

        def hs(eh):
            return float(1 / np.sum(f / (e + 2 * eh)) - 2 * eh)

        out.append({"mixture": name, "bruggeman": float(root),
                    "hs_lower": hs(e.min()), "hs_upper": hs(e.max())})
    return out


def cauchy(rows):
    lam = _col(rows, "wavelength_nm") / 1000
    a, b, c = _lstsq([np.ones_like(lam), lam**-2, lam**-4], _col(rows, "refractive_index"))

    def n(x):
        return a + b / x**2 + c / x**4

    x = 0.5876
    slope = -2 * b / x**3 - 4 * c / x**5
    return [{"A": a, "B": b, "C": c,
             "abbe_number": (n(x) - 1) / (n(0.4861) - n(0.6563)),
             "group_index": n(x) - x * slope,
             "brewster_deg": math.degrees(math.atan(n(x)))}]


def cooper_jacob(rows):
    sub = [r for r in rows if float(r["time_min"]) >= 10]
    t = _col(sub, "time_min") * 60
    a, b = _lstsq([np.ones_like(t), np.log10(t)], _col(sub, "drawdown_m"))
    q, rad = 0.015, 30.0
    trans = math.log(10) * q / (4 * math.pi * b)
    t0 = 10 ** (-a / b)
    s = 2.25 * trans * t0 / rad**2
    return [{"n_used": len(sub), "transmissivity_m2_s": trans, "t0_s": t0,
             "storativity": s, "u_max": float(rad**2 * s / (4 * trans * t.min()))}]


def theis(rows):
    steps = sorted((float(r["start_h"]), float(r["rate_m3_h"])) for r in rows)
    trans, s, rad = 12.0, 0.0004, 50.0
    out = []
    for t in (5, 12, 20, 28, 36):
        total, prev = 0.0, 0.0
        for start, q in steps:
            if start < t:
                u = rad**2 * s / (4 * trans * (t - start))
                total += (q - prev) / (4 * math.pi * trans) * float(special.exp1(u))
            prev = q
        out.append({"time_h": t, "drawdown_m": total})
    return out


def state_vector(rows):
    mu = 0.0002959122082855911
    out = []
    for r in rows:
        pos = np.array([float(r["x_au"]), float(r["y_au"])])
        vel = np.array([float(r["vx_au_per_day"]), float(r["vy_au_per_day"])])
        d = float(np.linalg.norm(pos))
        v2 = float(vel @ vel)
        a = 1 / (2 / d - v2 / mu)
        e = ((v2 - mu / d) * pos - float(pos @ vel) * vel) / mu
        out.append({"body": r["body"], "semi_major_axis_au": a,
                    "eccentricity": float(np.linalg.norm(e)),
                    "periapsis_deg": _deg360(e[1], e[0]),
                    "period_days": 2 * math.pi * math.sqrt(a**3 / mu)})
    return out


def kepler(rows):
    out = []
    tau = 2 * math.pi
    for r in rows:
        a, e = float(r["a_au"]), float(r["eccentricity"])
        m = (math.radians(float(r["mean_anomaly0_deg"]))
             + 0.01720209895 * a**-1.5 * float(r["elapsed_days"])) % tau
        ea = _root(lambda x: x - e * math.sin(x) - m, 0.0, tau)
        nu = 2 * math.atan2(math.sqrt(1 + e) * math.sin(ea / 2),
                            math.sqrt(1 - e) * math.cos(ea / 2))
        out.append({"object": r["object"], "eccentric_anomaly_rad": float(ea % tau),
                    "radius_au": a * (1 - e * math.cos(ea)),
                    "true_anomaly_deg": float(math.degrees(nu) % 360)})
    return out


def polar_conic(rows):
    th = np.radians(_col(rows, "theta_deg"))
    c0, c1, c2 = _lstsq([np.ones_like(th), np.cos(th), np.sin(th)], 1 / _col(rows, "r"))
    p, e = 1 / c0, math.hypot(c1, c2) / c0
    return [{"semi_latus_rectum": p, "eccentricity": e, "periapsis_deg": _deg360(c2, c1),
             "periapsis_distance": p / (1 + e), "apoapsis_distance": p / (1 - e)}]


def gibbs(rows):
    mu = 398600.4418
    vec = {int(r["index"]): np.array([float(r["x_km"]), float(r["y_km"]), float(r["z_km"])])
           for r in rows}
    r1, r2, r3 = vec[1], vec[2], vec[3]
    m1, m2, m3 = (float(np.linalg.norm(x)) for x in (r1, r2, r3))
    n = m1 * np.cross(r2, r3) + m2 * np.cross(r3, r1) + m3 * np.cross(r1, r2)
    d = np.cross(r1, r2) + np.cross(r2, r3) + np.cross(r3, r1)
    s = r1 * (m2 - m3) + r2 * (m3 - m1) + r3 * (m1 - m2)
    v = math.sqrt(mu / (np.linalg.norm(n) * np.linalg.norm(d))) * (np.cross(d, r2) / m2 + s)
    speed = float(np.linalg.norm(v))
    h = np.cross(r2, v)
    return [{"vx_km_s": float(v[0]), "vy_km_s": float(v[1]), "vz_km_s": float(v[2]),
             "speed_km_s": speed, "semi_major_axis_km": 1 / (2 / m2 - speed**2 / mu),
             "eccentricity": float(np.linalg.norm(s) / np.linalg.norm(d)),
             "inclination_deg": float(math.degrees(math.acos(h[2] / np.linalg.norm(h))))}]


def zernike(rows):
    r = _col(rows, "rho")
    t = np.radians(_col(rows, "theta_deg"))
    c, s = np.cos(t), np.sin(t)
    basis = [np.ones_like(r), r * c, r * s, 2 * r**2 - 1, r**2 * np.cos(2 * t),
             r**2 * np.sin(2 * t), (3 * r**3 - 2 * r) * c, (3 * r**3 - 2 * r) * s,
             6 * r**4 - 6 * r**2 + 1]
    coef = _lstsq(basis, _col(rows, "wavefront_waves"))
    norms = [1, 0.5, 0.5] + [1 / math.sqrt(k) for k in (3, 6, 6, 8, 8, 5)]
    return [{"j": j + 1, "coefficient": a, "rms_contribution": abs(a) * w}
            for j, (a, w) in enumerate(zip(coef, norms))]


def strain_rosette(rows):
    young, nu = 70000.0, 0.33
    out = []
    for r in rows:
        e0, e45, e90 = (float(r[k]) * 1e-6 for k in ("eps_0", "eps_45", "eps_90"))
        g = 2 * e45 - e0 - e90
        f = young / (1 - nu**2)
        shear = young / (2 * (1 + nu)) * g
        tensor = np.array([[f * (e0 + nu * e90), shear], [shear, f * (e90 + nu * e0)]])
        s2, s1 = (float(x) for x in np.linalg.eigvalsh(tensor))
        out.append({"gauge": r["gauge"], "s1_mpa": s1, "s2_mpa": s2,
                    "von_mises_mpa": math.sqrt(s1**2 - s1 * s2 + s2**2),
                    "tresca_mpa": max(s1, s2, 0.0) - min(s1, s2, 0.0),
                    "angle_deg": math.degrees(0.5 * math.atan2(g, e0 - e90))})
    return out


def lame(rows):
    rad, y = _col(rows, "radius_mm"), _col(rows, "hoop_stress_mpa")
    a, b = _lstsq([np.ones_like(rad), rad**-2], y)
    res = y - a - b / rad**2
    return [{"A_mpa": a, "B_n": b, "p_inner_mpa": -(a - b / 2500),
             "p_outer_mpa": -(a - b / 10000), "max_shear_mpa": abs(b) / 2500,
             "rmse_mpa": float(np.sqrt(np.mean(res**2)))}]


def coulomb(rows):
    charges = [(complex(float(r["x_m"]), float(r["y_m"])), float(r["charge_nc"]) * 1e-9)
               for r in rows if r["kind"] == "charge"]
    out = []
    for r in rows:
        if r["kind"] != "probe":
            continue
        z = complex(float(r["x_m"]), float(r["y_m"]))
        pot = sum(K_COULOMB * q / abs(z - c) for c, q in charges)
        field = sum(K_COULOMB * q * (z - c) / abs(z - c) ** 3 for c, q in charges)
        out.append({"id": r["id"], "potential_v": float(pot), "ex_v_per_m": field.real,
                    "ey_v_per_m": field.imag, "magnitude_v_per_m": abs(field),
                    "angle_deg": _deg360(field.imag, field.real)})
    return out


def biot_savart(rows):
    verts = [np.array([float(r["x_m"]), float(r["y_m"]), 0.0])
             for r in sorted(rows, key=lambda r: int(r["vertex"]))]
    out = []
    points = [(0, 0, 0), (0, 0, 0.1), (0.05, 0.02, 0.25)]
    for idx, p in enumerate(points, 1):
        total = np.zeros(3)
        for start, end in zip(verts, verts[1:] + verts[:1]):
            a, b = start - np.array(p), end - np.array(p)
            na, nb = np.linalg.norm(a), np.linalg.norm(b)
            total += 1e-7 * 12 * np.cross(a, b) * (na + nb) / (na * nb * (na * nb + a @ b))
        total *= 1e6
        out.append({"point": idx, "bx_ut": float(total[0]), "by_ut": float(total[1]),
                    "bz_ut": float(total[2])})
    return out


def multipole(rows):
    q = _col(rows, "q_nc")
    x = np.column_stack([_col(rows, k) for k in ("x_cm", "y_cm", "z_cm")])
    total = float(q.sum())
    p = q @ x
    quad = 3 * (x.T * q) @ x - np.eye(3) * float(q @ np.sum(x**2, axis=1))
    big = np.array([0.30, 0.20, 0.40])
    dist = float(np.linalg.norm(big))
    hat = big / dist
    approx = K_COULOMB * (total * 1e-9 / dist + float(p @ hat) * 1e-11 / dist**2
                          + 0.5 * float(hat @ quad @ hat) * 1e-13 / dist**3)
    exact = K_COULOMB * float(np.sum(q * 1e-9 / np.linalg.norm(big - x * 0.01, axis=1)))
    return [{"total_charge_nc": total, "dipole_magnitude_nc_cm": float(np.linalg.norm(p)),
             "qxx": float(quad[0, 0]), "qyy": float(quad[1, 1]), "qxy": float(quad[0, 1]),
             "qxz": float(quad[0, 2]), "qyz": float(quad[1, 2]),
             "potential_multipole_v": approx, "potential_exact_v": exact}]


def dipoles(rows):
    pos = [np.array([float(r["x_nm"]), float(r["y_nm"]), 0.0]) * 1e-9 for r in rows]
    mom = [np.array([float(r["mx"]), float(r["my"]), 0.0]) * 2e-19 for r in rows]
    out = []
    for i, r in enumerate(rows):
        field = np.zeros(3)
        for j in range(len(rows)):
            if i != j:
                d = pos[i] - pos[j]
                dist = np.linalg.norm(d)
                hat = d / dist
                field += 1e-7 / dist**3 * (3 * (mom[j] @ hat) * hat - mom[j])
        # Pair energy equals -m_i . B_j, so the sum over partners is -m_i . B.
        out.append({"id": r["id"], "interaction_energy_zj": float(-mom[i] @ field / 1e-21),
                    "torque_z_zj": float(np.cross(mom[i], field)[2] / 1e-21)})
    return out


def cylinder(rows):
    th = np.radians(_col(rows, "theta_deg"))
    cp = _col(rows, "cp")
    order = np.argsort(th)
    th, cp = th[order], cp[order]
    th_c = np.append(th, th[0] + 2 * math.pi)
    cp_c = np.append(cp, cp[0])
    cd = 0.5 * float(integrate.trapezoid(cp_c * np.cos(th_c), th_c))
    cl = -0.5 * float(integrate.trapezoid(cp_c * np.sin(th_c), th_c))
    return [{"cd": cd, "cl": cl, "circulation_ud": cl / 2}]


def boundary_layer(rows):
    y = _col(rows, "y_mm")
    f = _col(rows, "u_m_s") / 20.0
    disp, mom, ener = (float(integrate.trapezoid(g, y))
                       for g in (1 - f, f * (1 - f), f * (1 - f**2)))
    return [{"displacement_mm": disp, "momentum_mm": mom, "energy_mm": ener,
             "shape_factor": disp / mom, "re_theta": 20.0 * mom * 1e-3 / 1.5e-5}]


def terminal_velocity(rows):
    out = []
    for r in rows:
        d = float(r["diameter_um"]) * 1e-6
        rp, rf = float(r["particle_density"]), float(r["fluid_density"])
        mu = float(r["viscosity"])
        stokes = 9.81 * d**2 * (rp - rf) / (18 * mu)
        # Balance in Reynolds form: Re (1 + 0.15 Re^0.687) = Re_Stokes.
        re_s = rf * stokes * d / mu
        re = _root(lambda x: x * (1 + 0.15 * x**0.687) - re_s, 0.0, re_s)
        out.append({"particle": r["particle"], "terminal_velocity_m_s": re * mu / (rf * d),
                    "reynolds": float(re), "stokes_velocity_m_s": stokes})
    return out


def stokes_polarimetry(rows):
    out = []
    for r in rows:
        i0, i45, i90, i135, rc, lc = (float(r[k]) for k in
                                      ("i0", "i45", "i90", "i135", "ircp", "ilcp"))
        s0 = (i0 + i90 + i45 + i135 + rc + lc) / 3
        s1, s2, s3 = i0 - i90, i45 - i135, rc - lc
        pol = math.sqrt(s1**2 + s2**2 + s3**2)
        out.append({"beam": r["beam"], "s0": s0, "dop": pol / s0,
                    "azimuth_deg": math.degrees(0.5 * math.atan2(s2, s1)),
                    "ellipticity_deg": math.degrees(0.5 * math.asin(s3 / pol))})
    return out


def jones(rows):
    e = np.array([1, 0], dtype=complex)
    out = []
    for r in sorted(rows, key=lambda r: int(r["order"])):
        a = math.radians(float(r["angle_deg"]))
        c, s = math.cos(a), math.sin(a)
        if r["element"] == "polarizer":
            m = np.array([[c * c, c * s], [c * s, s * s]], dtype=complex)
        elif r["element"] == "retarder":
            d = math.radians(float(r["retardance_deg"]))
            rot = np.array([[c, -s], [s, c]])
            m = rot @ np.diag([cmath.exp(-0.5j * d), cmath.exp(0.5j * d)]) @ rot.T
        else:
            raise ValueError("unknown element: " + r["element"])
        e = m @ e
        ex, ey = complex(e[0]), complex(e[1])
        total = abs(ex) ** 2 + abs(ey) ** 2
        cross = ex.conjugate() * ey
        out.append({"order": int(r["order"]), "intensity": total,
                    "s1": (abs(ex) ** 2 - abs(ey) ** 2) / total,
                    "s2": 2 * cross.real / total, "s3": 2 * cross.imag / total})
    return out


def water_waves(rows):
    g = 9.81
    out = []
    for r in rows:
        period, h = float(r["period_s"]), float(r["depth_m"])
        om = 2 * math.pi / period
        deep = om**2 / g
        k = _root(lambda k: g * k * math.tanh(k * h) - om**2,
                  deep * 0.5, deep + om / math.sqrt(g * h) + 1)
        c = om / k
        cg = c / 2 * (1 + 2 * k * h / math.sinh(2 * k * h))
        out.append({"case": r["case"], "wavelength_m": 2 * math.pi / k, "phase_speed": c,
                    "group_speed": cg,
                    "shoaling_coefficient": math.sqrt(g * period / (4 * math.pi) / cg)})
    return out


def ising(rows):
    spins = np.array([[int(r[f"c{j}"]) for j in range(6)]
                      for r in sorted(rows, key=lambda r: int(r["row"]))])
    neigh = sum(np.roll(spins, shift, axis) for shift in (1, -1) for axis in (0, 1))
    energy = float(-0.5 * np.sum(spins * neigh) - 0.25 * spins.sum())
    delta = 2 * spins * (neigh + 0.25)
    return [{"temperature": t, "energy": energy, "magnetization": float(spins.mean()),
             "mean_acceptance": float(np.mean(np.minimum(1.0, np.exp(-delta / t))))}
            for t in (1.5, 2.269, 4.0)]


def canonical(rows):
    e, g = _col(rows, "energy_mev"), _col(rows, "degeneracy")
    kb = 0.08617333262
    out = []
    for t in (50, 150, 300, 900):
        w = g * np.exp(-e / (kb * t))
        z = float(w.sum())
        p = w / z
        u = float(p @ e)
        var = float(p @ (e - u) ** 2)
        out.append({"temperature_k": t, "partition_function": z, "mean_energy_mev": u,
                    "heat_capacity_kb": var / (kb * t) ** 2,
                    "entropy_kb": math.log(z) + u / (kb * t)})
    return out


def square_well(rows):
    hbar = 1.054571817e-34
    out = []
    for r in rows:
        half = float(r["width_nm"]) * 1e-9 / 2
        m = float(r["mass_ratio"]) * 9.1093837015e-31
        v = float(r["depth_ev"]) * 1.602176634e-19
        z0 = half * math.sqrt(2 * m * v) / hbar
        energies = []
        n = 1
        while (n - 1) * math.pi / 2 < z0:
            def f(z, odd=n % 2 == 1):
                w = math.sqrt(max(z0 * z0 - z * z, 0.0))
                if odd:
                    return z * math.sin(z) - w * math.cos(z)
                return -z * math.cos(z) - w * math.sin(z)

            z = _root(f, (n - 1) * math.pi / 2, min(n * math.pi / 2, z0))
            energies.append((hbar * z / half) ** 2 / (2 * m) / constants.e)
            n += 1
        out.append({"well": r["well"], "state_count": len(energies),
                    "ground_ev": float(energies[0]), "highest_ev": float(energies[-1])})
    return out


def rabi(rows):
    from scipy.linalg import expm

    psi = np.array([1, 0], dtype=complex)
    out = []
    for r in rows:
        om = 2 * math.pi * float(r["rabi_mhz"])
        de = 2 * math.pi * float(r["detuning_mhz"])
        h = 0.5 * np.array([[de, om], [om, -de]])
        psi = expm(-1j * h * float(r["duration_us"])) @ psi
        cross = complex(np.conj(psi[0]) * psi[1])
        out.append({"pulse": r["pulse"], "excited_population": float(abs(psi[1]) ** 2),
                    "u": 2 * cross.real, "v": 2 * cross.imag})
    return out


def nelson_riley(rows):
    th = np.radians(_col(rows, "two_theta_deg") / 2)
    hkl = np.sqrt(_col(rows, "h") ** 2 + _col(rows, "k") ** 2 + _col(rows, "l") ** 2)
    a = 1.5406 * hkl / (2 * np.sin(th))
    f = 0.5 * (np.cos(th) ** 2 / np.sin(th) + np.cos(th) ** 2 / th)
    icpt, slope = _lstsq([np.ones_like(f), f], a)
    return [{"lattice_parameter_a": icpt, "slope": slope,
             "rmse_a": float(np.sqrt(np.mean((a - icpt - slope * f) ** 2)))}]


def williamson_hall(rows):
    th = np.radians(_col(rows, "two_theta_deg") / 2)
    beta = np.radians(np.sqrt(_col(rows, "fwhm_measured_deg") ** 2
                              - _col(rows, "fwhm_instrument_deg") ** 2))
    y = beta * np.cos(th)
    icpt, eps = _lstsq([np.ones_like(th), 4 * np.sin(th)], y)
    k_lam = 0.9 * 0.15406
    return [{"crystallite_size_nm": k_lam / icpt, "microstrain": eps,
             "scherrer_first_nm": float(k_lam / y[0])}]


def virial(rows):
    from scipy.spatial.distance import pdist

    xy = np.column_stack([_col(rows, "x_mpc"), _col(rows, "y_mpc")])
    sigma = float(np.std(_col(rows, "velocity_km_s"), ddof=1))
    n = len(rows)
    rh = float(n * (n - 1) / 2 / np.sum(1 / pdist(xy)))
    return [{"sigma_km_s": sigma, "harmonic_radius_mpc": rh,
             "virial_mass_msun": 3 * math.pi * sigma**2 * rh / (2 * 4.30091e-9),
             "crossing_time_gyr": rh / (math.sqrt(3) * sigma) * 977.79222}]


METHODS = {
    "thin_film_characteristic_matrix_reflectance": thin_film,
    "slab_waveguide_te_mode_solver": slab_waveguide,
    "bruggeman_effective_medium_permittivity": bruggeman,
    "cauchy_dispersion_abbe_group_index": cauchy,
    "cooper_jacob_pumping_test": cooper_jacob,
    "theis_variable_rate_superposition": theis,
    "state_vector_orbital_elements": state_vector,
    "kepler_equation_ephemeris": kepler,
    "polar_conic_orbit_fit": polar_conic,
    "gibbs_three_position_orbit_determination": gibbs,
    "zernike_wavefront_least_squares": zernike,
    "strain_rosette_principal_stress": strain_rosette,
    "lame_thick_cylinder_inverse_pressure": lame,
    "coulomb_superposition_field_probes": coulomb,
    "biot_savart_polygon_loop_field": biot_savart,
    "cartesian_multipole_moments": multipole,
    "magnetic_dipole_assembly_energy": dipoles,
    "cylinder_surface_pressure_force_integration": cylinder,
    "boundary_layer_integral_thicknesses": boundary_layer,
    "schiller_naumann_terminal_velocity": terminal_velocity,
    "stokes_polarimetry_ellipse": stokes_polarimetry,
    "jones_calculus_waveplate_train": jones,
    "water_wave_dispersion_group_velocity": water_waves,
    "ising_lattice_energy_flip_acceptance": ising,
    "canonical_ensemble_level_thermodynamics": canonical,
    "finite_square_well_bound_states": square_well,
    "detuned_rabi_level_dynamics": rabi,
    "nelson_riley_cubic_lattice_parameter": nelson_riley,
    "williamson_hall_size_strain": williamson_hall,
    "virial_theorem_cluster_mass": virial,
}


def oracle(method, rows):
    return METHODS[method](rows)
