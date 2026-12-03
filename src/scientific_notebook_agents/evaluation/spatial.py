"""Universal-kriging and spatial scoring primitives for the Task 290 experiment."""

import numpy as np
from scipy.linalg import LinAlgError, cho_factor, cho_solve
from scipy.optimize import least_squares
from scipy.spatial.distance import cdist, pdist

RADIUS_KM = 6371.0
LAG_EDGES_KM = np.arange(0.0, 625.0, 25.0)
LATITUDE_SPLIT = 51.3
LONGITUDE_SPLIT = 10.3


def xyz(positions: np.ndarray) -> np.ndarray:
    """Represent [latitude, longitude] points as Cartesian coordinates on a sphere."""
    positions = np.asarray(positions, dtype=float)
    if positions.ndim != 2 or positions.shape[1] != 2 or len(positions) == 0:
        raise ValueError("Positions must be a nonempty N by 2 array")
    if not np.isfinite(positions).all():
        raise ValueError("Positions must be finite")
    if np.any((positions[:, 0] < -90.0) | (positions[:, 0] > 90.0)):
        raise ValueError("Latitudes must be in [-90, 90]")
    if np.any((positions[:, 1] < -180.0) | (positions[:, 1] > 180.0)):
        raise ValueError("Longitudes must be in [-180, 180]")
    lat, lon = np.radians(positions).T
    return RADIUS_KM * np.column_stack(
        (np.cos(lat) * np.cos(lon), np.cos(lat) * np.sin(lon), np.sin(lat))
    )


def design(positions: np.ndarray) -> np.ndarray:
    """Build an intercept plus centered-latitude universal-kriging drift matrix."""
    return np.column_stack((np.ones(len(positions)), positions[:, 0] - LATITUDE_SPLIT))


def spherical(distance: np.ndarray, length: float) -> np.ndarray:
    distance = np.asarray(distance, dtype=float)
    if not np.isfinite(distance).all():
        raise ValueError("Distances must be finite")
    if not np.isfinite(length) or length <= 0:
        raise ValueError("Spherical range must be finite and positive")
    ratio = np.minimum(distance / length, 1.0)
    return 1.0 - 1.5 * ratio + 0.5 * ratio**3


def train(positions: np.ndarray, values: np.ndarray) -> tuple:
    """Fit the Spherical model on training observations only."""
    positions = np.asarray(positions, dtype=float)
    values = np.asarray(values, dtype=float)
    if values.ndim != 1 or len(values) == 0:
        raise ValueError("Values must be a nonempty one-dimensional array")
    if positions.shape != (len(values), 2) or not np.isfinite(positions).all():
        raise ValueError("Positions must be a finite N by 2 array")
    if np.any((positions[:, 0] < -90.0) | (positions[:, 0] > 90.0)):
        raise ValueError("Latitudes must be in [-90, 90]")
    if np.any((positions[:, 1] < -180.0) | (positions[:, 1] > 180.0)):
        raise ValueError("Longitudes must be in [-180, 180]")
    if len(values) < 2:
        raise ValueError("At least two observations are required")
    if not np.isfinite(values).all():
        raise ValueError("Values must be finite")

    f = design(positions)
    ordinary_trend = np.linalg.lstsq(f, values, rcond=None)[0]
    residual = values - f @ ordinary_trend
    sites = xyz(positions)
    chord = pdist(sites)
    if np.min(chord) == 0.0:
        raise ValueError("Duplicate station coordinates need an explicit aggregation policy")
    lag = 2.0 * RADIUS_KM * np.arcsin(np.clip(chord / (2.0 * RADIUS_KM), 0.0, 1.0))
    semi = 0.5 * pdist(residual[:, None], metric="sqeuclidean")
    counts, _ = np.histogram(lag, bins=LAG_EDGES_KM)
    sums, _ = np.histogram(lag, bins=LAG_EDGES_KM, weights=semi)
    observed = counts >= 30
    empirical = sums[observed] / counts[observed]
    mids = (LAG_EDGES_KM[:-1] + LAG_EDGES_KM[1:]) / 2.0
    chord_mids = 2.0 * RADIUS_KM * np.sin(mids[observed] / (2.0 * RADIUS_KM))
    if sum(observed) < 3:
        raise ValueError("Insufficient populated lag bins for a three-parameter fit")
    weight = np.sqrt(counts[observed] / counts[observed].max())

    def fit_error(parameters: np.ndarray) -> np.ndarray:
        variance, length, nugget = parameters
        return weight * (nugget + variance * (1.0 - spherical(chord_mids, length)) - empirical)

    initial = max(float(np.var(residual)), 0.001)
    fit = least_squares(
        fit_error,
        (0.75 * initial, 250.0, 0.25 * initial),
        bounds=((1e-6, 25.0, 0.0), (np.inf, 1600.0, np.inf)),
        max_nfev=1000,
    )
    if not fit.success:
        raise ValueError(f"Spherical fitting did not converge: {fit.message}")
    variance, length, nugget = fit.x
    covariance = variance * spherical(cdist(sites, sites), length) + nugget * np.eye(len(sites))
    if not np.allclose(covariance, covariance.T, rtol=1e-12, atol=1e-12):
        raise ValueError("Covariance matrix is not symmetric")
    try:
        factor = cho_factor(covariance)
    except LinAlgError as exc:
        raise ValueError("Covariance matrix is not positive definite") from exc
    inverse_design = cho_solve(factor, f)
    beta = np.linalg.solve(f.T @ inverse_design, inverse_design.T @ values)
    alpha = cho_solve(factor, values - f @ beta)
    model = {
        "variance": float(variance),
        "length_chord_km": float(length),
        "nugget": float(nugget),
        "fit_cost": float(fit.cost),
        "ols_coefficients": ordinary_trend.tolist(),
        "gls_coefficients": beta.tolist(),
        "pair_count": len(lag),
        "lag_bin_counts": counts.tolist(),
        "empirical_semivariances": [
            float(total / count) if count else None
            for total, count in zip(sums, counts, strict=True)
        ],
        "fit_bins_used": int(sum(observed)),
        "lag_boundaries_km": LAG_EDGES_KM.tolist(),
    }
    return model, sites, covariance, beta, alpha


def predict(
    positions: np.ndarray,
    model: dict,
    sites: np.ndarray,
    beta: np.ndarray,
    alpha: np.ndarray,
) -> tuple[np.ndarray, np.ndarray]:
    """Predict values and the explicit universal-drift component."""
    mean = design(positions) @ beta
    field = []
    for chunk in np.array_split(xyz(positions), max(1, (len(positions) + 511) // 512)):
        cov = model["variance"] * spherical(cdist(chunk, sites), model["length_chord_km"])
        field.append(cov @ alpha)
    return mean + np.concatenate(field), mean


def scores(observed: np.ndarray, predicted: np.ndarray) -> dict:
    """Compute root mean squared error and mean absolute error."""
    if observed.shape != predicted.shape or not np.isfinite(observed).all():
        raise ValueError("Observations and predictions must be finite arrays of equal shape")
    if not np.isfinite(predicted).all():
        raise ValueError("Predicted values must be finite")
    error = predicted - observed
    return {"rmse": float(np.sqrt(np.mean(error**2))), "mae": float(np.mean(np.abs(error)))}
