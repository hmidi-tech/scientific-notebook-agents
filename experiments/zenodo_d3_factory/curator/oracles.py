"""Independent library calculations for manually reviewed task recipes."""

from pathlib import Path

import numpy as np
import pandas as pd
from scipy.integrate import cumulative_trapezoid
from scipy.stats import linregress
from sklearn.metrics import mean_squared_error, r2_score


def force_trace(root):
    raw = np.loadtxt(root / "vertical_force.txt")
    mass = np.mean(raw[:60]) / 9.8
    return mass, raw - raw.min()


def flight(root):
    _, force = force_trace(root)
    i, *_, j = np.flatnonzero(force < 10)
    t = np.arange(force.size) / 600
    elapsed = t[j] - t[i]
    return [(["flight"], [t[i], t[j], elapsed, 9.8 / 8 * elapsed**2])]


def propulsion(root):
    mass, force = force_trace(root)
    start = np.flatnonzero(force < 0.95 * mass * 9.8)[0]
    end = np.flatnonzero(force < 10)[0]
    segment = force[start : end + 1]
    acceleration = segment / mass - 9.8
    velocity = cumulative_trapezoid(acceleration, dx=1 / 600, initial=0)
    displacement = cumulative_trapezoid(velocity, dx=1 / 600, initial=0)
    return [
        (
            ["propulsion"],
            [
                start / 600,
                end / 600,
                mass,
                mass * velocity[-1],
                velocity[-1],
                displacement[-1],
                (segment * velocity).max(),
            ],
        )
    ]


def mass_models(root):
    names = (
        "dempster.tsv",
        "female.tsv",
        "male.tsv",
    )
    masses = [pd.read_csv(root / f, sep="\t", index_col="Segment")["Mass"] for f in names]
    old = [
        "Foot",
        "Leg",
        "Thigh",
        "Pelvis",
        "Abdomen",
        "Thorax",
        "Trunk",
        "Upper arm",
        "Forearm",
        "Hand",
        "Head neck",
    ]
    new = [
        "Foot",
        "Shank",
        "Thigh",
        "Lower trunk",
        "Middle trunk",
        "Upper trunk",
        "Trunk",
        "Upper arm",
        "Forearm",
        "Hand",
        "Head",
    ]
    original = masses[0].loc[old].to_numpy()
    models = np.column_stack([masses[1].loc[new], masses[2].loc[new]])
    pct = np.around(100 * (models - original[:, None]) / original[:, None])
    return [([label], values) for label, values in zip(new, pct.tolist(), strict=True)]


def county_agreement(root):
    a = pd.read_csv(root / "nass.csv", dtype=str).dropna()
    a["observed"] = pd.to_numeric(a["Value"].str.replace(",", ""), errors="coerce") * 0.00404686
    a["masterid"] = pd.to_numeric(a["state_fips_code"], errors="coerce") * 1000 + pd.to_numeric(
        a["county_code"], errors="coerce"
    )
    a = a.dropna(subset=["masterid", "observed"])
    m = pd.read_csv(root / "csdl.csv", usecols=["masterid", "1", "STATEFP"]).rename(
        columns={"1": "model"}
    )
    a = a[a.masterid.isin(m.masterid)]
    d = m.merge(a[["masterid", "observed"]], on="masterid", validate="1:1").dropna()
    d["model"] /= 1e6
    return [
        (
            [f"{int(state):02d}"],
            [
                len(group),
                (group.model - group.observed).mean(),
                mean_squared_error(group.observed, group.model),
                r2_score(group.observed, group.model),
            ],
        )
        for state, group in d.groupby("STATEFP")
    ]


def rotation(root):
    survey = pd.read_csv(root / "survey.csv")
    survey["soy_fraction"] = survey.soy_estimate / (survey.corn_estimate + survey.soy_estimate)
    tables = [pd.read_csv(root / f"rotation_{year}.csv") for year in (2001, 2005, 2010)]
    remote = pd.concat(tables).rename(columns={"STATE_ABBR": "state"})
    remote["remote_fraction"] = remote["5"] / (remote["1"] + remote["5"])
    pairs = survey.merge(remote, on=["state", "year"]).dropna(
        subset=["soy_fraction", "remote_fraction"]
    )
    result = []
    for year, group in pairs.groupby("year"):
        fit = linregress(group.soy_fraction, group.remote_fraction)
        result.append(([str(year)], [len(group), fit.slope, fit.intercept, fit.rvalue**2]))
    return result


def municipal(root):
    result = []
    for file in sorted(root.glob("municipal_*.csv")):
        data = pd.read_csv(file)
        row = data[data.RegName.str.strip().eq("AMHERSTBURG")].iloc[0]
        values = row.iloc[2:].to_numpy(dtype=float)
        early = np.average(values[0:30])
        late = np.average(values[90:119])
        result.append(([row.RCPs], [30, 29, early, late, late - early]))
    return result


def regional(root):
    data = pd.read_csv(root / "regions.csv")
    labels = data[["RegName", "RCPs"]].assign(RegName=data.RegName.str.strip())
    values = data.iloc[:, -20:].mean(axis=1)
    pivot = labels.assign(mean=values).pivot(index="RegName", columns="RCPs", values="mean")
    return [
        ([name.strip()], [row["RCP2.6"], row["RCP8.5"], row["RCP8.5"] - row["RCP2.6"]])
        for name, row in pivot.sort_index().iterrows()
    ]


def province(root):
    data = pd.read_csv(root / "heating.csv", index_col="Year").sort_index()
    mid = data.loc[2041:2070].mean()
    end = data.loc[2071:2099]
    return [([key], [mid[key], end[key].mean(), end[key].min()]) for key in sorted(mid.index)]


def pendulum(root):
    data = np.loadtxt(root / "pendulum.csv", skiprows=1, delimiter=",")
    t = data[:, 0]
    points = data[:, 1:].reshape(-1, 3, 3)

    def normalized(x):
        return x / np.linalg.norm(x, axis=1, keepdims=True)

    axis = points[:, 1] - points[:, 0]
    e1 = normalized(axis)
    e2 = normalized(np.cross(points[:, 2] - points[:, 1], axis))
    e3 = np.cross(e1, e2)
    velocities = [
        np.einsum("ij,ij->i", np.gradient(basis, t[1], axis=0), cross_basis)
        for basis, cross_basis in ((e2, e3), (e3, e1), (e1, e2))
    ]
    return [([str(i)], [t[i], *(w[i] for w in velocities)]) for i in (20, 75, 125, 175, 220, 275)]


def limb_inertia(root):
    coordinates = np.array([[101.1, 1.3], [84.9, 11.0], [86.4, 54.9], [72.1, 92.8]]) / 100
    labels = ["Foot", "Leg", "Thigh"]
    metadata = pd.read_csv(root / "dempster.tsv", sep="\t", index_col="Segment").loc[labels]
    segments = np.diff(coordinates, axis=0)
    masses = metadata["Mass"].to_numpy() * 100
    centers = coordinates[1:] - metadata["CM prox"].to_numpy()[:, None] * segments
    length_sq = np.sum(segments**2, axis=1)
    local = masses * length_sq * metadata["Rg CM"].to_numpy() ** 2
    center = np.average(centers, weights=masses, axis=0)

    # Use the moment about the coordinate origin and subtract the combined offset.
    origin_moment = local.sum() + np.dot(masses, np.sum(centers**2, axis=1))
    limb_moment = origin_moment - masses.sum() * np.dot(center, center)
    hip = coordinates[-1]
    hip_moment = origin_moment + masses.sum() * (np.dot(hip, hip) - 2 * np.dot(hip, center))
    return [
        *[([name], [*c, moment]) for name, c, moment in zip(labels, centers, local, strict=True)],
        (["Lower limb"], [*center, limb_moment, hip_moment, masses.sum()]),
    ]


def oracle_for(function, dataset_dir):
    methods = {
        f.__name__: f
        for f in (
            county_agreement,
            flight,
            limb_inertia,
            mass_models,
            municipal,
            pendulum,
            propulsion,
            province,
            regional,
            rotation,
        )
    }
    return [
        {"key": key, "values": [float(value) for value in values]}
        for key, values in methods[function](Path(dataset_dir))
    ]
