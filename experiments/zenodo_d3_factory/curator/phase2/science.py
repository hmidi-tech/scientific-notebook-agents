"""Reviewed standalone computations adapted from the Phase 2 source cells."""

import csv
import math


def rows(path, delimiter=","):
    with path.open(newline="", encoding="utf-8-sig") as stream:
        return list(csv.DictReader(stream, delimiter=delimiter))


def crop_join(folder):
    """Recover the original 2018 satellite–weather join and crop label encoding."""
    weather = rows(folder / "weather.csv")
    harmonics = rows(folder / "harmonics.csv")
    keys = ("uniqueID", "lat", "lon", "gridID", "state", "fips5")
    numeric = {"lat", "lon", "gridID", "fips5"}
    weather_fields = [name for name in weather[0] if name.endswith("_2018")]

    def join_key(row):
        return tuple(float(row[k]) if k in numeric else row[k] for k in keys)

    complete = {
        join_key(record) for record in weather if all(record[k] for k in (*keys, *weather_fields))
    }
    out = []
    for row in harmonics:
        if not row["cropland"] or not row["BLUE_constant"] or row["year"] != "2018":
            continue
        code = int(row["cropland"])
        if join_key(row) in complete and (code <= 60 or 66 <= code <= 77 or code >= 196):
            encoded = {1: 1, 5: 5}.get(code, 0)
            out.append(([row["uniqueID"]], [code, encoded, float(row["GCVI_constant"])]))
    return sorted(out)


def figure_lines(folder):
    out = []
    experiment = "Generation_time_y.Alpha"
    for clade in ("Birds", "Mammals"):
        points = rows(folder / f"{clade}_observations.csv")
        xs = [float(r["xvar"]) for r in points if r["experiment"] == experiment]
        parameters = rows(folder / f"{clade}_fit.csv")
        (fit,) = [r for r in parameters if r["experiment"] == experiment]
        x0, x1 = min(xs), max(xs)
        intercept, slope = float(fit["pgls_ml_intercept"]), float(fit["pgls_ml_slope"])
        out.append(([clade], [len(xs), x0, x1, intercept + slope * x0, intercept + slope * x1]))
    return out


def width_tradeoffs(folder):
    widths = (2, 4, 6, 8)
    metrics = {width: rows(folder / f"width_{width}.csv")[0] for width in widths}
    initial = float(metrics[2]["test_mse"])
    out = []
    for width in widths:
        row = metrics[width]
        train, val, test = (float(row[field]) for field in ("train_mse", "val_mse", "test_mse"))
        out.append(
            ([str(width)], [test, test - train, test - val, 100 * (initial - test) / initial])
        )
    return out


def climate_baselines(folder):
    models = ("AED", "ANN", "LR", "VAE")
    metrics = {model: rows(folder / f"{model}.csv")[0] for model in models}
    baseline = float(metrics["LR"]["test_mse"])
    out = []
    for model, row in sorted(
        metrics.items(), key=lambda item: (float(item[1]["test_mse"]), item[0])
    ):
        mse, bias = float(row["test_mse"]), float(row["test_bias"])
        spread = math.sqrt(mse - bias * bias)
        out.append(([model], [100 * (baseline - mse) / baseline, math.sqrt(mse), bias, spread]))
    return sorted(out)
