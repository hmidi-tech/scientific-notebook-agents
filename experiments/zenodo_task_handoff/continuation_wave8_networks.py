"""Spatial point pattern, network dynamics and digit-law methods on published tables."""

from collections import defaultdict, deque
from math import asin, cos, fsum, log10, radians, sin, sqrt

_ROUTES = "task_zenodo_20488_cyclic_and_feedforward_triads"
_CAST = "task_zenodo_20337_greedy_independent_representative_set"
_PANEL = "task_zenodo_20431_texas_jobless_concentration"
_R = 6371.0088
_GRAPH = (
    "Build an undirected simple graph from source and target. "
)

CASES = {
    "clark_evans_spherical_nearest_neighbor_ratio": (
        _ROUTES,
        "benchmark/datasets/geographic.csv",
        "Collect each distinct airport code with its latitude and longitude from the origin and "
        "destination columns. Keep airports with latitude from 24 to 50 and longitude from -125 "
        "to -66 degrees. Compute each airport's haversine distance to its nearest other "
        "airport on a sphere of radius 6371.0088 km. Take the area of that latitude-longitude "
        "window on the sphere, without edge correction. With density n/area, the expected mean "
        "under complete spatial randomness is 1/(2*sqrt(density)) and its standard error "
        "0.26136/sqrt(n*density). Return one row with airports, mean_nearest_km, expected_km, "
        "ratio and z_score.",
        "NumPy vectorized great-circle distance matrix using the arctangent form.",
    ),
    "route_dominator_bottleneck_airports": (
        _ROUTES,
        "benchmark/datasets/geographic.csv",
        "Build the directed graph of distinct origin to destination routes. Rooted at ANC, "
        "airport v dominates airport u when u differs from v and every route path from ANC to u "
        "passes through v. Among airports reachable from ANC, excluding ANC itself, return the "
        "five that dominate the most airports (ties alphabetically) with airport, dominated and "
        "reachable (count of airports reachable from ANC including it, repeated).",
        "Breadth-first reachability after removing each candidate airport.",
    ),
    "friedkin_johnsen_equilibrium_opinions": (
        _CAST,
        "benchmark/datasets/encounters.csv",
        _GRAPH + "Row-normalize the weight column over each character's neighbors to get W. "
        "Run Friedkin-Johnsen opinion dynamics x = 0.8*W*x + 0.2*s to equilibrium, where the "
        "innate opinion s is 1 for Valjean, 0 for Javert and 0.5 for everyone else. Return the "
        "eight characters with the highest equilibrium opinion as character and opinion, by "
        "decreasing opinion (compare after rounding to 10 decimals), ties alphabetically.",
        "NumPy direct solve of the equilibrium system.",
    ),
    "rich_club_degree_threshold_connectivity": (
        _CAST,
        "benchmark/datasets/encounters.csv",
        _GRAPH + "For degree thresholds 5, 10, 15 and 20, keep the characters whose degree is "
        "strictly greater than the threshold and compute the unnormalized rich-club "
        "coefficient 2E/(N(N-1)) of the induced subgraph. Ignore weights. Return k, nodes, "
        "edges and coefficient in increasing k.",
        "NumPy adjacency submatrices.",
    ),
    "mean_field_sis_endemic_prevalence": (
        _CAST,
        "benchmark/datasets/encounters.csv",
        _GRAPH + "Ignore weights. For the N-intertwined mean-field SIS model with recovery rate "
        "1, set the infection rate to 2 divided by the adjacency spectral radius and find the "
        "positive endemic equilibrium p_i = beta*(Ap)_i / (1 + beta*(Ap)_i). Return one row "
        "with spectral_radius, infection_rate, mean_prevalence, most_infected (character name) "
        "and max_prevalence.",
        "SciPy root solving with a NumPy symmetric eigenvalue.",
    ),
    "benford_first_digit_conformity": (
        _PANEL,
        "benchmark/datasets/panel.csv",
        "Take every positive civilian_labor_force value and its leading decimal digit. Compare "
        "digit counts with Benford's law log10(1+1/d). Return one row for each digit 1 to 9 "
        "with digit, count, expected_proportion, chi_square (Pearson statistic over all nine "
        "digits, repeated) and mean_absolute_deviation (of the nine proportions, repeated).",
        "NumPy leading digits from base-10 logarithms.",
    ),
}
DIVERSITY = {
    "clark_evans_spherical_nearest_neighbor_ratio": "Point-pattern test of spatial randomness.",
    "route_dominator_bottleneck_airports": "Mandatory-passage structure from a source.",
    "friedkin_johnsen_equilibrium_opinions": "Anchored consensus dynamics on a network.",
    "rich_club_degree_threshold_connectivity": "Connectivity among high-degree nodes.",
    "mean_field_sis_endemic_prevalence": "Nonlinear epidemic equilibrium on a network.",
    "benford_first_digit_conformity": "Digit-distribution conformity test.",
}


def _airports(rows):
    points = {}
    for row in rows:
        for side in ("origin", "destination"):
            points[row[side]] = (float(row[side + "_lat"]), float(row[side + "_lon"]))
    return [p for _, p in sorted(points.items()) if 24 <= p[0] <= 50 and -125 <= p[1] <= -66]


def _spatial_row(nearest):
    n = len(nearest)
    area = _R**2 * (sin(radians(50)) - sin(radians(24))) * radians(59)
    density = n / area
    observed = fsum(nearest) / n
    expected = 1 / (2 * sqrt(density))
    return [
        {
            "airports": n,
            "mean_nearest_km": observed,
            "expected_km": expected,
            "ratio": observed / expected,
            "z_score": (observed - expected) / (0.26136 / sqrt(n * density)),
        }
    ]


def _spatial(rows):
    points = [(radians(a), radians(b)) for a, b in _airports(rows)]
    nearest = []
    for i, (a, b) in enumerate(points):
        nearest.append(
            min(
                2 * _R * asin(sqrt(sin((c - a) / 2) ** 2 + cos(a) * cos(c) * sin((d - b) / 2) ** 2))
                for j, (c, d) in enumerate(points)
                if i != j
            )
        )
    return _spatial_row(nearest)


def _arcs(rows):
    graph = defaultdict(set)
    for row in rows:
        if row["origin"] != row["destination"]:
            graph[row["origin"]].add(row["destination"])
    return graph


def _reach(graph, root, removed=None):
    seen, queue = {root}, deque([root])
    while queue:
        for node in graph.get(queue.popleft(), ()):
            if node != removed and node not in seen:
                seen.add(node)
                queue.append(node)
    return seen


def _dominator_rows(counts, reachable):
    order = sorted(counts, key=lambda v: (-counts[v], v))[:5]
    return [{"airport": v, "dominated": counts[v], "reachable": reachable} for v in order]


def _dominators(rows):
    graph = _arcs(rows)
    nodes = _reach(graph, "ANC")
    parents = defaultdict(set)
    for u in nodes:
        for v in graph.get(u, ()):
            parents[v].add(u)
    dom = {v: set(nodes) for v in nodes}
    dom["ANC"] = {"ANC"}
    changed = True
    while changed:
        changed = False
        for v in sorted(nodes - {"ANC"}):
            new = set.intersection(*(dom[p] for p in parents[v])) | {v}
            if new != dom[v]:
                dom[v], changed = new, True
    counts = {v: sum(v in dom[u] for u in nodes if u != v) for v in nodes if v != "ANC"}
    return _dominator_rows(counts, len(nodes))


def _graph(rows):
    graph = defaultdict(dict)
    for row in rows:
        a, b, w = row["source"], row["target"], float(row["weight"])
        if a != b:
            graph[a][b] = graph[b][a] = w
    return graph


def _opinion_rows(opinion):
    order = sorted(opinion, key=lambda v: (-round(opinion[v], 10), v))[:8]
    return [{"character": v, "opinion": float(opinion[v])} for v in order]


def _innate(name):
    return {"Valjean": 1.0, "Javert": 0.0}.get(name, 0.5)


def _opinions(rows):
    graph = _graph(rows)
    x = {v: _innate(v) for v in graph}
    for _ in range(300):
        x = {
            v: 0.8 * fsum(w * x[u] for u, w in graph[v].items()) / fsum(graph[v].values())
            + 0.2 * _innate(v)
            for v in graph
        }
    return _opinion_rows(x)


def _rich_club(rows):
    graph = _graph(rows)
    out = []
    for k in (5, 10, 15, 20):
        club = {v for v in graph if len(graph[v]) > k}
        edges = sum(len(club & graph[v].keys()) for v in club) // 2
        n = len(club)
        out.append(
            {"k": k, "nodes": n, "edges": edges, "coefficient": 2 * edges / (n * (n - 1))}
        )
    return out


def _sis_row(radius, prevalence):
    top = max(sorted(prevalence), key=prevalence.__getitem__)
    return [
        {
            "spectral_radius": float(radius),
            "infection_rate": float(2 / radius),
            "mean_prevalence": float(fsum(prevalence.values()) / len(prevalence)),
            "most_infected": top,
            "max_prevalence": float(prevalence[top]),
        }
    ]


def _sis(rows):
    graph = _graph(rows)
    x = {v: 1.0 for v in graph}
    radius = 0.0
    for _ in range(3000):
        y = {v: x[v] + fsum(x[u] for u in graph[v]) for v in graph}
        norm = sqrt(fsum(t * t for t in y.values()))
        radius = norm / sqrt(fsum(t * t for t in x.values())) - 1
        x = {v: t / norm for v, t in y.items()}
    beta = 2 / radius
    p = {v: 1.0 for v in graph}
    for _ in range(1000):
        force = {v: beta * fsum(p[u] for u in graph[v]) for v in graph}
        p = {v: f / (1 + f) for v, f in force.items()}
    return _sis_row(radius, p)


def _benford_rows(counts):
    n = sum(counts)
    expected = [log10(1 + 1 / d) for d in range(1, 10)]
    chi = fsum((c - n * e) ** 2 / (n * e) for c, e in zip(counts, expected, strict=True))
    mad = fsum(abs(c / n - e) for c, e in zip(counts, expected, strict=True)) / 9
    return [
        {
            "digit": d,
            "count": int(counts[d - 1]),
            "expected_proportion": expected[d - 1],
            "chi_square": chi,
            "mean_absolute_deviation": mad,
        }
        for d in range(1, 10)
    ]


def _benford(rows):
    counts = [0] * 9
    for row in rows:
        text = row["civilian_labor_force"]
        if text and float(text) > 0:
            counts[int(str(int(float(text)))[0]) - 1] += 1
    return _benford_rows(counts)


def reference(method, rows):
    """Calculate the result using only the Python standard library."""
    return {
        "clark_evans_spherical_nearest_neighbor_ratio": _spatial,
        "route_dominator_bottleneck_airports": _dominators,
        "friedkin_johnsen_equilibrium_opinions": _opinions,
        "rich_club_degree_threshold_connectivity": _rich_club,
        "mean_field_sis_endemic_prevalence": _sis,
        "benford_first_digit_conformity": _benford,
    }[method](rows)


def _spatial_oracle(rows):
    import numpy as np

    p = np.radians(_airports(rows))
    lat, lon = p[:, 0], p[:, 1]
    delta = lon[None] - lon[:, None]
    x = np.cos(lat)[None] * np.sin(delta)
    y = np.cos(lat)[:, None] * np.sin(lat)[None]
    y = y - np.sin(lat)[:, None] * np.cos(lat)[None] * np.cos(delta)
    z = np.sin(lat)[:, None] * np.sin(lat)[None]
    z = z + np.cos(lat)[:, None] * np.cos(lat)[None] * np.cos(delta)
    d = _R * np.arctan2(np.hypot(x, y), z)
    np.fill_diagonal(d, np.inf)
    return _spatial_row([float(v) for v in d.min(1)])


def _dominators_oracle(rows):
    graph = _arcs(rows)
    nodes = _reach(graph, "ANC")
    counts = {
        v: len(nodes - _reach(graph, "ANC", v) - {v}) for v in nodes if v != "ANC"
    }
    return _dominator_rows(counts, len(nodes))


def _adjacency(rows, weighted):
    import numpy as np

    graph = _graph(rows)
    names = sorted(graph)
    a = np.array([[graph[u].get(v, 0.0) for v in names] for u in names])
    return names, a if weighted else (a > 0).astype(float)


def _opinions_oracle(rows):
    import numpy as np

    names, a = _adjacency(rows, True)
    w = a / a.sum(1, keepdims=True)
    x = np.linalg.solve(np.eye(len(names)) - 0.8 * w, 0.2 * np.array([_innate(v) for v in names]))
    return _opinion_rows(dict(zip(names, map(float, x), strict=True)))


def _rich_club_oracle(rows):
    import numpy as np

    _, a = _adjacency(rows, False)
    out = []
    for k in (5, 10, 15, 20):
        keep = np.flatnonzero(a.sum(1) > k)
        n, edges = len(keep), int(a[np.ix_(keep, keep)].sum()) // 2
        out.append(
            {"k": k, "nodes": n, "edges": edges, "coefficient": 2 * edges / (n * (n - 1))}
        )
    return out


def _sis_oracle(rows):
    import numpy as np
    from scipy.optimize import root

    names, a = _adjacency(rows, False)
    radius = np.linalg.eigvalsh(a)[-1]
    beta = 2 / radius
    solution = root(
        lambda p: p - beta * (a @ p) / (1 + beta * (a @ p)), np.full(len(names), 0.6), tol=1e-13
    )
    return _sis_row(radius, dict(zip(names, map(float, solution.x), strict=True)))


def _benford_oracle(rows):
    import numpy as np

    values = np.array([float(r["civilian_labor_force"] or 0) for r in rows])
    values = values[values > 0]
    digits = (values // 10 ** np.floor(np.log10(values))).astype(int)
    return _benford_rows([int(v) for v in np.bincount(digits, minlength=10)[1:]])


def oracle(method, rows):
    """Run the second calculation written by the same curator with other algorithms."""
    return {
        "clark_evans_spherical_nearest_neighbor_ratio": _spatial_oracle,
        "route_dominator_bottleneck_airports": _dominators_oracle,
        "friedkin_johnsen_equilibrium_opinions": _opinions_oracle,
        "rich_club_degree_threshold_connectivity": _rich_club_oracle,
        "mean_field_sis_endemic_prevalence": _sis_oracle,
        "benford_first_digit_conformity": _benford_oracle,
    }[method](rows)
