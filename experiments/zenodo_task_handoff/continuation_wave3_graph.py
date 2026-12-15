"""Graph metric, topology, transport, and robustness tasks for encounter data."""

from collections import Counter, defaultdict, deque
from itertools import combinations
from math import lcm

_INPUT = "benchmark/datasets/encounters.csv"
_STRENGTH = "task_zenodo_20337_greedy_independent_representative_set"
_PAGERANK = "task_zenodo_20384_weighted_pagerank"
_CLIQUE = "task_zenodo_20465_maximal_clique_size_distribution"
_GRAPH = (
    "Read encounters.csv. Form a simple undirected graph on all names occurring as "
    "either endpoint; discard self-loops and sum encounter weights for repeated unordered pairs. "
)
_OUTPUT = " Write a JSON array with exactly the specified keys to pred_results/result.json."

CASES = {
    "four_point_graph_hyperbolicity": (
        _PAGERANK, _INPUT,
        _GRAPH + "Ignore weights and use shortest-path hop distance. For each unordered set "
        "of four distinct vertices with finite pairwise distances, form the three sums of "
        "distances for the three ways to pair its vertices. Subtract the second-largest "
        "sum from the largest. This integer equals twice the four-point hyperbolicity of "
        "the quadruple. Return two_delta and quadruples as the histogram of observed "
        "differences in ascending two_delta order." + _OUTPUT,
        "NetworkX shortest paths and NumPy Gromov products based at one vertex of each quadruple.",
    ),
    "minimum_degree_symbolic_chordal_fill": (
        _CLIQUE, _INPUT,
        _GRAPH + "Ignore weights. Repeatedly choose a vertex of minimum current degree "
        "(ties by lexicographically smallest character), add all missing edges among its "
        "current neighbors, and remove that vertex. Return step (one-based), character, "
        "remaining_neighbors (its degree just before elimination), and new_fill_edges "
        "(the number of missing neighbor-pair edges just added) in elimination order." + _OUTPUT,
        "Recompute adjacency after each elimination using original-graph paths whose internal "
        "vertices are all eliminated.",
    ),
    "weighted_flag_complex_betti_curve": (
        _CLIQUE, _INPUT,
        _GRAPH + "At each distinct observed positive edge weight t, retain all vertices and "
        "retain precisely the edges of weight at least t. Add a filled triangle for each "
        "triple joined by all three edges. Compute Betti numbers of this clique complex "
        "over GF(2): betti_0 is the dimension of H0 and betti_1 is the dimension of H1, "
        "with filled triangle boundaries identifying cycles. Return minimum_weight, betti_0, "
        "and betti_1 in descending minimum_weight order." + _OUTPUT,
        "NetworkX component counts and independent NumPy GF(2) elimination of the dense "
        "triangle boundary matrix.",
    ),
    "ollivier_ricci_encounter_edges": (
        _STRENGTH, _INPUT,
        _GRAPH + "Select the 12 highest-weight edges, ties by lexicographic order of the "
        "endpoint pair (smaller name first). On the full graph, measure shortest-path hop "
        "distances without weights. For each selected edge u-v, form one probability "
        "distribution uniform over the neighbors of u and another uniform over the neighbors "
        "of v, without additional mass at u or v. Let W be the minimum transport cost "
        "between these distributions with these hop distances as unit costs. Return source "
        "(smaller name), target, and curvature equal to 1-W, in edge selection order." + _OUTPUT,
        "SciPy HiGHS linear programming on the full bipartite transport constraints, with "
        "NetworkX hop distances.",
    ),
    "targeted_network_robustness_curve": (
        _STRENGTH, _INPUT,
        _GRAPH + "Ignore weights. Choose all deletions in descending original graph degree "
        "order (ties by lexicographically smaller name), keeping that order fixed throughout. "
        "After each deletion prefix, including the empty prefix and the full prefix, record "
        "removed (number deleted), largest_component (largest remaining connected component "
        "size, or zero for the empty graph), and components (number of remaining connected "
        "components). Return rows in ascending removed order." + _OUTPUT,
        "Forward NetworkX vertex deletions and component enumeration at each prefix.",
    ),
}
DIVERSITY = {
    "four_point_graph_hyperbolicity": "Measures graph metric tree-likeness from four-point sets.",
    "minimum_degree_symbolic_chordal_fill": "Measures sparse elimination fill across all pivots.",
    "weighted_flag_complex_betti_curve": "Quotients graph cycles by triangle boundaries.",
    "ollivier_ricci_encounter_edges": "Uses optimal transport between neighborhood distributions.",
    "targeted_network_robustness_curve": "Tracks cumulative targeted vertex-removal effects.",
}


def _parts(rows):
    adjacency = defaultdict(set)
    weights = Counter()
    for row in rows:
        u, v = sorted((row["source"], row["target"]))
        u_edges, v_edges = adjacency[u], adjacency[v]
        if u != v:
            u_edges.add(v)
            v_edges.add(u)
            weights[u, v] += int(row["weight"])
    return adjacency, weights


def _bfs(adjacency, u):
    distances = {u: 0}
    pending = deque([u])
    while pending:
        v = pending.popleft()
        for w in adjacency[v] - distances.keys():
            distances[w] = distances[v] + 1
            pending.append(w)
    return distances


def _hyperbolicity(adjacency):
    distances = {u: _bfs(adjacency, u) for u in adjacency}
    counts = Counter()
    for a, b, c, d in combinations(sorted(adjacency), 4):
        if b not in distances[a] or c not in distances[a] or d not in distances[a]:
            continue
        sums = sorted((distances[a][b] + distances[c][d], distances[a][c] + distances[b][d],
                       distances[a][d] + distances[b][c]))
        counts[sums[2] - sums[1]] += 1
    return [{"two_delta": i, "quadruples": count} for i, count in sorted(counts.items())]


def _fill_row(step, u, degree, fill):
    return {
        "step": step,
        "character": u,
        "remaining_neighbors": degree,
        "new_fill_edges": fill,
    }


def _chordal_fill(adjacency):
    result = []
    while adjacency:
        pivot = min(adjacency, key=lambda u: (len(adjacency[u]), u))
        neighbors = adjacency.pop(pivot)
        fill = 0
        for u, v in combinations(neighbors, 2):
            if v not in adjacency[u]:
                adjacency[u].add(v)
                adjacency[v].add(u)
                fill += 1
        for u in neighbors:
            adjacency[u].remove(pivot)
        result.append(_fill_row(len(result) + 1, pivot, len(neighbors), fill))
    return result


def _components(adjacency):
    pending = set(adjacency)
    count = 0
    while pending:
        reached = _bfs(adjacency, min(pending))
        pending.difference_update(reached)
        count += 1
    return count


def _betti_row(threshold, vertices, edges, components, boundary_rank):
    return {
        "minimum_weight": threshold,
        "betti_0": components,
        "betti_1": edges - vertices + components - boundary_rank,
    }


def _betti_curve(adjacency, weights):
    result = []
    for threshold in sorted(set(weights.values()), reverse=True):
        edges = sorted(edge for edge in weights if weights[edge] >= threshold)
        graph = {u: set() for u in adjacency}
        for u, v in edges:
            graph[u].add(v)
            graph[v].add(u)
        bits = {edge: 1 << i for i, edge in enumerate(edges)}
        pivots = {}
        for u, v in edges:
            for w in graph[u] & graph[v]:
                if w <= v:
                    continue
                boundary = bits[u, v] | bits[u, w] | bits[v, w]
                while boundary:
                    pivot = boundary.bit_length()
                    if pivot not in pivots:
                        pivots[pivot] = boundary
                        break
                    boundary ^= pivots[pivot]
        count = _components(graph)
        result.append(_betti_row(threshold, len(graph), len(edges), count, len(pivots)))
    return result


def _selected_edges(weights):
    return sorted(weights, key=lambda edge: (-weights[edge], edge))[:12]


def _curvature_row(u, v, cost):
    return {"source": u, "target": v, "curvature": 1.0 - cost}


def _transport_cost(costs):
    origins = len(costs)
    destinations = len(costs[0])
    mass = lcm(origins, destinations)
    sink = origins + destinations + 1
    graph = [[] for _ in range(sink + 1)]

    def add(u, v, capacity, cost):
        graph[u].append([v, capacity, cost, len(graph[v])])
        graph[v].append([u, 0, -cost, len(graph[u]) - 1])

    for i in range(origins):
        add(0, i + 1, mass // origins, 0)
        for j in range(destinations):
            add(i + 1, origins + j + 1, mass, costs[i][j])
    for j in range(destinations):
        add(origins + j + 1, sink, mass // destinations, 0)

    flow = 0
    total = 0
    while flow < mass:
        # Find a shortest residual path; reverse arcs can have negative cost.
        distance = {0: 0}
        pending = deque([0])
        queued = {0}
        parents = {}
        while pending:
            u = pending.popleft()
            queued.remove(u)
            for i, (v, capacity, cost, _) in enumerate(graph[u]):
                target = distance[u] + cost
                if capacity and (v not in distance or target < distance[v]):
                    distance[v] = target
                    parents[v] = (u, i)
                    if v not in queued:
                        pending.append(v)
                        queued.add(v)
        path = []
        v = sink
        while v:
            u, i = parents[v]
            path.append((u, i))
            v = u
        capacity = min(graph[u][i][1] for u, i in path)
        for u, i in path:
            v, _, _, inverse = graph[u][i]
            graph[u][i][1] -= capacity
            graph[v][inverse][1] += capacity
        flow += capacity
        total += capacity * distance[sink]
    return total / mass


def _curvature(adjacency, weights):
    distances = {u: _bfs(adjacency, u) for u in adjacency}
    return [
        _curvature_row(u, v, _transport_cost([
            [distances[a][b] for b in sorted(adjacency[v])] for a in sorted(adjacency[u])
        ]))
        for u, v in _selected_edges(weights)
    ]


def _removal_order(adjacency):
    return sorted(adjacency, key=lambda u: (-len(adjacency[u]), u))


def _robustness_row(removed, largest, components):
    return {"removed": removed, "largest_component": largest, "components": components}


def _robustness(adjacency):
    order = _removal_order(adjacency)
    sizes = {}
    parent = {}
    largest = 0
    result = [_robustness_row(len(order), 0, 0)]

    def find(u):
        while parent[u] != u:
            parent[u] = parent[parent[u]]
            u = parent[u]
        return u

    for i, u in enumerate(reversed(order), 1):
        parent[u] = u
        sizes[u] = 1
        for v in adjacency[u] & parent.keys():
            a, b = find(u), find(v)
            if a != b:
                if sizes[a] < sizes[b]:
                    a, b = b, a
                parent[b] = a
                sizes[a] += sizes.pop(b)
        largest = max(largest, sizes[find(u)])
        result.append(_robustness_row(len(order) - i, largest, len(sizes)))
    return result[::-1]


def reference(method, rows):
    """Run the standard-library reference."""
    adjacency, weights = _parts(rows)
    if method == "four_point_graph_hyperbolicity":
        return _hyperbolicity(adjacency)
    if method == "minimum_degree_symbolic_chordal_fill":
        return _chordal_fill(adjacency)
    if method == "weighted_flag_complex_betti_curve":
        return _betti_curve(adjacency, weights)
    if method == "ollivier_ricci_encounter_edges":
        return _curvature(adjacency, weights)
    if method == "targeted_network_robustness_curve":
        return _robustness(adjacency)
    raise ValueError(f"Unknown graph method: {method}")


def _hyperbolicity_oracle(nx, graph):
    import numpy as np

    counts = Counter()
    for component in nx.connected_components(graph):
        nodes = sorted(component)
        distances = dict(nx.shortest_path_length(graph.subgraph(nodes)))
        matrix = np.array([[distances[u][v] for v in nodes] for u in nodes])
        for root in range(len(nodes) - 3):
            triples = np.array(list(combinations(range(root + 1, len(nodes)), 3)))
            a, b, c = triples.T
            products = np.stack((
                matrix[root, a] + matrix[root, b] - matrix[a, b],
                matrix[root, a] + matrix[root, c] - matrix[a, c],
                matrix[root, b] + matrix[root, c] - matrix[b, c],
            ))
            products = np.partition(products, 1, axis=0)
            counts.update(map(int, products[1] - products[0]))
    return [{"two_delta": i, "quadruples": count} for i, count in sorted(counts.items())]


def _chordal_oracle(nx, graph):
    pending = set(graph)
    eliminated = set()
    result = []
    while pending:
        neighbors = {u: set(graph[u]) & pending for u in pending}
        for comp in nx.connected_components(graph.subgraph(eliminated)):
            boundary = {u for v in comp for u in graph[v] if u in pending}
            for u in boundary:
                neighbors[u].update(boundary - {u})
        pivot = min(pending, key=lambda u: (len(neighbors[u]), u))
        local = neighbors[pivot]
        fill = sum(v not in neighbors[u] for u, v in combinations(local, 2))
        result.append(_fill_row(len(result) + 1, pivot, len(local), fill))
        pending.remove(pivot)
        eliminated.add(pivot)
    return result


def _dense_gf2_rank_oracle(matrix):
    rank = 0
    for col in range(matrix.shape[1]):
        candidates = matrix[rank:, col].nonzero()[0]
        if len(candidates):
            pivot = rank + candidates[0]
            matrix[[rank, pivot]] = matrix[[pivot, rank]]
            rows = matrix[rank + 1:, col].nonzero()[0] + rank + 1
            matrix[rows] ^= matrix[rank]
            rank += 1
    return rank


def _betti_curve_oracle(nx, graph, weights):
    import numpy as np

    result = []
    for threshold in sorted(set(weights.values()), reverse=True):
        subgraph = nx.Graph()
        subgraph.add_nodes_from(graph)
        subgraph.add_edges_from(edge for edge, w in weights.items() if w >= threshold)
        triangles = []
        for clique in nx.enumerate_all_cliques(subgraph):
            if len(clique) > 3:
                break
            if len(clique) == 3:
                triangles.append(sorted(clique))
        edges = {tuple(sorted(e)): i for i, e in enumerate(subgraph.edges)}
        matrix = np.zeros((len(triangles), len(edges)), dtype=np.uint8)
        for i, triangle in enumerate(triangles):
            matrix[i, [edges[pair] for pair in combinations(triangle, 2)]] = 1
        result.append(_betti_row(threshold, len(graph), len(edges),
                                nx.number_connected_components(subgraph),
                                _dense_gf2_rank_oracle(matrix)))
    return result


def _curvature_oracle(nx, graph, weights):
    import numpy as np
    from scipy.optimize import linprog

    distances = dict(nx.shortest_path_length(graph))
    result = []
    for u, v in _selected_edges(weights):
        first, second = sorted(graph[u]), sorted(graph[v])
        m, n = len(first), len(second)
        conditions = np.zeros((m + n, m * n))
        for i in range(m):
            conditions[i, i*n:(i+1)*n] = 1
        for j in range(n):
            conditions[m + j, j::n] = 1
        costs = [distances[a][b] for a in first for b in second]
        solved = linprog(costs, A_eq=conditions, b_eq=[1/m]*m+[1/n]*n, method="highs")
        if not solved.success:
            raise ValueError(f"Transport optimization failed for {u}—{v}")
        result.append(_curvature_row(u, v, float(solved.fun)))
    return result


def _robustness_oracle(nx, graph, adjacency):
    result = []
    for i, u in enumerate([None, *_removal_order(adjacency)]):
        if u is not None:
            graph.remove_node(u)
        sizes = [len(c) for c in nx.connected_components(graph)]
        result.append(_robustness_row(i, max(sizes, default=0), len(sizes)))
    return result


def oracle(method, rows):
    """Run the independent curator calculation."""
    import networkx as nx

    adjacency, weights = _parts(rows)
    graph = nx.Graph()
    graph.add_nodes_from(adjacency)
    graph.add_edges_from(weights)
    if method == "four_point_graph_hyperbolicity":
        return _hyperbolicity_oracle(nx, graph)
    if method == "minimum_degree_symbolic_chordal_fill":
        return _chordal_oracle(nx, graph)
    if method == "weighted_flag_complex_betti_curve":
        return _betti_curve_oracle(nx, graph, weights)
    if method == "ollivier_ricci_encounter_edges":
        return _curvature_oracle(nx, graph, weights)
    if method == "targeted_network_robustness_curve":
        return _robustness_oracle(nx, graph, adjacency)
    raise ValueError(f"Unknown graph method: {method}")
