"""Independent curator checks for directed airline route methods."""

from collections import Counter, defaultdict
from itertools import combinations, product
from math import acos, asin, cos, floor, fsum, radians, sin, sqrt

_INPUT = "benchmark/datasets/geographic.csv"
_DIRECTED = "task_zenodo_20483_directed_strong_components"
_TRIADS = "task_zenodo_20488_cyclic_and_feedforward_triads"
_ROOT = "ANC"
_AIRPORTS = tuple("ADK ANC BRW FAI JNU KTN OME SCC SEA SIT".split())

_BY_CARRIER = (
    "Read geographic.csv. For each carrier, use its distinct directed origin-to-destination "
    "routes and discard self-loops. "
)
_OUTPUT = " Write a JSON array with exactly the requested keys to pred_results/result.json."

CASES = {
    "rooted_route_arborescence": (
        _DIRECTED,
        _INPUT,
        "Read geographic.csv. Use AS routes with both endpoints in ADK, ANC, BRW, FAI, JNU, "
        "KTN, OME, SCC, SEA, SIT, discarding self-loops and merging repeated directed pairs. "
        "On these ten airports, find a minimum-cost outward directed spanning tree rooted "
        "at ANC. Every other airport must have exactly one incoming selected route and be "
        "reachable from ANC using the selected routes. Each arc costs its rounded spherical "
        "great-circle distance using the endpoint coordinates and radius 6371 km; round "
        "to the nearest integer kilometre with halves rounded upward. If a directed pair "
        "has multiple costs, keep its lowest. Minimize the integer sum of route costs. "
        "Among tied trees choose the lexicographically smallest tuple "
        "of parent airport codes in ascending order of non-root destination code. Return "
        "origin, destination, and leg_km (integer arc cost) in ascending destination order."
        + _OUTPUT,
        "NetworkX Edmonds arborescence after removing arcs into ANC; spherical law of cosines "
        "and exact integer tie-breaking by ordered arc inclusion.",
    ),
    "directed_trophic_incoherence": (
        _DIRECTED,
        _INPUT,
        _BY_CARRIER
        + "Fit a real level h for every incident airport by minimizing the sum over directed "
        "routes u to v of (h[v] - h[u] - 1)^2. Within every weakly connected component "
        "set the mean level to zero. Compute incoherence as the mean squared residual over "
        "routes, and level_span as maximum minus minimum airport level across the carrier. "
        "Return carrier, airports, incoherence, and level_span sorted by carrier."
        + _OUTPUT,
        "SciPy sparse LSQR solves the directed edge-incidence least-squares problem directly.",
    ),
    "bipartite_route_nestedness": (
        _DIRECTED,
        _INPUT,
        _BY_CARRIER
        + "Build a binary bipartite route matrix whose rows are origins with at least one "
        "departure and columns are destinations with at least one arrival. Calculate "
        "origin_nodf for unordered pairs of distinct rows and destination_nodf for unordered "
        "pairs of distinct columns. For a pair with unequal degrees, its score is shared "
        "ones divided by the smaller degree. A tied-degree pair scores zero. Each NODF "
        "value is 100 times the mean over all pairs on its side, including tied-degree "
        "pairs, or zero if there are no pairs. Return carrier, origin_nodf and "
        "destination_nodf sorted by carrier."
        + _OUTPUT,
        "NumPy matrix products yield the complete origin and destination overlap matrices; "
        "strict degree masks select directed contributions.",
    ),
    "directed_degree_preserving_switches": (
        _TRIADS,
        _INPUT,
        _BY_CARRIER
        + "Count unordered pairs of distinct routes a→c and b→d eligible for a directed "
        "degree-preserving switch. The origins must differ and the destinations must differ. "
        "Deleting those two routes and inserting a→d and b→c must create neither a "
        "self-loop nor a duplicate of an existing route. Count each eligible pair once "
        "in the original graph. Return carrier, candidate_edge_pairs (all unordered pairs "
        "of distinct routes before eligibility checks), and valid_switches sorted by carrier."
        + _OUTPUT,
        "Count switches by unordered origin pair using products of exclusive destination "
        "set sizes after removing self-loop candidates.",
    ),
}


def _carrier_edges(rows):
    graphs = defaultdict(set)
    for row in rows:
        if row["origin"] != row["destination"]:
            graphs[row["carrier"]].add((row["origin"], row["destination"]))
    return graphs


def _coordinates(row, prefix):
    return tuple(radians(float(row[f"{prefix}_{axis}"])) for axis in ("lat", "lon"))


def _haversine(row):
    lat_a, lon_a = _coordinates(row, "origin")
    lat_b, lon_b = _coordinates(row, "destination")
    hav = sin((lat_b - lat_a) / 2) ** 2 + cos(lat_a) * cos(lat_b) * sin((lon_b - lon_a) / 2) ** 2
    return 2 * 6371 * asin(sqrt(min(1.0, hav)))


def _spherical_cosine(row):
    lat_a, lon_a = _coordinates(row, "origin")
    lat_b, lon_b = _coordinates(row, "destination")
    cosine = sin(lat_a) * sin(lat_b) + cos(lat_a) * cos(lat_b) * cos(lon_b - lon_a)
    return 6371 * acos(max(-1.0, min(1.0, cosine)))


def _alaska_costs(rows, distance):
    graph = {}
    airports = set(_AIRPORTS)
    for row in rows:
        u, v = row["origin"], row["destination"]
        if row["carrier"] == "AS" and u in airports and v in airports and u != v and v != _ROOT:
            cost = floor(distance(row) + 0.5)
            graph[u, v] = min(graph.get((u, v), cost), cost)
    return graph


def _tree_rows(costs, arcs):
    return [
        {"origin": u, "destination": v, "leg_km": costs[u, v]}
        for u, v in sorted(arcs, key=lambda arc: (arc[1], arc[0]))
    ]


def _all_reach_root(parents):
    reached = {_ROOT}
    for start in parents:
        visited = set()
        u = start
        while u not in reached:
            if u in visited:
                return False
            visited.add(u)
            u = parents[u]
        reached.update(visited)
    return True


def _minimum_arborescence(rows):
    costs = _alaska_costs(rows, _haversine)
    destinations = tuple(v for v in _AIRPORTS if v != _ROOT)
    predecessor_lists = [sorted(u for u, v in costs if v == dest) for dest in destinations]
    best = None
    for origins in product(*predecessor_lists):
        arcs = tuple(zip(origins, destinations, strict=True))
        key = sum(costs[arc] for arc in arcs), origins
        parents = dict(zip(destinations, origins, strict=True))
        if (best is None or key < best) and _all_reach_root(parents):
            best = key
    if best is None:
        raise ValueError("No rooted arborescence spans the prescribed airports")
    return _tree_rows(costs, zip(best[1], destinations, strict=True))


def _edmonds_oracle(rows):
    import networkx as nx

    costs = _alaska_costs(rows, _spherical_cosine)
    arcs = sorted(costs, key=lambda arc: (arc[1], arc[0]))
    scale = 1 << len(arcs)
    graph = nx.DiGraph()
    graph.add_nodes_from(_AIRPORTS)
    for i, (u, v) in enumerate(arcs):
        # An earlier arc dominates every later bit combined, below the physical cost scale.
        graph.add_edge(u, v, weight=scale * costs[u, v] - (scale >> (i + 1)))
    tree = nx.minimum_spanning_arborescence(graph)
    if tree.in_degree(_ROOT) != 0:
        raise ValueError("The arborescence is not rooted at ANC")
    return _tree_rows(costs, tree.edges)


def _trophic_levels(edges):
    airports = sorted({u for edge in edges for u in edge})
    indices = {u: i for i, u in enumerate(airports)}
    adjacency = [Counter() for _ in airports]
    divergence = [0] * len(airports)
    for u, v in sorted(edges):
        i, j = indices[u], indices[v]
        adjacency[i][j] += 1
        adjacency[j][i] += 1
        divergence[i] -= 1
        divergence[j] += 1

    def multiply(vector):
        return [
            fsum(weight * (vector[i] - vector[j]) for j, weight in adjacent.items())
            for i, adjacent in enumerate(adjacency)
        ]

    # Zero initialization keeps the iterates in the space with zero mean per component.
    levels = [0.0] * len(airports)
    residual = list(divergence)
    direction = list(residual)
    norm = fsum(value * value for value in residual)
    threshold = max(1.0, norm) * 1e-26
    for _ in range(4 * len(airports)):
        if norm <= threshold:
            break
        projected = multiply(direction)
        alpha = norm / fsum(a * b for a, b in zip(direction, projected, strict=True))
        levels = [x + alpha * p for x, p in zip(levels, direction, strict=True)]
        residual = [r - alpha * p for r, p in zip(residual, projected, strict=True)]
        next_norm = fsum(r * r for r in residual)
        beta = next_norm / norm
        direction = [r + beta * p for r, p in zip(residual, direction, strict=True)]
        norm = next_norm
    if norm > threshold:
        raise ValueError("Conjugate gradient did not converge for the route graph")
    return dict(zip(airports, levels, strict=True))


def _trophic_row(carrier, edges, levels):
    return {
        "carrier": carrier,
        "airports": len(levels),
        "incoherence": fsum((levels[v] - levels[u] - 1) ** 2 for u, v in edges) / len(edges),
        "level_span": float(max(levels.values()) - min(levels.values())),
    }


def _trophic_oracle(carrier, edges):
    import numpy as np
    from scipy.sparse import coo_matrix
    from scipy.sparse.linalg import lsqr

    airports = sorted({u for edge in edges for u in edge})
    indices = {u: i for i, u in enumerate(airports)}
    runs = sorted(edges)
    matrix = coo_matrix((
        np.tile([-1.0, 1.0], len(runs)),
        (np.repeat(np.arange(len(runs)), 2), [indices[u] for arc in runs for u in arc]),
    ), shape=(len(runs), len(airports))).tocsr()
    solved = lsqr(matrix, np.ones(len(runs)), atol=1e-14, btol=1e-14, iter_lim=4 * len(airports))
    if solved[1] not in (0, 1, 2, 4, 5):
        raise ValueError(f"LSQR failed to converge for carrier {carrier}")
    levels = dict(zip(airports, solved[0], strict=True))
    return _trophic_row(carrier, edges, levels)


def _groups(edges):
    outgoing = defaultdict(set)
    incoming = defaultdict(set)
    for u, v in edges:
        outgoing[u].add(v)
        incoming[v].add(u)
    return outgoing, incoming


def _nodf_scores(groups):
    pair_count = len(groups) * (len(groups) - 1) // 2
    if not pair_count:
        return 0.0
    total = fsum(
        len(a & b) / min(len(a), len(b))
        for a, b in combinations(groups.values(), 2)
        if len(a) != len(b)
    )
    return 100 * total / pair_count


def _nestedness(carrier, edges):
    outgoing, incoming = _groups(edges)
    return {
        "carrier": carrier,
        "origin_nodf": _nodf_scores(outgoing),
        "destination_nodf": _nodf_scores(incoming),
    }


def _nestedness_oracle(carrier, edges):
    import numpy as np

    origins = {u: i for i, u in enumerate(sorted({origin for origin, _ in edges}))}
    destinations = {v: j for j, v in enumerate(sorted({dest for _, dest in edges}))}
    matrix = np.zeros((len(origins), len(destinations)), dtype=np.int64)
    for u, v in edges:
        matrix[origins[u], destinations[v]] = 1

    def score(items):
        pair_count = len(items) * (len(items) - 1) // 2
        if not pair_count:
            return 0.0
        degrees = items.sum(axis=1)
        overlap = items @ items.T
        row, col = np.nonzero(degrees[:, None] > degrees[None, :])
        return float(100 * np.sum(overlap[row, col] / degrees[col]) / pair_count)

    return {"carrier": carrier, "origin_nodf": score(matrix), "destination_nodf": score(matrix.T)}


def _rewire_row(carrier, edges, valid):
    return {
        "carrier": carrier,
        "candidate_edge_pairs": len(edges) * (len(edges) - 1) // 2,
        "valid_switches": valid,
    }


def _rewires(carrier, edges):
    valid = sum(
        a != b and c != d and a != d and b != c and (a, d) not in edges and (b, c) not in edges
        for (a, c), (b, d) in combinations(edges, 2)
    )
    return _rewire_row(carrier, edges, valid)


def _rewires_oracle(carrier, edges):
    outgoing, _ = _groups(edges)
    valid = 0
    for a, b in combinations(outgoing, 2):
        available_a = outgoing[a] - outgoing[b] - {b}
        available_b = outgoing[b] - outgoing[a] - {a}
        valid += len(available_a) * len(available_b)
    return _rewire_row(carrier, edges, valid)


def reference(method, rows):
    """Calculate the result using only the Python standard library."""
    if method == "rooted_route_arborescence":
        return _minimum_arborescence(rows)
    graphs = sorted(_carrier_edges(rows).items())
    if method == "directed_trophic_incoherence":
        return [_trophic_row(carrier, edges, _trophic_levels(edges)) for carrier, edges in graphs]
    if method == "bipartite_route_nestedness":
        return [_nestedness(carrier, edges) for carrier, edges in graphs]
    if method == "directed_degree_preserving_switches":
        return [_rewires(carrier, edges) for carrier, edges in graphs]
    raise ValueError(f"Unknown route method: {method}")


def oracle(method, rows):
    """Calculate an independent result in the trusted curator environment."""
    if method == "rooted_route_arborescence":
        return _edmonds_oracle(rows)
    graphs = sorted(_carrier_edges(rows).items())
    if method == "directed_trophic_incoherence":
        return [_trophic_oracle(carrier, edges) for carrier, edges in graphs]
    if method == "bipartite_route_nestedness":
        return [_nestedness_oracle(carrier, edges) for carrier, edges in graphs]
    if method == "directed_degree_preserving_switches":
        return [_rewires_oracle(carrier, edges) for carrier, edges in graphs]
    raise ValueError(f"Unknown route method: {method}")
