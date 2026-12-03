"""Reviewed numerical slices and independent references for the Python recovery study."""

import ast
import csv
import json
import math
import statistics
from fractions import Fraction
from io import StringIO


def cell_source(document, index):
    cell = document["cells"][index]
    if cell["cell_type"] != "code":
        raise ValueError(f"Expected a code cell at index {index}")
    return "".join(cell["source"])


def function(document, index, name):
    source = cell_source(document, index)
    lines = [line for line in source.splitlines() if not line.lstrip().startswith("%matplotlib ")]
    tree = ast.parse("\n".join(lines))
    matches = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == name]
    if len(matches) != 1:
        raise ValueError(f"Expected one {name} definition")
    return matches[0]


def numeric_case(source, expected, *, inputs=None, atol=1e-9, rtol=1e-8):
    return {
        "source": source, "inputs": inputs or {}, "expected": expected, "atol": atol, "rtol": rtol,
    }


def lorenz(document, _):
    solver = function(document, 10, "solve_lorenz")
    rhs = next(node for node in solver.body if isinstance(node, ast.FunctionDef))
    source = "import numpy as np\nfrom scipy.integrate import odeint\n"
    source += "sigma, beta, rho = 10.0, 8.0 / 3.0, 28.0\n" + ast.unparse(rhs) + "\n"
    source += """
def recover(inputs):
    path = odeint(lorenz_deriv, inputs['start'], inputs['time'], atol=1e-11, rtol=1e-11)
    return {'status': 'EXECUTED', 'values': path.ravel().tolist()}
"""
    start = [-2.0, 3.0, 5.0]
    times = [index / 50 for index in range(6)]
    expected = start.copy()
    x, y, z = start
    step = 1 / 100_000
    for _ in times[1:]:
        for _ in range(2000):
            a, b, c = x + 5 * step * (y - x), y + step / 2 * (28 * x - x * z - y), z + step / 2 * (x * y - 8 * z / 3)
            x += 10 * step * (b - a)
            y += step * (28 * a - a * c - b)
            z += step * (a * b - 8 * c / 3)
        expected.extend((x, y, z))
    return numeric_case(source, expected, inputs={"start": start, "time": times}, atol=1e-7)


def factoring(document, _):
    source = cell_source(document, 4) + "\n" + cell_source(document, 5) + "\n"
    source += ast.unparse(function(document, 6, "factorit")) + "\n"
    source += """
def recover(inputs):
    values = []
    for n in inputs['powers']:
        expression = factorit(n)
        for p in (-3, -2, 0, 2, 3):
            values.append(int(expression.rhs.subs(x, p)))
    return {'status': 'EXECUTED', 'values': values}
"""
    powers = [2, 3, 6, 12, 15, 20]
    return numeric_case(
        source, [p**n - 1 for n in powers for p in (-3, -2, 0, 2, 3)],
        inputs={"powers": powers}, atol=0, rtol=0,
    )


def beats(document, _):
    definition = function(document, 5, "beat_freq")
    removed = [
        statement for statement in definition.body
        if isinstance(statement, ast.Expr) and isinstance(statement.value, ast.Call)
        and isinstance(statement.value.func, ast.Name) and statement.value.func.id == "display"
    ]
    if len(removed) != 1:
        raise ValueError("Expected one sound presentation call")
    definition.body.remove(removed[0])
    source = "import numpy as np\n" + ast.unparse(definition) + """
def recover(inputs):
    values = beat_freq()
    return {'status': 'EXECUTED', 'values': [float(values[i]) for i in inputs['indices']]}
"""
    indices = [*range(0, 24000, 137), 23999]
    expected = [
        2 * math.sin(math.pi * 444 * (i * 3 / 23999))
        * math.cos(math.pi * 4 * (i * 3 / 23999))
        for i in indices
    ]
    return numeric_case(source, expected, inputs={"indices": indices}, atol=1e-10)


def graph(document, _):
    source = "import networkx as nx\n" + ast.unparse(function(document, 6, "erdos_renyi"))
    source += """
def recover(inputs):
    values = []
    for n in inputs['sizes']:
        for p in (0, 1):
            graph = erdos_renyi(n, 1, 1, p)
            values.extend((len(graph), graph.number_of_edges(), *sorted(dict(graph.degree).values())))
    return {'status': 'EXECUTED', 'values': values}
"""
    sizes = [2, 7, 19, 30]
    expected = []
    for n in sizes:
        expected.extend((n, 0, *([0] * n), n, n * (n - 1) // 2, *([n - 1] * n)))
    return numeric_case(source, expected, inputs={"sizes": sizes}, atol=0, rtol=0)


def design_efficiency(document, _):
    source = ast.unparse(function(document, 45, "conceptual_tvalue_calculator"))
    source += """
def recover(inputs):
    return {'status': 'EXECUTED', 'values': [
        v for row in inputs['signals'] for v in conceptual_tvalue_calculator(*row)
    ]}
"""
    signals = [["0.50", "2.80", "0.02"], ["0.25", "2.80", "0.04"], ["1.00", "2.80", "0.02"]]
    expected = []
    for amplitude, noise, variance in (map(Fraction, row) for row in signals):
        expected.extend((float((amplitude / noise) / variance), float(variance**-1)))
    return numeric_case(
        source, expected, inputs={"signals": [[float(x) for x in r] for r in signals]},
    )


def contrast(document, _):
    source = "import numpy as np\n" + ast.unparse(function(document, 17, "design_variance"))
    source += """
def recover(inputs):
    values = []
    for grid in inputs['designs']:
        design = np.array([[1, x] for x in grid])
        values.extend((float(design_variance(design, 1)),
                       float(design_variance(design, np.array([1, -1])))))
    return {'status': 'EXECUTED', 'values': values}
"""
    grids = [[-3, -1, 1, 3], [1, 2, 5, 9], [-2, 1, 2, 7]]
    expected = []
    for grid in grids:
        mean = Fraction(sum(grid), len(grid))
        ss = sum((x - mean)**2 for x in grid)
        expected.extend((float(ss**-1), float(Fraction(1, len(grid)) + (-1 - mean)**2 / ss)))
    return numeric_case(source, expected, inputs={"designs": grids})


def linear_demo(document, _):
    parts = [cell_source(document, index) for index in (7, 9, 11, 26, 28)]
    r2 = cell_source(document, 40)
    original = "np.sum((y - y_hat) ** 2)"
    if r2.count(original) != 1:
        raise ValueError("Expected the archived column-versus-vector subtraction")
    parts.append(r2.replace(original, "np.sum((y.ravel() - y_hat) ** 2)"))
    analysis = ast.parse("\n".join(parts))
    analysis.body = [
        node for node in analysis.body
        if not (isinstance(node, ast.Expr) and isinstance(node.value, ast.Call)
                and isinstance(node.value.func, ast.Name) and node.value.func.id == "print")
    ]
    source = "import numpy as np\n" + ast.unparse(analysis) + """
def recover(inputs):
    return {'status': 'EXECUTED', 'values': [*est_betas.ravel().tolist(), float(r_squared)],
            'reference_inputs': data.tolist()}
"""
    return numeric_case(source, linear_reference)


def linear_reference(records):
    x, y = zip(*records)
    xbar = math.fsum(x) / len(x)
    ybar = math.fsum(y) / len(y)
    slope = math.fsum((i - xbar) * (j - ybar) for i, j in records)
    slope /= math.fsum((i - xbar)**2 for i in x)
    intercept = ybar - slope * xbar
    error = math.fsum((j - (intercept + slope * i))**2 for i, j in records)
    variation = math.fsum((j - ybar)**2 for j in y)
    return [intercept, slope, 1 - error / variation]


def sgd(document, _):
    definition = ast.unparse(function(document, 4, "linear_regression"))
    if definition.count("m += m * diff * learning_rate") != 1:
        raise ValueError("Expected the archived slope update")
    source = "learning_rate = 0.03\nepochs = 1000\n"
    source += definition.replace("m += m * diff * learning_rate", "m += x[i] * diff * learning_rate")
    source += """
def recover(inputs):
    a, b = linear_regression(inputs['x'], inputs['y'])
    return {'status': 'EXECUTED', 'values': [a, b, a * 0.25 + b]}
"""
    return numeric_case(source, [2.5, -0.75, -0.125], inputs={
        "x": [-1, -.5, 0, .5, 1], "y": [-3.25, -2, -.75, .5, 1.75],
    })


def gradient(document, _):
    source = "import numpy as np\n" + cell_source(document, 1) + """
def recover(inputs):
    values = []
    for row in inputs['rows']:
        features, weights, bias, target, lr = row
        x, w = np.array(features), np.array(weights)
        updated, new_bias = update_weights(x, target, w, bias, lr)
        values.extend((*updated.tolist(), float(new_bias)))
    return {'status': 'EXECUTED', 'values': values}
"""
    rows = [
        ([0.2, -0.4], [0.3, 0.1], 0.07, 1, 0.1),
        ([2, -1], [-0.3, 0.4], -0.39, 0, 0.2),
        ([0, 1], [-0.5, 0.7], .11, 1, .15),
    ]
    expected = []
    h = 1e-5
    for x, w, bias, label, lr in rows:
        params = [*w, bias]

        def loss(p):
            logit = math.fsum(a * b for a, b in zip([*x, 1], p))
            return math.log1p(math.exp(logit)) - label * logit

        for i, value in enumerate(params):
            left, right = params.copy(), params.copy()
            left[i] -= h
            right[i] += h
            expected.append(value - lr * ((loss(right) - loss(left)) / (2 * h)))
    return numeric_case(source, expected, inputs={"rows": rows}, atol=1e-8)


def scattering(document, _):
    definition = function(document, 1, "debye")
    weighted = len(definition.args.args) == 5
    source = "import numpy as np\n" + ast.unparse(definition) + "\n"
    weight_parameter = ", amp" if weighted else ""
    source += f"""
def recover(inputs):
    q = np.asarray(inputs['q'])
    x = np.asarray([0., 3., 3.])
    y = np.asarray([0., 0., 4.])
    values = []
    for amp in inputs['weights']:
        values.extend(debye(q, x, y, 20.{weight_parameter}).tolist())
    return {{'status': 'EXECUTED', 'values': values}}
"""
    q = [.05, .125, .25, .5, .75, 1, 1.5, 2]
    weights = [0.65, 1.25] if weighted else [1.0]
    expected = [
        (amp**2) * max(0, sum(math.sin(k * r) / (k * r) for r in (3, 4, 5)))
        for amp in weights for k in q
    ]
    return numeric_case(source, expected, inputs={"q": q, "weights": weights})


def pastas_response(document, assets):
    if 'responses["Exponential"]' not in cell_source(document, 18):
        raise ValueError("The notebook's comparison must include an exponential response")
    tree = ast.parse(assets["pastas/rfunc.py"])
    exp = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "Exponential")
    step = next(n for n in exp.body if isinstance(n, ast.FunctionDef) and n.name == "step")
    source = "from __future__ import annotations\nimport numpy as np\n"
    source += "class Exponential:\n    def get_t(self, p, dt, cutoff, maxtmax):\n        return np.asarray(dt)\n"
    source += "\n".join("    " + line for line in ast.unparse(step).splitlines())
    source += """
def recover(inputs):
    t = np.asarray(inputs['time'])
    step = Exponential().step(inputs['parameters'], t)
    return {'status': 'EXECUTED', 'values': [*step.tolist(), *np.diff(step, prepend=0.).tolist()]}
"""
    time = [1.0, 2.0, 7.0, 14.0, 30.0, 90.0]
    values = [-1.25 * math.expm1(-t / 12) for t in time]
    blocks = [b - a for a, b in zip([0.0, *values], values)]
    return numeric_case(source, values + blocks, inputs={"time": time, "parameters": [1.25, 12]})



CITIES = ("barcelona", "helsinki", "nantes")


def cycling_inputs(assets):
    datasets = {}
    for city in CITIES:
        prefix = f"zipped_data/{city}/cycling_safety_{city}"
        license_text = assets[prefix + "_license.txt"]
        expected_terms = (
            "Creative Commons Attribution 4.0 International License"
            if city != "nantes" else "LICENCE OUVERTE/OPEN LICENCE v2"
        )
        if expected_terms not in license_text:
            raise ValueError(f"Recorded data terms differ for {city}")
        rows = list(csv.DictReader(StringIO(assets[prefix + ".csv"])))
        # The recovered calculations use coordinate pairs only.
        points = [[float(row["Longitude"]), float(row["Latitude"])] for row in rows]
        if not points or any(not -180 <= lon <= 180 or not -90 <= lat <= 90 for lon, lat in points):
            raise ValueError(f"Invalid input coordinates for {city}")
        datasets[city] = (prefix, points)
    return datasets


def cycling_geojson(document, assets):
    if "points_from_xy(data.Longitude, data.Latitude)" not in cell_source(document, 4):
        raise ValueError("Expected the notebook's longitude-first point conversion")
    datasets = cycling_inputs(assets)
    expected = []
    for prefix, _ in datasets.values():
        published = json.loads(assets[prefix + ".geojson"])
        expected.extend(value for row in published["features"] for value in row["geometry"]["coordinates"])
    source = """
def recover(inputs):
    converted = []
    for points in inputs['datasets'].values():
        features = [
            {'type': 'Feature', 'geometry': {'type': 'Point', 'coordinates': [lon, lat]}}
            for lon, lat in points
        ]
        converted.extend(value for feature in features for value in feature['geometry']['coordinates'])
    return {'status': 'EXECUTED', 'values': converted}
"""
    case = numeric_case(source, expected, inputs={
        "datasets": {city: points for city, (_, points) in datasets.items()},
    }, atol=1e-7, rtol=1e-10)
    case["data_terms"] = "CC BY 4.0 (Barcelona and Helsinki); Open Licence v2 (Nantes)"
    return case


def cycling_summary(document, assets):
    if "data.describe()" not in cell_source(document, 4):
        raise ValueError("Expected the notebook's statistical summary operation")
    datasets = cycling_inputs(assets)
    expected = []
    for _, points in datasets.values():
        for coordinate in zip(*points):
            n = len(coordinate)
            quartiles = statistics.quantiles(coordinate, n=4, method="inclusive")
            expected.extend((n, statistics.fmean(coordinate), statistics.stdev(coordinate),
                             min(coordinate), *quartiles, max(coordinate)))
    source = """
import pandas as pd

def recover(inputs):
    values = []
    for points in inputs['datasets'].values():
        observed = pd.DataFrame(points, columns=['Longitude', 'Latitude']).describe()
        values.extend(observed['Longitude'].tolist())
        values.extend(observed['Latitude'].tolist())
    return {'status': 'EXECUTED', 'values': values}
"""
    case = numeric_case(source, expected, inputs={
        "datasets": {city: points for city, (_, points) in datasets.items()},
    }, atol=1e-10)
    case["data_terms"] = "CC BY 4.0 (Barcelona and Helsinki); Open Licence v2 (Nantes)"
    return case


def groundwater_signature(document, assets):
    if "ps.stats.signatures.summary(head1)" not in cell_source(document, 5):
        raise ValueError("Expected the notebook's signature summary")
    definitions = ast.parse(assets["pastas/stats/signatures.py"])
    maximum = next(n for n in definitions.body if isinstance(n, ast.FunctionDef)
                   and n.name == "mean_annual_maximum")
    source = "from __future__ import annotations\nimport pandas as pd\nimport io\n" + ast.unparse(maximum)
    source += """
def recover(inputs):
    values = []
    for raw, header_lines in inputs['records']:
        series = pd.read_csv(io.StringIO(raw), skiprows=header_lines, index_col=0,
                             parse_dates=True).squeeze()
        if header_lines:
            series = series.resample('D').mean().loc['2012':]
        result = mean_annual_maximum(series, normalize=False)
        values.append(float(result))
    return {'status': 'EXECUTED', 'values': values}
"""
    annual = []
    records = []
    for suffix, skip in (("head_threshold.csv", 0), ("head_wagna.csv", 2)):
        key = next(key for key in assets if key.endswith("/" + suffix))
        content = assets[key]
        records.append((content, skip))
        values = list(csv.reader(StringIO(content)))[skip + 1:]
        per_day = {}
        for date, value in values:
            if value and (not skip or date[:4] >= "2012"):
                per_day.setdefault(date[:10], []).append(float(value))
        per_year = {}
        for day, numbers in per_day.items():
            year = day[:4]
            per_year[year] = max(per_year.get(year, -math.inf), statistics.fmean(numbers))
        annual.append(statistics.fmean(per_year.values()))
    case = numeric_case(source, annual, inputs={"records": records})
    case["data_terms"] = (
        "Wagna redistribution requires provider permission; companion input terms unverified"
    )
    return case



def heatmap_maximum(document, _):
    setup = ast.parse(cell_source(document, 7)).body[0]
    if not isinstance(setup, ast.Assign):
        raise ValueError("Expected the archived heatmap data")
    rows = ast.literal_eval(setup.value.args[0])
    expected = {}
    for x, y, value in rows:
        key = (x, y)
        expected[key] = max(expected.get(key, -math.inf), value)
    source = "import numpy as np\nimport holoviews as hv\n" + ast.unparse(setup)
    source += """
def recover(inputs):
    maxima = heatmap.aggregate(function=np.max).dframe()
    return {'status': 'EXECUTED', 'values': [
        float(v) for row in sorted(maxima.itertuples(index=False, name=None)) for v in row
    ]}
"""
    values = [v for key in sorted(expected) for v in (*key, expected[key])]
    return numeric_case(source, values, atol=0, rtol=0)


def vortex_field(document, _):
    body = ast.parse(cell_source(document, 3)).body[:3]
    source = "import numpy as np\n" + ast.unparse(ast.Module(body=body, type_ignores=[]))
    source += """
def recover(inputs):
    return {'status': 'EXECUTED', 'values': [
        float(v) for point in zip(sine_rings.ravel(), exp_falloff.ravel()) for v in point
    ]}
"""
    expected = []
    for x in range(-10, 10):
        for y in range(-10, 10):
            radius2 = (x*x + y*y) / 16
            expected.extend((math.pi * (1 + math.sin(radius2)), math.exp(-radius2 / 8)))
    return numeric_case(source, expected)


def histogram_counts(document, _):
    body = ast.parse(cell_source(document, 3)).body[:3]
    source = "import numpy as np\n" + ast.unparse(ast.Module(body=body, type_ignores=[]))
    source += """
def recover(inputs):
    return {'status': 'EXECUTED', 'values': [*frequencies.tolist(), *edges.tolist()],
            'reference_inputs': data.tolist()}
"""

    def reference(data):
        low, high = min(data), max(data)
        width = (high - low) / 20
        counts = [0] * 20
        for value in data:
            counts[min(19, int((value - low) / width))] += 1
        edges = [low + i * width for i in range(20)] + [high]
        return counts + edges

    return numeric_case(source, reference)


def dragon_curve(document, _):
    definition = ast.parse(cell_source(document, 4)).body[0]
    if not isinstance(definition, ast.ClassDef) or definition.name != "DragonCurve":
        raise ValueError("Expected the archived DragonCurve")
    source = "import numpy as np\n" + ast.unparse(definition)
    source += """
def recover(inputs):
    values = []
    for level in inputs['levels']:
        trace = DragonCurve(-200, 0, level).trace
        values.append(len(trace))
        values.extend(float(v) for point in trace for v in point)
    return {'status': 'EXECUTED', 'values': values}
"""
    expected = []
    levels = [1, 3, 5, 7]
    directions = [(1, 0), (0, 1), (-1, 0), (0, -1)]
    for level in levels:
        expanded = "FX"
        for _ in range(level):
            expanded = expanded.translate({ord("X"): "X+YF+", ord("Y"): "-FX-Y"})
        x, y, heading = -200, 0, 0
        expected.extend((expanded.count("F") + 1, x, y))
        for label in expanded:
            if label == "+":
                heading -= 1
            elif label == "-":
                heading += 1
            elif label == "F":
                dx, dy = directions[heading % 4]
                x, y = x + dx, y + dy
                expected.extend((x, y))
    return numeric_case(source, expected, inputs={"levels": levels})


def normal_distribution(document, _):
    statements = ast.parse(cell_source(document, 3)).body
    variables = {"mu", "x", "pdf", "cdf"}
    numeric = []
    for statement in statements:
        if not isinstance(statement, ast.Assign):
            continue
        target = statement.targets[0]
        if isinstance(target, ast.Name) and target.id == "norm":
            break
        if isinstance(target, ast.Tuple) or (isinstance(target, ast.Name) and target.id in variables):
            numeric.append(statement)
    if len(numeric) != 4:
        raise ValueError("Expected four assignments for the first distribution")
    source = "import numpy as np\nimport scipy.special\n"
    source += ast.unparse(ast.Module(body=numeric, type_ignores=[]))
    source += """
def recover(inputs):
    return {'status': 'EXECUTED', 'values': [*pdf.tolist(), *cdf.tolist()]}
"""
    distribution = statistics.NormalDist(0, .5)
    q = [-2 + 4 * i / 999 for i in range(1000)]
    return numeric_case(source, [distribution.pdf(x) for x in q] + [distribution.cdf(x) for x in q])



def postal_rates(document, _):
    body = cell_source(document, 3)
    source = "import holoviews as hv\n" + body + """
def recover(inputs):
    rates = []
    for item in (stamp, postcard):
        rates.extend(round(100 * float(value)) for value in item.dimension_values(1))
    return {'status': 'EXECUTED', 'values': rates}
"""
    # Historical year-end rates, independently transcribed from the USPS tables.
    changes = (
        {1999: 33, 2001: 34, 2002: 37, 2006: 39, 2007: 41, 2008: 42,
         2009: 44, 2012: 45, 2013: 46, 2014: 49},
        {1999: 20, 2001: 21, 2002: 23, 2006: 24, 2007: 26, 2008: 27,
         2009: 28, 2011: 29, 2012: 32, 2013: 33, 2014: 34, 2015: 35},
    )
    expected = [
        rates[max(y for y in rates if y <= year)]
        for rates in changes for year in range(1999, 2016)
    ]
    case = numeric_case(source, expected, atol=0, rtol=0)
    case["data_terms"] = "Historical rate figures published by the U.S. Postal Service"
    return case



def energy_flows(document, assets):
    raw = assets["examples/assets/energy.csv"]
    original = "pd.read_csv('../../../assets/energy.csv')"
    data_source = cell_source(document, 2)
    if data_source.count(original) != 1 or "hv.Sankey(edges" not in cell_source(document, 4):
        raise ValueError("Expected the archived energy data and Sankey construction")
    rows = list(csv.DictReader(StringIO(raw)))
    weights = [float(row["value"]) for row in rows]
    expected = [len(rows), math.fsum(weights), max(weights)]
    source = """
from io import StringIO
import holoviews as hv
import pandas as pd

def recover(inputs):
    edges = pd.read_csv(StringIO(inputs['edges']))
    sankey = hv.Sankey(edges, label='Energy Diagram')
    values = sankey.dimension_values(2)
    return {'status': 'EXECUTED', 'values': [len(values), float(values.sum()), float(values.max())]}
"""
    case = numeric_case(source, expected, inputs={"edges": raw})
    case["data_terms"] = "Unverified for the archived energy-flow example"
    return case


DEFINITIONS = {
    4417: ("lorenz-trajectory", lorenz, "SYNTHETIC"),
    4425: ("polynomial-factorization", factoring, "SYNTHETIC"),
    4432: ("beat-waveform", beats, "SYNTHETIC"),
    4435: ("graph-generator-endpoints", graph, "SYNTHETIC"),
    6154: ("cycling-coordinates-to-geojson", cycling_geojson, "TESTED_REAL"),
    6163: ("cycling-coordinate-summary", cycling_summary, "TESTED_REAL"),
    8124: ("design-efficiency", design_efficiency, "SYNTHETIC"),
    8125: ("contrast-variance", contrast, "SYNTHETIC"),
    8130: ("least-squares-fit", linear_demo, "SYNTHETIC"),
    16305: ("regression-sgd", sgd, "SYNTHETIC"),
    16332: ("logistic-gradient", gradient, "SYNTHETIC"),
    20313: ("heatmap-maximum", heatmap_maximum, "SYNTHETIC"),
    20319: ("vortex-vector-field", vortex_field, "SYNTHETIC"),
    20339: ("histogram-bin-counts", histogram_counts, "SYNTHETIC"),
    20440: ("postal-rate-series", postal_rates, "TESTED_REAL"),
    20454: ("dragon-curve", dragon_curve, "SYNTHETIC"),
    20462: ("energy-flow-totals", energy_flows, "TESTED_REAL"),
    20464: ("normal-distribution", normal_distribution, "SYNTHETIC"),
    22842: ("groundwater-annual-maximum", groundwater_signature, "TESTED_REAL"),
    22860: ("groundwater-exponential-response", pastas_response, "SYNTHETIC"),
    23444: ("debye-scattering", scattering, "SYNTHETIC"),
    23445: ("debye-scattering", scattering, "SYNTHETIC"),
    23446: ("debye-scattering", scattering, "SYNTHETIC"),
}
