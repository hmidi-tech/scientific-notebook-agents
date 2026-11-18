"""Run a bounded, independent universal kriging audit on hash-verified Task 290 inputs."""

import argparse
import hashlib
import json
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import scipy
from scipy.spatial.distance import cdist

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from scientific_notebook_agents.evaluation.spatial import (  # noqa: E402
    LAG_EDGES_KM,
    LATITUDE_SPLIT,
    LONGITUDE_SPLIT,
    RADIUS_KM,
    design,
    predict,
    scores,
    spherical,
    train,
    xyz,
)
from scientific_notebook_agents.safety import contained, project_output  # noqa: E402

INSPECTION = ROOT / "reports/task95-20261118/additional-tasks-v1.json"


def run(observations: np.ndarray, borders: np.ndarray, output: Path) -> dict:
    positions, values = observations[:, 1:3], observations[:, 3]
    folds = 2 * (positions[:, 0] >= LATITUDE_SPLIT) + (positions[:, 1] >= LONGITUDE_SPLIT)
    model_names = ("training_mean", "latitude_ols", "universal_kriging")
    held_out = {name: np.full(len(values), np.nan) for name in model_names}
    fold_receipts = []
    for fold in range(4):
        test = folds == fold
        training = ~test
        model, sites, _, beta, alpha = train(positions[training], values[training])
        tests = positions[test]
        held_out["training_mean"][test] = np.mean(values[training])
        held_out["latitude_ols"][test] = design(tests) @ model["ols_coefficients"]
        held_out["universal_kriging"][test], _ = predict(tests, model, sites, beta, alpha)
        fold_receipts.append(
            {
                "quadrant": ("southwest", "southeast", "northwest", "northeast")[fold],
                "test_stations": int(sum(test)),
                "training_stations": int(sum(training)),
                "model": model,
                "scores": {
                    name: scores(values[test], held_out[name][test]) for name in model_names
                },
            }
        )
    if not all(np.isfinite(column).all() for column in held_out.values()):
        raise ValueError("At least one held-out prediction is missing or nonfinite")
    model, sites, covariance, beta, alpha = train(positions, values)
    # Integer tenths make the interval closed and avoid floating arange stop ambiguity.
    lat = np.arange(470, 562) / 10.0
    lon = np.arange(50, 162) / 10.0
    grid = np.array(np.meshgrid(lat, lon, indexing="ij")).reshape(2, -1).T
    field, mean = predict(grid, model, sites, beta, alpha)
    if not np.isfinite(field).all() or not np.isfinite(mean).all():
        raise ValueError("Nonfinite field")

    # Cross-check the dual GLS predictor with the augmented kriging-weight system.
    anchors = grid[[0, 111, len(grid) // 2, -112, -1]]
    f = design(positions)
    target = design(anchors)
    cov = model["variance"] * spherical(cdist(sites, xyz(anchors)), model["length_chord_km"])
    system = np.block([[covariance, f], [f.T, np.zeros((2, 2))]])
    weights = np.linalg.solve(system, np.vstack((cov, target.T)))[: len(values)]
    direct = weights.T @ values
    via_gls, _ = predict(anchors, model, sites, beta, alpha)
    max_delta = float(np.max(np.abs(direct - via_gls)))
    drift_constraint = float(np.max(np.abs(weights.T @ f - target)))
    if max_delta > 1e-9 or drift_constraint > 1e-9:
        raise ValueError("Independent algebraic cross-check failed")

    output.mkdir(parents=True, mode=0o700, exist_ok=False)
    np.savetxt(output / "field.csv", field.reshape(len(lat), len(lon)), fmt="%.10f", delimiter=",")
    np.savetxt(output / "drift.csv", mean.reshape(len(lat), len(lon)), fmt="%.10f", delimiter=",")
    np.savetxt(output / "grid-latitude.csv", lat, fmt="%.1f")
    np.savetxt(output / "grid-longitude.csv", lon, fmt="%.1f")
    return {
        "stations": len(values),
        "border_points": len(borders),
        "outputs_sha256": {
            p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(output.glob("*.csv"))
        },
        "border_axis_order_inferred": "longitude, latitude",
        "full_model": model,
        "grid": {
            "shape": [len(lat), len(lon)],
            "axis_order": ["ascending latitude", "ascending longitude"],
            "latitude_endpoints_degrees": lat[[0, -1]].tolist(),
            "longitude_endpoints_degrees": lon[[0, -1]].tolist(),
            "field_range_input_units": [float(field.min()), float(field.max())],
            "drift_north_minus_south_input_units": float(mean[-1] - mean[0]),
            "independent_augmented_system_anchors": len(anchors),
            "max_predictor_delta_at_anchors": max_delta,
            "max_constraint_residual_at_anchors": drift_constraint,
            "numpy_arange_native_shape_on_this_host": [
                len(np.arange(47, 56.1, 0.1)),
                len(np.arange(5, 16.1, 0.1)),
            ],
        },
        "holdout": {
            "latitude_split_degrees": LATITUDE_SPLIT,
            "longitude_split_degrees": LONGITUDE_SPLIT,
            "one_prediction_per_station_per_method": True,
            "folds": fold_receipts,
            "pooled": {name: scores(values, held_out[name]) for name in model_names},
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private-output", type=Path, required=True)
    parser.add_argument("--receipt", type=Path, required=True)
    args = parser.parse_args()
    private, receipt = map(project_output, (args.private_output, args.receipt))
    if not private.is_relative_to(ROOT / ".local") or private.exists() or receipt.exists():
        parser.error("Use a fresh private directory below .local/ and a fresh receipt path")
    metadata = json.loads(INSPECTION.read_bytes())
    task = next(row for row in metadata["tasks"] if row["task_id"] == "task_290")
    input_hashes = {}
    arrays = []
    for name in ("temp_obs.txt", "de_borders.txt"):
        source = task["files"][name]
        data = contained(ROOT, source["local_path"]).read_bytes()
        digest = hashlib.sha256(data).hexdigest()
        if digest != source["sha256"]:
            raise ValueError(f"Unexpected input hash: {name}")
        input_hashes[name] = digest
        arrays.append(np.loadtxt(data.splitlines()))
    obs, borders = arrays
    if obs.shape != (493, 4) or borders.shape != (492, 2):
        raise ValueError("Unexpected observation or border layout")
    if not np.isfinite(obs).all() or not np.isfinite(borders).all():
        raise ValueError("Input contains nonfinite values")
    if len(np.unique(obs[:, 0])) != len(obs):
        raise ValueError("Non-unique station identifiers")

    start = time.monotonic()
    result = run(obs, borders, private)
    receipt.parent.mkdir(parents=True, exist_ok=True)
    report = {
        "evidence_type": "TESTED_REAL_INPUT_INDEPENDENT_METHOD",
        "created_utc": datetime.now(UTC).isoformat(),
        "task": "task_290",
        "runtime_seconds": time.monotonic() - start,
        "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "inspection_sha256": hashlib.sha256(INSPECTION.read_bytes()).hexdigest(),
        "image_digest_from_inspection": task["image"],
        "input_hashes_sha256": input_hashes,
        "environment": {
            "python": sys.version.split()[0],
            "numpy": np.__version__,
            "scipy": scipy.__version__,
        },
        "native_evaluation": "NOT_RUN",
        "gstools_runtime": "NOT_RUN",
        "agent_execution": "NOT_RUN",
        "configuration": {
            "training_variogram": "OLS latitude residuals, Matheron, pair-weighted fit",
            "distance": "great-circle lag bins, spherical kernel evaluated on chord distance",
            "earth_radius_km": RADIUS_KM,
            "minimum_pairs_per_bin": 30,
            "maximum_lag_km": float(LAG_EDGES_KM[-1]),
            "length_bounds_km": [25, 1600],
            "drift": "intercept and centered latitude",
            "held_out_unit": "station in one of four fixed geographic quadrants",
            "units": "as stored; upstream example labels Celsius but file-level linkage unverified",
        },
        **result,
    }
    with receipt.open("x", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2, allow_nan=False)
        stream.write("\n")
    print(json.dumps(result["holdout"]["pooled"], indent=2))


if __name__ == "__main__":
    main()
