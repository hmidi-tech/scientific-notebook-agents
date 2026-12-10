"""Measure per-row classification trust on the Iris notebook's example split."""

import json
from pathlib import Path

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.multiclass import OneVsRestClassifier
from sklearn.neighbors import KDTree


def main():
    inputs = Path("benchmark/datasets")
    data = json.loads((inputs / "input_1.json").read_text())
    config = json.loads((inputs / "input_2.json").read_text())
    features = np.array(data["measurements"])
    features = (features - features.mean(axis=0)) / features.std(axis=0)
    targets = np.array(data["species"])
    train = config["training_rows"]
    test = config["query_rows"]
    model = OneVsRestClassifier(LogisticRegression(solver="liblinear", random_state=0))
    model.fit(features[train], targets[train])
    predicted = model.predict(features[test])
    distances = {}
    for label in model.classes_:
        points = features[train][targets[train] == label]
        radii = KDTree(points).query(points, k=config["filter_neighbors"] + 1)[0][:, -1]
        kept = points[radii <= np.percentile(radii, config["filter_percentile"])]
        distances[label] = KDTree(kept).query(features[test], k=config["query_neighbors"])[0][:, -1]
    results = []
    for position, row in enumerate(test):
        label = predicted[position]
        other = min((d[position], k) for k, d in distances.items() if k != label)
        score = other[0] / (distances[label][position] + config["epsilon"])
        results.append({
            "row": row, "predicted_species": str(label), "closest_other_species": str(other[1]),
            "trust_score": float(score),
        })
    output = Path("pred_results")
    output.mkdir(exist_ok=True)
    (output / "iris_trust.json").write_text(json.dumps(results, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
