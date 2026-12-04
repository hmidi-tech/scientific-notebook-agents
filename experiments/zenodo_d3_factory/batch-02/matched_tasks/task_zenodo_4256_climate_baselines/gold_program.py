import csv
import math


def rows(path, delimiter=","):
    with path.open(newline="", encoding="utf-8-sig") as stream:
        return list(csv.DictReader(stream, delimiter=delimiter))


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


if __name__ == "__main__":
    import json
    from pathlib import Path
    rows = climate_baselines(Path("benchmark/datasets"))
    destination = Path("pred_results") / 'climate_baselines.json'
    destination.parent.mkdir(exist_ok=True)
    values = [dict(key=key, values=metrics) for key, metrics in rows]
    destination.write_text(json.dumps(values, allow_nan=False) + "\n", encoding="utf-8")
