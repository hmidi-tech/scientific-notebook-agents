import csv


def rows(path, delimiter=","):
    with path.open(newline="", encoding="utf-8-sig") as stream:
        return list(csv.DictReader(stream, delimiter=delimiter))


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


if __name__ == "__main__":
    import json
    from pathlib import Path
    rows = figure_lines(Path("benchmark/datasets"))
    destination = Path("pred_results") / 'figure_lines.json'
    destination.parent.mkdir(exist_ok=True)
    values = [dict(key=key, values=metrics) for key, metrics in rows]
    destination.write_text(json.dumps(values, allow_nan=False) + "\n", encoding="utf-8")
