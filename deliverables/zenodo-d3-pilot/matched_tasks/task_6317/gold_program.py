"""Compute average partial dependence of daily bike rentals on temperature."""

import json
from pathlib import Path

import numpy as np
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestRegressor
from sklearn.model_selection import train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler


def main():
    inputs = Path("benchmark/datasets")
    data = json.loads((inputs / "input_1.json").read_text())
    config = json.loads((inputs / "input_2.json").read_text())
    columns = data["feature_names"]
    features = np.array(data["features"])
    train, _, rentals, _ = train_test_split(
        features, data["rental_counts"], test_size=config["test_size"], random_state=0
    )
    cat = [columns.index(name) for name in config["categorical_features"]]
    num = [index for index in range(len(columns)) if index not in cat]
    preprocessing = ColumnTransformer(
        [("categories", OneHotEncoder(handle_unknown="ignore"), cat),
         ("numerical", StandardScaler(), num)],
        sparse_threshold=0,
    )
    model = make_pipeline(preprocessing, RandomForestRegressor(n_estimators=100, random_state=0))
    model.fit(train, rentals)
    temperature = columns.index("temp")
    results = []
    for value in config["temperature_grid"]:
        changed = train.copy()
        changed[:, temperature] = value
        results.append({"normalized_temperature": value,
                        "mean_predicted_rentals": float(model.predict(changed).mean())})
    output = Path("pred_results")
    output.mkdir(exist_ok=True)
    (output / "bike_temperature.json").write_text(json.dumps(results, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
