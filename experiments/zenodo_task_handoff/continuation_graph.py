"""Curator calculations and independent checks for the archived encounter graph."""

from collections import Counter, defaultdict, deque
from fractions import Fraction
from itertools import combinations, count, pairwise

_INPUT = "benchmark/datasets/encounters.csv"
_CHORD = "task_zenodo_20384_weighted_pagerank"
_ENCOUNTERS = "task_zenodo_20337_greedy_independent_representative_set"
_CLIQUES = "task_zenodo_20465_maximal_clique_size_distribution"

_SIMPLE = (
    "Read encounters.csv as a simple undirected graph on all distinct source and target names. "
    "Ignore weight, discard self-loops, and merge repeated unordered endpoint pairs. "
)
_OUTPUT = " Write a JSON array with exactly the specified keys to pred_results/result.json."

CASES = {
    "k_truss_profile": (
        _CHORD,
        _INPUT,
        _SIMPLE
        + "For each integer k starting at 3, repeatedly remove edges belonging to fewer than "
        "k-2 triangles among the remaining edges until no further edge can be removed. "
        "For each nonempty result, return k, edges (number of remaining edges), and vertices "
        "(number of their distinct endpoints) in increasing k order. "
        "Stop at the first empty result."
        + _OUTPUT,
        "NetworkX k_truss on the original simple graph for each k.",
    ),
    "dsatur_coloring": (
        _CHORD,
        _INPUT,
        _SIMPLE
        + "Color the graph by DSATUR. Select the uncolored vertex with the most distinct "
        "colors among its colored neighbors, breaking ties by higher original graph degree "
        "and then lexicographically smaller character name. Assign the smallest nonnegative "
        "integer absent among those neighbor colors. Return character and color in "
        "lexicographically increasing character order."
        + _OUTPUT,
        "NetworkX saturation_largest_first on a graph with lexicographically inserted nodes.",
    ),
    "burt_constraint": (
        _CHORD,
        _INPUT,
        "Read encounters.csv as an undirected weighted graph on all distinct source and "
        "target names. Discard self-loops and sum the positive integer weights of repeated "
        "unordered endpoint pairs. Define p(u,v) as the u-v edge weight divided by the total "
        "edge weight incident to u, or zero when the edge is absent. For each character u, "
        "compute Burt's constraint as the sum over direct neighbors v of "
        "[p(u,v) + sum over direct neighbors q of u of p(u,q)*p(q,v)] squared. "
        "An empty sum is zero. Return character and constraint as a JSON number in "
        "lexicographically increasing character order."
        + _OUTPUT,
        "NetworkX weighted constraint, treating isolated vertices as zero by the task's rule.",
    ),
    "equitable_partition": (
        _CHORD,
        _INPUT,
        _SIMPLE
        + "Start with a single class of all vertices. In each refinement round split each "
        "current class so that two of its members remain together exactly when their counts "
        "of neighbors in every current class agree. Iterate to stability. Return character "
        "and class_representative (lexicographically smallest name in its final class) "
        "in lexicographically increasing character order."
        + _OUTPUT,
        "Sequential fixed-point partition splitting by counts into one splitter at a time.",
    ),
    "minimum_cycle_basis_lengths": (
        _ENCOUNTERS,
        _INPUT,
        _SIMPLE
        + "Find the length histogram of a minimum cycle basis. Cycles are simple and their "
        "edge indicator vectors use GF(2), with vector addition given by symmetric difference. "
        "The chosen cycles must form a basis spanning the entire cycle space and minimize "
        "the sum of their lengths, where length is the number of edges. Return length and "
        "cycles (number of chosen basis cycles of that length) for observed lengths only, "
        "in increasing length order."
        + _OUTPUT,
        "NetworkX minimum_cycle_basis uses minimum cycles orthogonal to a support vector.",
    ),
    "spanning_tree_counts": (
        _CLIQUES,
        _INPUT,
        _SIMPLE
        + "Count distinct spanning trees of each connected component exactly. A singleton "
        "has one spanning tree. Return component_representative (lexicographically smallest "
        "name in the component), vertices (component size), and spanning_trees (the count "
        "as a base-10 string without leading zeroes). Sort by component_representative."
        + _OUTPUT,
        "NetworkX connected components and Laplacian with exact rational Gaussian elimination.",
    ),
    "pairwise_edge_connectivity": (
        _CLIQUES,
        _INPUT,
        _SIMPLE
        + "For each unordered pair of distinct vertices, find the minimum number of edges "
        "whose removal disconnects the pair. Assign zero if they are already disconnected. "
        "Return a histogram with edge_connectivity and pairs (the number of pairs at that "
        "value) for observed values only, in increasing edge_connectivity order."
        + _OUTPUT,
        "NetworkX Gomory-Hu tree; the minimum edge weight along its tree path gives each cut.",
    ),
}


def _weighted_adjacency(rows):
    neighbors = defaultdict(dict)
    for row in rows:
        u, v = row["source"], row["target"]
        u_edges, v_edges = neighbors[u], neighbors[v]
        if u != v:
            summed_weight = u_edges.get(v, 0) + int(row["weight"])
            u_edges[v] = v_edges[u] = summed_weight
    return neighbors


def _simple_adjacency(rows):
    neighbors = defaultdict(set)
    for row in rows:
        u, v = row["source"], row["target"]
        u_edges, v_edges = neighbors[u], neighbors[v]
        if u != v:
            u_edges.add(v)
            v_edges.add(u)
    return neighbors


def _components(neighbors):
    unseen = set(neighbors)
    while unseen:
        root = min(unseen)
        component = {root}
        frontier = [root]
        while frontier:
            vertex = frontier.pop()
            additions = neighbors[vertex] - component
            frontier.extend(additions)
            component.update(additions)
        unseen.difference_update(component)
        yield sorted(component)


def _truss_profile(neighbors):
    edges = {(u, v) for u in neighbors for v in neighbors[u] if u < v}
    result = []
    for k in count(3):
        while edges:
            unsupported = {
                (u, v) for u, v in edges if len(neighbors[u] & neighbors[v]) < k - 2
            }
            if not unsupported:
                break
            for u, v in unsupported:
                neighbors[u].remove(v)
                neighbors[v].remove(u)
            edges.difference_update(unsupported)
        if not edges:
            return result
        result.append({
            "k": k,
            "edges": len(edges),
            "vertices": sum(bool(adjacent) for adjacent in neighbors.values()),
        })


def _dsatur(neighbors):
    saturation = {u: set() for u in neighbors}
    uncolored = set(neighbors)
    colors = {}
    while uncolored:
        u = min(uncolored, key=lambda v: (-len(saturation[v]), -len(neighbors[v]), v))
        color = next(candidate for candidate in count() if candidate not in saturation[u])
        colors[u] = color
        uncolored.remove(u)
        for v in neighbors[u] & uncolored:
            saturation[v].add(color)
    return _per_character(colors, "color")


def _burt_constraint(weighted):
    proportions = {}
    for u, ties in weighted.items():
        strength = sum(ties.values())
        proportions[u] = {v: Fraction(w, strength) for v, w in ties.items()}
    values = {}
    for u, ties in proportions.items():
        indirect = defaultdict(Fraction)
        for intermediary, first in ties.items():
            for v, second in proportions[intermediary].items():
                indirect[v] += first * second
        values[u] = float(sum((p + indirect[v]) ** 2 for v, p in ties.items()))
    return _per_character(values, "constraint")


def _per_character(values, field):
    return [{"character": u, field: values[u]} for u in sorted(values)]


def _equitable(neighbors):
    labels = dict.fromkeys(neighbors, 0)
    while labels:
        groups = defaultdict(list)
        for u in sorted(neighbors):
            counts = Counter(labels[v] for v in neighbors[u])
            signature = labels[u], tuple(sorted(counts.items()))
            groups[signature].append(u)
        if len(groups) == len(set(labels.values())):
            return _partition_rows(groups.values())
        labels = {u: i for i, group in enumerate(groups.values()) for u in group}
    return []


def _partition_rows(groups):
    representatives = {u: min(group) for group in groups for u in group}
    return _per_character(representatives, "class_representative")


def _cycles_of_length(neighbors, length, bits):
    def extend(origin, last, path, seen, mask):
        if len(path) == length:
            if origin in neighbors[last] and path[1] < last:
                yield mask | bits[last, origin]
            return
        for following in neighbors[last] - seen:
            if following > origin:
                yield from extend(
                    origin, following, (*path, following), seen | {following},
                    mask | bits[last, following],
                )

    for origin in sorted(neighbors):
        yield from extend(origin, origin, (origin,), {origin}, 0)


def _minimum_cycle_basis(neighbors):
    edges = [(u, v) for u in sorted(neighbors) for v in sorted(neighbors[u]) if u < v]
    rank = len(edges) - len(neighbors) + sum(1 for _ in _components(neighbors))
    bits = {}
    for i, (u, v) in enumerate(edges):
        bits[u, v] = bits[v, u] = 1 << i
    basis = {}
    lengths = Counter()
    for length in range(3, len(neighbors) + 1):
        if len(basis) == rank:
            break
        # Greedy choice by length minimizes total basis weight in a vector matroid.
        for mask in _cycles_of_length(neighbors, length, bits):
            while mask:
                pivot = mask.bit_length() - 1
                if pivot not in basis:
                    basis[pivot] = mask
                    lengths[length] += 1
                    break
                mask ^= basis[pivot]
            if len(basis) == rank:
                break
    if len(basis) != rank:
        raise ValueError("The selected cycles did not span the cycle space")
    return _histogram(lengths, "length", "cycles")


def _histogram(counts, value_field, count_field):
    return [{value_field: value, count_field: counts[value]} for value in sorted(counts)]


def _bareiss(matrix):
    if not matrix:
        return 1
    divisor = 1
    for step in range(len(matrix) - 1):
        pivot = matrix[step][step]
        for row in range(step + 1, len(matrix)):
            for col in range(step + 1, len(matrix)):
                numerator = pivot * matrix[row][col] - matrix[row][step] * matrix[step][col]
                matrix[row][col] = numerator // divisor
            matrix[row][step] = 0
        divisor = pivot
    return matrix[-1][-1]


def _spanning_trees(neighbors):
    result = []
    for component in _components(neighbors):
        minor = [
            [len(neighbors[u]) if u == v else -int(v in neighbors[u]) for v in component[1:]]
            for u in component[1:]
        ]
        # Reduced Laplacians of connected components are positive definite.
        result.append(_tree_count_row(component, _bareiss(minor)))
    return result


def _tree_count_row(component, trees):
    return {
        "component_representative": component[0],
        "vertices": len(component),
        "spanning_trees": str(trees),
    }


def _pair_flow(neighbors, source, target):
    residual = {u: dict.fromkeys(adjacent, 1) for u, adjacent in neighbors.items()}
    bound = min(len(neighbors[source]), len(neighbors[target]))
    flow = 0
    while flow < bound:
        parents = {source: None}
        frontier = deque([source])
        while frontier and target not in parents:
            u = frontier.popleft()
            for v, capacity in residual[u].items():
                if capacity and v not in parents:
                    parents[v] = u
                    frontier.append(v)
        if target not in parents:
            break
        # Every augmenting path may send at least one unit of integral flow.
        v = target
        while v != source:
            u = parents[v]
            residual[u][v] -= 1
            residual[v][u] += 1
            v = u
        flow += 1
    return flow


def _edge_connectivity(neighbors):
    histogram = Counter(
        _pair_flow(neighbors, u, v) for u, v in combinations(sorted(neighbors), 2)
    )
    return _histogram(histogram, "edge_connectivity", "pairs")


_REFERENCES = {
    "k_truss_profile": _truss_profile,
    "dsatur_coloring": _dsatur,
    "equitable_partition": _equitable,
    "minimum_cycle_basis_lengths": _minimum_cycle_basis,
    "spanning_tree_counts": _spanning_trees,
    "pairwise_edge_connectivity": _edge_connectivity,
}


def reference(method, rows):
    """Calculate the result using only the Python standard library."""
    if method == "burt_constraint":
        return _burt_constraint(_weighted_adjacency(rows))
    return _REFERENCES[method](_simple_adjacency(rows))


def _oracle_graph(nx, rows, *, weighted):
    material = list(rows)
    graph = nx.Graph()
    graph.add_nodes_from(sorted({row[key] for row in material for key in ("source", "target")}))
    for row in material:
        u, v = row["source"], row["target"]
        if u != v:
            if weighted:
                previous = graph.get_edge_data(u, v, default={"weight": 0})
                graph.add_edge(u, v, weight=previous["weight"] + int(row["weight"]))
            else:
                graph.add_edge(u, v, capacity=1)
    return graph


def _splitter_partition(graph):
    groups = [set(graph)] if graph else []
    splitters = deque(groups)
    while splitters:
        counts = Counter(v for u in splitters.popleft() for v in graph[u])
        refined = []
        for group in groups:
            parts = defaultdict(set)
            for u in group:
                parts[counts[u]].add(u)
            refined.extend(parts.values())
            if len(parts) > 1:
                splitters.extend(parts.values())
        groups = refined
    return _partition_rows(groups)


def _rational_determinant(minor):
    matrix = [[Fraction(int(value)) for value in row] for row in minor]
    determinant = Fraction(1)
    for column in range(len(matrix)):
        pivot = matrix[column][column]
        determinant *= pivot
        for row in range(column + 1, len(matrix)):
            multiplier = matrix[row][column] / pivot
            for j in range(column + 1, len(matrix)):
                matrix[row][j] -= multiplier * matrix[column][j]
    if determinant.denominator != 1:
        raise ValueError("A spanning-tree count must be integral")
    return determinant.numerator


def _cut_tree_profile(nx, graph):
    histogram = Counter()
    connected_pairs = 0
    for component in nx.connected_components(graph):
        connected_pairs += len(component) * (len(component) - 1) // 2
        if len(component) < 2:
            continue
        cuts = nx.gomory_hu_tree(graph.subgraph(component))
        for u, v in combinations(cuts, 2):
            path = nx.shortest_path(cuts, u, v)
            histogram[min(cuts[a][b]["weight"] for a, b in pairwise(path))] += 1
    disconnected = len(graph) * (len(graph) - 1) // 2 - connected_pairs
    if disconnected:
        histogram[0] = disconnected
    return _histogram(histogram, "edge_connectivity", "pairs")


def oracle(method, rows):
    """Independently check the reference using curator-only libraries where useful."""
    import networkx as nx

    graph = _oracle_graph(nx, rows, weighted=method == "burt_constraint")
    if method == "burt_constraint":
        values = nx.constraint(graph, weight="weight")
        constraints = {u: float(values[u]) if graph[u] else 0.0 for u in graph}
        return _per_character(constraints, "constraint")
    if method == "k_truss_profile":
        result = []
        for k in count(3):
            subgraph = nx.k_truss(graph, k)
            if not subgraph.number_of_edges():
                return result
            result.append({"k": k, "edges": subgraph.number_of_edges(), "vertices": len(subgraph)})
    if method == "dsatur_coloring":
        return _per_character(nx.greedy_color(graph, strategy="saturation_largest_first"), "color")
    if method == "equitable_partition":
        return _splitter_partition(graph)
    if method == "minimum_cycle_basis_lengths":
        lengths = Counter(map(len, nx.minimum_cycle_basis(graph)))
        return _histogram(lengths, "length", "cycles")
    if method == "spanning_tree_counts":
        result = []
        for component in sorted(map(sorted, nx.connected_components(graph))):
            laplacian = nx.laplacian_matrix(graph, nodelist=component).toarray()
            result.append(_tree_count_row(component, _rational_determinant(laplacian[1:, 1:])))
        return result
    if method == "pairwise_edge_connectivity":
        return _cut_tree_profile(nx, graph)
    raise ValueError(f"Unknown graph method: {method}")
