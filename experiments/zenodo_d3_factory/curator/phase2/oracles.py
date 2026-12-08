"""Independent table calculations for the Phase 2 session-assisted references."""

import io

import numpy as np
import pandas as pd


def crop_oracle(read):
    names = ["uniqueID", "cropland", "CDL", "GCVI_constant"]
    data = pd.read_csv(
        io.BytesIO(read("19519:data/example_samples/allFeatures_grid250pts_2018_0.csv")),
        dtype={"uniqueID": str},
        usecols=names,
    )[names].sort_values("uniqueID")
    return [
        {"key": [point], "values": [code, label, feature]}
        for point, code, label, feature in data.itertuples(index=False, name=None)
    ]


def line_oracle(read):
    rows = []
    prefix = "4678:scripts/pgls_res/Me5/"
    for group in ("Birds", "Mammals"):
        observations = pd.read_table(io.BytesIO(read(f"{prefix}{group}.xy_data.tsv")))
        parameters = pd.read_table(io.BytesIO(read(f"{prefix}{group}.model_params.tsv")))
        points = observations.set_index("experiment").loc["Generation_time_y.Alpha", "xvar"]
        fit = parameters.set_index("experiment").loc["Generation_time_y.Alpha"]
        bounds = np.array([points.min(), points.max()])
        predictions = np.polynomial.polynomial.polyval(
            bounds, fit[["pgls_ml_intercept", "pgls_ml_slope"]].to_numpy(dtype=float)
        )
        rows.append({"key": [group], "values": [int(points.size), *bounds, *predictions]})
    return rows


def width_oracle(read):
    frames = {
        width: pd.read_csv(
            io.BytesIO(read(f"4253:perf_analy/VAE_clim_clim_conv_BN{width}_PNAS_scaling.csv"))
        ).iloc[0]
        for width in (2, 4, 6, 8)
    }
    df = pd.DataFrame.from_dict(frames, orient="index")
    numbers = df[["test_mse"]].assign(
        generalization=df.test_mse.subtract(df.train_mse),
        test_validation=df.test_mse.subtract(df.val_mse),
        relative=df.test_mse.divide(df.test_mse.at[2]).rsub(1).mul(100),
    )
    return [
        {"key": [str(i)], "values": values.tolist()}
        for i, values in zip(df.index, numbers.values, strict=True)
    ]


def baselines_oracle(read):
    files = {
        "AED": "AED_clim_clim_conv",
        "ANN": "reference_ANN",
        "LR": "LR_clim_clim_conv",
        "VAE": "VAE_clim_clim_conv_BN5",
    }
    frames = {
        group: pd.read_csv(io.BytesIO(read(f"4256:perf_analy/{name}.csv"))).iloc[0]
        for group, name in files.items()
    }
    df = pd.DataFrame.from_dict(frames, orient="index")
    bias = df.test_bias
    mse = df.test_mse
    columns = np.stack(
        [100 * (1 - mse / mse.at["LR"]), np.sqrt(mse), bias, np.sqrt(mse - np.square(bias))],
        axis=-1,
    )
    return [
        {"key": [name], "values": values.tolist()}
        for name, values in zip(df.index, columns, strict=True)
    ]


def iris_oracle(read):
    from scipy.spatial.distance import cdist

    data = np.loadtxt(
        io.BytesIO(read("6270:sklearn/datasets/data/iris.csv")), delimiter=",", skiprows=1
    )
    features, labels = data[:, :4], data[:, 4].astype(int)
    z = (features - np.mean(features, axis=0)) / np.std(features, axis=0)
    distances = cdist(z, z)
    np.fill_diagonal(distances, np.inf)
    second = np.stack(
        [np.partition(distances[:, labels == k], 1, axis=1)[:, 1] for k in range(3)], axis=1
    )
    same = second[np.arange(labels.size), labels].copy()
    second[np.arange(labels.size), labels] = np.inf
    ratio = second.min(axis=1) / same
    return [
        {
            "key": [name],
            "values": [
                int(mask.sum()),
                float(ratio[mask].mean()),
                float(np.median(ratio[mask])),
                int(np.sum(ratio[mask] < 1)),
            ],
        }
        for k, name in enumerate(("setosa", "versicolor", "virginica"))
        if (mask := labels == k).any()
    ]


def elbow_oracle(read):
    from scipy.optimize import brentq

    arms = np.loadtxt(io.BytesIO(read("22642:data/r_elbowflexors.mot")), skiprows=7)
    caps = np.loadtxt(io.BytesIO(read("22642:data/f_elbowflexors.mot")), skiprows=7)
    result = []
    for index, (arm, cap) in enumerate(zip(arms, caps, strict=True)):
        lever, limits = arm[2:], cap[2:]
        max_torque = lever @ limits
        if max_torque < 20:
            solution = np.zeros(3)
            feasible = 0
        else:

            def balance(scale, arms, maxima):
                return arms @ np.clip(arms * scale, 0, maxima) - 20

            root = brentq(balance, 0, np.max(limits / lever), args=(lever, limits), xtol=1e-11)
            solution = np.clip(lever * root, 0, limits)
            feasible = 1
            assert np.isclose(lever @ solution, 20)
        result.append(
            {"key": [f"{index:03}"], "values": [arm[1], max_torque, feasible, *solution.tolist()]}
        )
    return result


def income_oracle(read):
    from sklearn.metrics import balanced_accuracy_score, brier_score_loss, confusion_matrix

    frame = pd.read_csv(
        io.BytesIO(read("6281:adult.data")),
        header=None,
        usecols=[12, 14],
        skipinitialspace=True,
        names=range(15),
    )
    frame = frame.assign(tier=pd.cut(frame[12], [0, 30, 44, np.inf]), label=frame[14].eq(">50K"))
    train, test = np.split(np.arange(frame.shape[0]), [2 * frame.shape[0] // 3])
    probabilities = frame.iloc[train].groupby("tier", observed=True).label.mean()
    forecast = frame.iloc[test].tier.map(probabilities).astype(float)
    target = frame.iloc[test].label
    naive = np.repeat(frame.iloc[train].label.mean(), target.size)
    rows = [
        {
            "key": ["brier"],
            "values": [
                target.size,
                brier_score_loss(target, forecast),
                brier_score_loss(target, naive),
            ],
        },
    ]
    for threshold in (0.25, 0.35):
        decision = forecast.ge(threshold)
        matrix = confusion_matrix(target, decision, labels=[False, True])
        rows.append(
            {
                "key": [f"threshold_{threshold:.2f}"],
                "values": [*matrix.ravel().tolist(), balanced_accuracy_score(target, decision)],
            }
        )
    return rows
