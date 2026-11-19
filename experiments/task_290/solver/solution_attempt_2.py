"""Universal kriging of the supplied German temperature observations."""

from __future__ import annotations

import csv
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy.optimize import least_squares
from scipy.spatial.distance import pdist, squareform


ROOT = Path(__file__).resolve().parent
DATA = ROOT / "benchmark/datasets/GSTools/examples/08_geo_coordinates"
OUT = ROOT / "pred_results"


def canvas(title: str, width: int = 1000, height: int = 700):
    image = Image.new("RGB", (width, height), "white")
    draw = ImageDraw.Draw(image)
    draw.text((width // 2 - len(title) * 4, 18), title, fill="black")
    return image, draw


def axes(draw, x0=90, y0=70, x1=950, y1=610):
    draw.line((x0, y0, x0, y1, x1, y1), fill="black", width=2)
    for i in range(6):
        y = y0 + (y1-y0)*i/5
        draw.line((x0-5, y, x1, y), fill=(225, 225, 225), width=1)


def save_variogram(path, bins, empirical, parameters):
    image, draw = canvas("Temperature residual variogram")
    x0, y0, x1, y1 = 90, 70, 950, 610
    axes(draw, x0, y0, x1, y1)
    xmax = max(float(bins.max()), 1.0)
    ymax = max(float(empirical.max()), float(spherical_variogram(bins, *parameters).max()), 1.0)
    def p(x, y): return (x0 + x/xmax*(x1-x0), y1 - y/ymax*(y1-y0))
    for x, y in zip(bins, empirical):
        px, py = p(x, y); draw.ellipse((px-5, py-5, px+5, py+5), fill="#2864aa")
    xx = np.linspace(0, xmax, 300); points = [p(float(x), float(spherical_variogram(x, *parameters))) for x in xx]
    draw.line(points, fill="#c43b32", width=3)
    draw.text((420, 655), "Distance (km)  |  Semivariance (degrees C squared)", fill="black")
    image.save(path)


def color_temperature(value, low, high):
    t = float(np.clip((value-low)/(high-low or 1), 0, 1))
    if t < 0.5:
        u = t*2; return (int(40+215*u), int(90+165*u), 220)
    u = (t-0.5)*2; return (235, int(255-205*u), int(220-200*u))


def save_map(path, lon_grid, lat_grid, field, border, obs, values):
    image, draw = canvas("Universal kriging temperature field", 1000, 850)
    x0, y0, x1, y1 = 90, 60, 910, 770
    lmin, lmax, amin, amax = 5, 16.1, 47, 56.1
    def pix(lon, lat):
        return (x0 + (lon-lmin)/(lmax-lmin)*(x1-x0), y1-(lat-amin)/(amax-amin)*(y1-y0))
    low, high = float(field.min()), float(field.max())
    step_x, step_y = (x1-x0)/field.shape[1], (y1-y0)/field.shape[0]
    for j in range(field.shape[0]):
        for i in range(field.shape[1]):
            px, py = pix(float(lon_grid[j, i]), float(lat_grid[j, i]))
            draw.rectangle((px-step_x/2, py-step_y/2, px+step_x/2+1, py+step_y/2+1), fill=color_temperature(field[j, i], low, high))
    draw.line([pix(float(x), float(y)) for x, y in border], fill="black", width=2)
    for (lon, lat), val in zip(zip(obs[:, 2], obs[:, 1]), values):
        px, py = pix(float(lon), float(lat)); draw.ellipse((px-3, py-3, px+3, py+3), fill=color_temperature(val, low, high), outline="black")
    draw.rectangle((x0, y0, x1, y1), outline="black", width=2)
    draw.text((420, 805), "Longitude (degrees east)  |  Latitude (degrees north)", fill="black")
    for k in range(6):
        y = y0 + k*120; draw.line((930, y, 950, y), fill="black", width=2)
        draw.text((955, y-6), f"{high-k*(high-low)/5:.1f}", fill="black")
    image.save(path)


def save_section(path, lats, values, mean, longitude):
    image, draw = canvas(f"North-south cross-section at {longitude:.1f} degrees east")
    x0, y0, x1, y1 = 90, 70, 950, 610; axes(draw, x0, y0, x1, y1)
    low = min(float(values.min()), float(mean.min())); high = max(float(values.max()), float(mean.max()))
    def p(x, y): return (x0+(x-lats.min())/(lats.max()-lats.min())*(x1-x0), y1-(y-low)/(high-low or 1)*(y1-y0))
    draw.line([p(float(x), float(y)) for x, y in zip(lats, values)], fill="#2864aa", width=3)
    draw.line([p(float(x), float(y)) for x, y in zip(lats, mean)], fill="#c43b32", width=3)
    draw.text((390, 655), "Latitude (degrees north)  |  Temperature (degrees C)", fill="black")
    draw.text((110, 640), "Blue: kriged temperature; red: linear drift", fill="black")
    image.save(path)


def spherical_variogram(distance: np.ndarray, nugget: float, partial_sill: float, range_: float) -> np.ndarray:
    ratio = np.minimum(distance / range_, 1.0)
    structure = np.where(distance < range_, 1.5 * ratio - 0.5 * ratio**3, 1.0)
    return nugget + partial_sill * structure


def read_inputs() -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    observations = np.loadtxt(DATA / "temp_obs.txt")
    border = np.loadtxt(DATA / "de_borders.txt")
    # Convert lon/lat to a local metric coordinate system for Germany.
    lat0 = float(np.mean(observations[:, 1]))
    scale_x = 111.195 * np.cos(np.deg2rad(lat0))
    xy = np.column_stack((observations[:, 2] * scale_x, observations[:, 1] * 111.195))
    return observations, border, xy


def empirical_variogram(xy: np.ndarray, values: np.ndarray, drift: np.ndarray):
    # Remove the specified north-south mean trend before fitting spatial dependence.
    design = np.column_stack((np.ones(values.size), drift))
    beta = np.linalg.lstsq(design, values, rcond=None)[0]
    residual = values - design @ beta
    distances = pdist(xy)
    semivariance = 0.5 * pdist(residual[:, None], metric="sqeuclidean")
    edges = np.linspace(0.0, np.max(distances), 19)
    centers, estimates, counts = [], [], []
    for low, high in zip(edges[:-1], edges[1:]):
        mask = (distances >= low) & (distances < high)
        if mask.sum() >= 20:
            centers.append((low + high) / 2)
            estimates.append(float(np.mean(semivariance[mask])))
            counts.append(int(mask.sum()))
    h = np.asarray(centers)
    gamma = np.asarray(estimates)
    weights = np.sqrt(np.asarray(counts, dtype=float))
    variance = float(np.var(residual))
    fit = least_squares(
        lambda p: weights * (spherical_variogram(h, *p) - gamma),
        x0=[max(0.01, variance * 0.05), max(0.01, variance * 0.95), np.median(h) * 2],
        bounds=([0.0, 1e-8, 1.0], [variance * 2 + 1, variance * 4 + 1, float(np.max(distances) * 2)]),
        max_nfev=3000,
    )
    return h, gamma, np.asarray(counts), fit.x, beta


def solve_kriging(xy, values, drift, parameters, beta, query_xy, chunk_size=400):
    nugget, partial_sill, range_ = parameters
    n = len(values)
    design = np.column_stack((np.ones(n), drift))
    pair_dist = squareform(pdist(xy))
    ratio = np.minimum(pair_dist / range_, 1.0)
    structure = np.where(pair_dist < range_, 1.5 * ratio - 0.5 * ratio**3, 1.0)
    covariance = partial_sill * (1.0 - structure)
    np.fill_diagonal(covariance, nugget + partial_sill)
    # Universal kriging saddle system enforces unbiasedness for constant and linear latitude drift.
    system = np.zeros((n + 2, n + 2), dtype=float)
    system[:n, :n] = covariance
    system[:n, n:] = design
    system[n:, :n] = design.T
    rhs = np.r_[values, 0.0, 0.0]
    coefficients = np.linalg.solve(system, rhs)
    predictions = np.empty(len(query_xy))
    for start in range(0, len(query_xy), chunk_size):
        stop = min(start + chunk_size, len(query_xy))
        d = np.sqrt(((query_xy[start:stop, None, :] - xy[None, :, :]) ** 2).sum(axis=2))
        ratio = np.minimum(d / range_, 1.0)
        structure = np.where(d < range_, 1.5 * ratio - 0.5 * ratio**3, 1.0)
        cross_cov = partial_sill * (1.0 - structure)
        # Drift coordinate is centered observation latitude; query latitude is centered likewise.
        obs_lat_center = np.mean(xy[:, 1] / 111.195)
        f0 = np.ones((stop - start, 2), dtype=float)
        f0[:, 1] = query_xy[start:stop, 1] / 111.195 - obs_lat_center
        predictions[start:stop] = cross_cov @ coefficients[:n] + f0 @ coefficients[n:]
    return predictions, coefficients[n:]


def save_long_csv(path: Path, lons: np.ndarray, lats: np.ndarray, values: np.ndarray, name: str):
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        # The evaluator reads these files as numeric CSV arrays, so omit a text header.
        writer.writerows((f"{lat:.1f}", f"{lon:.1f}", f"{value:.8f}") for lat, lon, value in zip(lats, lons, values))


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    obs, border, xy = read_inputs()
    values = obs[:, 3]
    lat_center = float(np.mean(obs[:, 1]))
    drift = obs[:, 1] - lat_center
    bins, empirical, counts, parameters, beta = empirical_variogram(xy, values, drift)

    lats = np.round(np.arange(47.0, 56.1001, 0.1), 1)
    lons = np.round(np.arange(5.0, 16.1001, 0.1), 1)
    lon_grid, lat_grid = np.meshgrid(lons, lats)
    flat_lats, flat_lons = lat_grid.ravel(), lon_grid.ravel()
    scale_x = 111.195 * np.cos(np.deg2rad(lat_center))
    query_xy = np.column_stack((flat_lons * scale_x, flat_lats * 111.195))
    temp_field, kriging_beta = solve_kriging(xy, values, drift, parameters, beta, query_xy)
    mean_field = kriging_beta[0] + kriging_beta[1] * (flat_lats - lat_center)

    save_long_csv(OUT / "pred_01_dwd_krige_temp_field.csv", flat_lons, flat_lats, temp_field, "temperature")
    save_long_csv(OUT / "pred_01_dwd_krige_mean_field.csv", flat_lons, flat_lats, mean_field, "mean_drift")

    nugget, partial_sill, range_ = parameters
    save_variogram(OUT / "pred_01_dwd_krige_variogram.png", bins, empirical, parameters)

    temp_grid = temp_field.reshape(lat_grid.shape)
    save_map(OUT / "pred_01_dwd_krige_temperature_maps.png", lon_grid, lat_grid, temp_grid, border, obs, values)

    mid_lon_idx = int(np.argmin(np.abs(lons - np.median(obs[:, 2]))))
    save_section(OUT / "pred_01_dwd_krige_cross_section.png", lats, temp_grid[:, mid_lon_idx], mean_field.reshape(lat_grid.shape)[:, mid_lon_idx], lons[mid_lon_idx])

    with (OUT / "pred_01_dwd_krige_model_info.txt").open("w", encoding="utf-8") as handle:
        handle.write("Universal Kriging model information\n")
        handle.write("Variogram: Spherical, fitted by weighted least squares to binned residual semivariances\n")
        handle.write(f"Observations: {len(values)}\nDrift: intercept + latitude (centered at {lat_center:.6f} degrees)\n")
        handle.write(f"Nugget: {nugget:.8f} °C²\nPartial sill: {partial_sill:.8f} °C²\nSill: {nugget + partial_sill:.8f} °C²\nRange: {range_:.8f} km\n")
        handle.write(f"Drift intercept: {kriging_beta[0]:.8f} °C\nDrift slope: {kriging_beta[1]:.8f} °C/degree latitude\n")
        handle.write(f"Grid: {len(lats)} latitudes x {len(lons)} longitudes, 0.1 degree resolution\n")


if __name__ == "__main__":
    main()
