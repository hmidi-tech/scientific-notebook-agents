"""Reviewed standard-library computations distilled from selected source cells."""

import csv
import math
import statistics
from collections import defaultdict


def jump_data(root):
    force = [float(line) for line in (root / "vertical_force.txt").read_text().splitlines()]
    minimum = min(force)
    return statistics.mean(force[:60]) / 9.8, [value - minimum for value in force]


def flight(root):
    _, corrected = jump_data(root)
    airborne = [i for i, val in enumerate(corrected) if val < 10]
    first, last = airborne[0] / 600, airborne[-1] / 600
    duration = last - first
    return [(["flight"], [first, last, duration, 9.8 * duration**2 / 8])]


def propulsion(root):
    mass, corrected = jump_data(root)
    weight = mass * 9.8
    start = next(i for i, value in enumerate(corrected) if value < 0.95 * weight)
    end = next(i for i, value in enumerate(corrected) if value < 10)
    force = corrected[start : end + 1]
    velocity = displacement = 0.0
    powers = [0.0]
    for left, right in zip(force[:-1], force[1:], strict=True):
        following = velocity + ((left + right) / 2 - weight) / (mass * 600)
        displacement += (velocity + following) / 1200
        velocity = following
        powers.append(right * velocity)
    return [
        (
            ["propulsion"],
            [start / 600, end / 600, mass, mass * velocity, velocity, displacement, max(powers)],
        )
    ]


def mass_models(root):
    def masses(name):
        with (root / name).open(newline="") as stream:
            return {r["Segment"]: float(r["Mass"]) for r in csv.DictReader(stream, delimiter="\t")}

    d, f, m = (masses(name) for name in ("dempster.tsv", "female.tsv", "male.tsv"))
    pairs = (
        ("Foot", "Foot"),
        ("Leg", "Shank"),
        ("Thigh", "Thigh"),
        ("Pelvis", "Lower trunk"),
        ("Abdomen", "Middle trunk"),
        ("Thorax", "Upper trunk"),
        ("Trunk", "Trunk"),
        ("Upper arm", "Upper arm"),
        ("Forearm", "Forearm"),
        ("Hand", "Hand"),
        ("Head neck", "Head"),
    )
    return [
        ([new], [round(100 * (f[new] - d[old]) / d[old]), round(100 * (m[new] - d[old]) / d[old])])
        for old, new in pairs
    ]


def county_agreement(root):
    grouped = defaultdict(list)
    with (root / "nass.csv").open(newline="") as stream:
        observed = {}
        for row in csv.DictReader(stream):
            if not (row["state_fips_code"].isdigit() and row["county_code"].isdigit()):
                continue
            try:
                area = float(row["Value"].replace(",", "")) * 4046.86 / 1e6
            except ValueError:
                continue
            county = str(int(row["state_fips_code"]) * 1000 + int(row["county_code"]))
            observed[county] = area
    with (root / "csdl.csv").open(newline="") as stream:
        for row in csv.DictReader(stream):
            if row["masterid"] in observed and row["1"]:
                state = f"{int(row['STATEFP']):02d}"
                grouped[state].append((observed[row["masterid"]], float(row["1"]) / 1e6))
    results = []
    for key, pairs in sorted(grouped.items()):
        x = [observed_area for observed_area, _ in pairs]
        errors = [b - a for a, b in pairs]
        mse = math.fsum(e**2 for e in errors) / len(pairs)
        results.append(
            ([key], [len(pairs), statistics.mean(errors), mse, 1 - mse / statistics.pvariance(x)])
        )
    return results


def rotation(root):
    def rows(name):
        with (root / name).open(newline="") as stream:
            return list(csv.DictReader(stream))

    estimates = {(r["state"], r["year"]): r for r in rows("survey.csv")}
    results = []
    for year in ("2001", "2005", "2010"):
        pairs = []
        for row in rows(f"rotation_{year}.csv"):
            survey = estimates.get((row["STATE_ABBR"], year))
            if survey is None or not survey["corn_estimate"] or not survey["soy_estimate"]:
                continue
            if not row["1"] or not row["5"]:
                continue
            a, b = float(survey["corn_estimate"]), float(survey["soy_estimate"])
            c, d = float(row["1"]), float(row["5"])
            if a + b and c + d:
                pairs.append((b / (a + b), d / (c + d)))
        x, y = zip(*pairs, strict=True)
        slope, intercept = statistics.linear_regression(x, y)
        results.append(([year], [len(x), slope, intercept, statistics.correlation(x, y) ** 2]))
    return results


def municipal(root):
    result = []
    for code in ("26", "45", "60", "85"):
        with (root / f"municipal_{code}.csv").open(newline="") as stream:
            rows = csv.reader(stream)
            next(rows)
            row = next(r for r in rows if r[1].strip() == "AMHERSTBURG")
        samples = [float(x) for x in row[2:]]
        early, late = samples[:30], samples[2071 - 1981 : 2100 - 1981]
        a, b = statistics.mean(early), statistics.mean(late)
        result.append(([row[0]], [len(early), len(late), a, b, b - a]))
    return result


def regional(root):
    means = {}
    with (root / "regions.csv").open(newline="") as stream:
        rows = csv.reader(stream)
        next(rows)
        for row in rows:
            if row[0] in ("RCP2.6", "RCP8.5"):
                means[row[1].strip(), row[0]] = statistics.mean(map(float, row[-20:]))
    return [
        ([region], [low, means[region, "RCP8.5"], means[region, "RCP8.5"] - low])
        for (region, scenario), low in sorted(means.items())
        if scenario == "RCP2.6"
    ]


def province(root):
    estimates = defaultdict(dict)
    with (root / "heating.csv").open(newline="") as stream:
        for row in csv.DictReader(stream):
            for col in ("RCP26", "RCP45", "RCP60", "RCP85"):
                estimates[col][int(row["Year"])] = float(row[col])
    return [
        (
            [key],
            [
                statistics.mean(series[y] for y in range(2041, 2071)),
                statistics.mean(series[y] for y in range(2071, 2100)),
                min(series[y] for y in range(2071, 2100)),
            ],
        )
        for key, series in sorted(estimates.items())
    ]


def pendulum(root):
    def difference(a, b):
        return [u - v for u, v in zip(a, b, strict=True)]

    def cross(a, b):
        return [a[(i + 1) % 3] * b[(i + 2) % 3] - a[(i + 2) % 3] * b[(i + 1) % 3] for i in range(3)]

    def unit(a):
        length = math.hypot(*a)
        return [v / length for v in a]

    frames = []
    time = []
    with (root / "pendulum.csv").open(newline="") as stream:
        rows = csv.reader(stream)
        next(rows)
        for raw in rows:
            t, *xyz = map(float, raw)
            axis = difference(xyz[3:6], xyz[:3])
            plane = difference(xyz[6:9], xyz[3:6])
            e1, e2 = unit(axis), unit(cross(plane, axis))
            time.append(t)
            frames.append((e1, e2, cross(e1, e2)))
    result = []
    for index in (20, 75, 125, 175, 220, 275):
        left, right = frames[index - 1], frames[index + 1]
        current = frames[index]
        dt = 2 * time[1]
        angular = []
        for i in range(3):
            a, b = (i + 1) % 3, (i + 2) % 3
            rate = [delta / dt for delta in difference(right[a], left[a])]
            angular.append(math.fsum(x * y for x, y in zip(rate, current[b], strict=True)))
        result.append(([str(index)], [time[index], *angular]))
    return result
