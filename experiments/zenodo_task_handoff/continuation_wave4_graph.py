"""Directed airline network optimization and statistical graph diagnostics."""

from collections import defaultdict, deque
from itertools import combinations
from math import atan2, cos, fsum, log2, sin, sqrt

_TRIADS = ("task_zenodo_20488_cyclic_and_feedforward_triads", "geographic.csv")
_COMPETITION = ("task_zenodo_20449_competitive_route_histogram", "network.csv")
_NYC = ("task_zenodo_20453_nyc_destination_overlap", "network.csv")
_OUTPUT = " Write a JSON array with exactly the specified keys to pred_results/result.json."


def _case(anchor, question, evidence):
    task, filename = anchor
    return (
        task,
        f"benchmark/datasets/{filename}",
        f"Read {filename}. {question}" + _OUTPUT,
        evidence,
    )


CASES = {
    "directed_modularity_agglomeration": _case(
        _TRIADS,
        "Use distinct DL directed routes, excluding self-loops. Start with singleton airport "
        "communities. For a partition let Q=sum over communities C of "
        "m_C/m - out_C*in_C/m², where m is the total number of arcs, m_C counts arcs with "
        "both endpoints in C, and out_C and in_C are total outgoing and incoming arc degrees "
        "of vertices in C, including within-community arcs. Repeatedly merge the pair of "
        "communities with largest positive Q gain. Break ties by the lexicographic pair "
        "of smallest airport codes in the communities (smaller code first). Stop when "
        "no positive gain remains. Return airport and community (its final community's "
        "smallest code) in airport-code order.",
        "NumPy directed modularity matrix aggregated by selecting positive block sums.",
    ),
    "heldout_directed_resource_allocation": _case(
        _COMPETITION,
        "Remove AS routes from training. On the non-AS routes, define w(u,v) as the count "
        "of distinct carriers connecting u to v in that direction, ignoring self-loops. "
        "The evaluation targets are distinct AS destinations absent as direct routes in "
        "training. For each origin ANC, LAX, PDX, SEA, consider as candidates every training "
        "airport except the origin itself and its existing training destinations. Score v by "
        "sum over intermediate z of w(origin,z)*w(z,v)/out_strength(z), where out_strength "
        "is total outgoing training weight. Terms with no outgoing weight are zero. "
        "Round scores to 12 decimal places before ranking by decreasing score and then "
        "increasing destination code. Let hit at rank r mean the candidate is an evaluation "
        "target. Return origin, candidates (number ranked), eligible_targets (number of "
        "targets among candidates), hits_at_10, and average_precision_at_10, in origin order. "
        "Average precision equals the sum of precision at each hit rank at most 10 divided "
        "by min(10,eligible_targets), or zero when that denominator is zero.",
        "NumPy weighted sparse-link score via two matrix products and separately indexed holdout.",
    ),
    "structural_matching_deficiency": _case(
        _TRIADS,
        "For each carrier, retain distinct directed routes excluding self-loops. Keep the "
        "largest strongly connected component of each carrier, breaking ties by "
        "lexicographically smallest sorted airport list. Build a bipartite graph containing "
        "an outbound copy and inbound copy of each retained airport; each directed route "
        "joins its origin's outbound copy and its destination's inbound copy. Find the "
        "maximum number of matched pairs with no repeated outbound or inbound endpoint. "
        "Return carrier, airports (component size), matched, and unmatched_inbound "
        "(airports minus matched), sorted by carrier.",
        "NetworkX strongly connected components and SciPy sparse maximum bipartite matching.",
    ),
    "maximum_entropy_route_walk_gap": _case(
        _NYC,
        "For carriers AA, AS and DL separately, use distinct directed routes excluding "
        "self-loops. Keep each largest strongly connected component (ties by lexicographically "
        "smallest sorted airport list). Let P move uniformly across outgoing neighbors in "
        "that component. Use its stationary distribution to compute the entropy rate "
        "uniform_bits = sum over airports u of pi[u]*log2(outdegree[u]). Let path_capacity_bits "
        "equal log2 of the spectral radius of the component adjacency matrix. Return carrier, "
        "airports, uniform_bits, path_capacity_bits and entropy_gap_bits (capacity minus "
        "uniform rate), in carrier order.",
        "SciPy dense eigenspectrum and NumPy constrained stationary-distribution solve.",
    ),
    "roundtrip_route_mds_distortion": _case(
        _NYC,
        "Use distinct directed AA routes, excluding self-loops. Keep the largest strongly "
        "connected component, breaking ties by lexicographically smallest sorted airport "
        "list. For each pair use the mean of the two directed shortest hop distances as "
        "symmetric distance D. Form B=-0.5*J*(elementwise squared D)*J with "
        "J=I-11ᵀ/n. Compute the two-dimensional classical MDS embedding by taking the two "
        "largest eigenvalues of B and scaling their orthonormal eigenvectors by the square "
        "roots of the respective eigenvalues. Return one row with airports, eigenvalue_1 "
        "and eigenvalue_2 in descending order, and stress equal to the square root of "
        "the sum over unordered distinct pairs of squared differences between original and "
        "embedded distances divided by the sum of squared original distances.",
        "SciPy directed shortest paths, symmetric eigensolver, and Euclidean distance matrix.",
    ),
}
DIVERSITY = {
    "directed_modularity_agglomeration": "Uses a directed null model to optimize communities.",
    "heldout_directed_resource_allocation": "Ranks missing routes against a held-out carrier.",
    "structural_matching_deficiency": "Measures unmatched airport roles in a directed graph.",
    "maximum_entropy_route_walk_gap": "Compares stationary entropy to route path growth capacity.",
    "roundtrip_route_mds_distortion": "Measures distortion when embedding directed geodesic data.",
}


def _edges(rows):
    carriers = defaultdict(set)
    for row in rows:
        u, v = row["origin"], row["destination"]
        if u != v:
            carriers[row["carrier"]].add((u, v))
    return carriers


def _make_adjacency(edges):
    outgoing = defaultdict(set)
    incoming = defaultdict(set)
    for u, v in edges:
        outgoing[u].add(v)
        incoming[v].add(u)
        outgoing[v]
        incoming[u]
    return outgoing, incoming


def _distances(adjacency, root):
    reached = {root: 0}
    queue = deque([root])
    while queue:
        u = queue.popleft()
        for v in adjacency[u] - reached.keys():
            reached[v] = reached[u] + 1
            queue.append(v)
    return reached


def _largest_component(edges):
    outgoing, incoming = _make_adjacency(edges)
    pending = set(outgoing)
    best = ()
    while pending:
        root = min(pending)
        component = _distances(outgoing, root).keys() & _distances(incoming, root).keys()
        ordered = tuple(sorted(component))
        if (-len(ordered), ordered) < (-len(best), best):
            best = ordered
        pending.difference_update(component)
    return {u: outgoing[u].intersection(best) for u in best}


def _communities(groups):
    return [
        {"airport": u, "community": c}
        for u, c in sorted((u, name) for name, members in groups.items() for u in members)
    ]


def _modularity(edges):
    incoming, outgoing = defaultdict(int), defaultdict(int)
    arcs = defaultdict(int)
    nodes = {u for edge in edges for u in edge}
    groups = {u: {u} for u in nodes}
    m = len(edges)
    for u, v in edges:
        incoming[v] += 1
        outgoing[u] += 1
        arcs[u, v] = 1

    def gain(u, v):
        return m * (arcs[u, v] + arcs[v, u]) - outgoing[u] * incoming[v] - outgoing[v] * incoming[u]

    while len(groups) >= 2:
        a, b = min(combinations(sorted(groups), 2), key=lambda pair: (-gain(*pair), *pair))
        if gain(a, b) <= 0:
            break
        groups[a].update(groups.pop(b))
        incoming[a] += incoming[b]
        outgoing[a] += outgoing[b]
        for c in groups.keys() - {a}:
            arcs[a, c] += arcs[b, c]
            arcs[c, a] += arcs[c, b]
    return _communities(groups)


def _training(carriers):
    weights = defaultdict(lambda: defaultdict(int))
    airports = set()
    for carrier, edges in carriers.items():
        if carrier != "AS":
            for u, v in edges:
                weights[u][v] += 1
                airports.update((u, v))
    return weights, airports


def _precision_row(origin, ranked, holdouts):
    eligible = len(set(ranked) & holdouts)
    hit_count = 0
    precision = []
    for rank, destination in enumerate(ranked[:10], 1):
        if destination in holdouts:
            hit_count += 1
            precision.append(hit_count / rank)
    return {
        "origin": origin,
        "candidates": len(ranked),
        "eligible_targets": eligible,
        "hits_at_10": hit_count,
        "average_precision_at_10": fsum(precision) / min(10, eligible) if eligible else 0.0,
    }


def _link_prediction(carriers):
    result = []
    weights, airports = _training(carriers)
    strength = {u: sum(v.values()) for u, v in weights.items()}
    for u in ("ANC", "LAX", "PDX", "SEA"):
        contributions = defaultdict(list)
        for z, first in weights.get(u, {}).items():
            for v, second in weights.get(z, {}).items():
                contributions[v].append(first * second / strength[z])
        scores = {v: round(fsum(parts), 12) for v, parts in contributions.items()}
        candidates = airports - {u} - weights.get(u, {}).keys()
        ranked = sorted(candidates, key=lambda v: (-scores.get(v, 0.0), v))
        result.append(_precision_row(u, ranked, {v for a, v in carriers["AS"] if a == u}))
    return result


def _matching_row(carrier, size, matched):
    return {
        "carrier": carrier,
        "airports": size,
        "matched": matched,
        "unmatched_inbound": size - matched,
    }


def _matching(carrier, adjacency):
    paired = {}

    def augment(u, seen):
        for v in adjacency[u] - seen:
            if v in seen:
                continue
            seen.add(v)
            if v not in paired or augment(paired[v], seen):
                paired[v] = u
                return True
        return False

    for u in sorted(adjacency):
        augment(u, set())
    return _matching_row(carrier, len(adjacency), len(paired))


def _entropy_row(carrier, size, uniform, spectral_radius):
    capacity = log2(spectral_radius)
    return {
        "carrier": carrier,
        "airports": size,
        "uniform_bits": float(uniform),
        "path_capacity_bits": capacity,
        "entropy_gap_bits": float(capacity - uniform),
    }


def _entropy(carrier, adjacency):
    _, predecessors = _make_adjacency((u, v) for u in adjacency for v in adjacency[u])
    n = len(adjacency)
    degrees = {u: len(adjacency[u]) for u in adjacency}
    mass = dict.fromkeys(adjacency, 1 / n)
    vector = dict.fromkeys(adjacency, 1.0)
    stationary = None
    spectral_radius = None
    for _ in range(20000):
        advanced = {
            u: (mass[u] + fsum(mass[v] / degrees[v] for v in predecessors[u])) / 2 for u in mass
        }
        if fsum(abs(mass[u] - advanced[u]) for u in mass) < 1e-13:
            stationary = fsum(advanced[u] * log2(degrees[u]) for u in mass)
            break
        mass = advanced
    for _ in range(20000):
        advanced = {u: vector[u] + fsum(vector[v] for v in adjacency[u]) for u in vector}
        norm = max(advanced.values())
        candidate = {u: advanced[u] / norm for u in vector}
        if max(abs(vector[u] - candidate[u]) for u in vector) < 1e-13:
            spectral_radius = norm - 1
            break
        vector = candidate
    if stationary is None or spectral_radius is None:
        raise ValueError("Route walk iteration failed to converge")
    return _entropy_row(carrier, n, stationary, spectral_radius)


def _mds_eigensystem(matrix):
    n = len(matrix)
    vectors = [[float(i == j) for j in range(n)] for i in range(n)]
    for _ in range(40):
        largest = 0.0
        for p in range(n):
            for q in range(p + 1, n):
                off = matrix[p][q]
                largest = max(largest, abs(off))
                if abs(off) <= 1e-11:
                    continue
                theta = atan2(2 * off, matrix[q][q] - matrix[p][p]) / 2
                c, s = cos(theta), sin(theta)
                a, b = matrix[p][p], matrix[q][q]
                matrix[p][p] = c * c * a - 2 * s * c * off + s * s * b
                matrix[q][q] = s * s * a + 2 * s * c * off + c * c * b
                matrix[p][q] = matrix[q][p] = 0.0
                for i in range(n):
                    if i != p and i != q:
                        a, b = matrix[i][p], matrix[i][q]
                        matrix[i][p] = matrix[p][i] = c * a - s * b
                        matrix[i][q] = matrix[q][i] = s * a + c * b
                    a, b = vectors[i][p], vectors[i][q]
                    vectors[i][p], vectors[i][q] = c * a - s * b, s * a + c * b
        if largest < 1e-10:
            return [matrix[i][i] for i in range(n)], vectors
    raise ValueError("Classical MDS eigensolver did not converge")


def _mds(adjacency):
    nodes = list(adjacency)
    n = len(nodes)
    directed = {u: _distances(adjacency, u) for u in nodes}
    d = [[(directed[u][v] + directed[v][u]) / 2 for v in nodes] for u in nodes]
    squares = [[x * x for x in row] for row in d]
    means = [fsum(row) / n for row in squares]
    grand = fsum(means) / n
    centered = [
        [-0.5 * (squares[i][j] - means[i] - means[j] + grand) for j in range(n)] for i in range(n)
    ]
    values, vectors = _mds_eigensystem(centered)
    top = sorted(range(n), key=values.__getitem__, reverse=True)[:2]
    positions = [[vectors[u][i] * sqrt(values[i]) for i in top] for u in range(n)]
    pairs = list(combinations(range(n), 2))
    error = fsum(
        (
            d[u][v]
            - sqrt(fsum((a - b) ** 2 for a, b in zip(positions[u], positions[v], strict=True)))
        )
        ** 2
        for u, v in pairs
    )
    scale = fsum(squares[u][v] for u, v in pairs)
    return {
        "airports": n,
        "eigenvalue_1": values[top[0]],
        "eigenvalue_2": values[top[1]],
        "stress": sqrt(error / scale),
    }


def reference(method, rows):
    """Run the Python-standard-library calculations."""
    carriers = _edges(rows)
    if method == "directed_modularity_agglomeration":
        return _modularity(carriers["DL"])
    if method == "heldout_directed_resource_allocation":
        return _link_prediction(carriers)
    if method == "structural_matching_deficiency":
        return [_matching(c, _largest_component(e)) for c, e in sorted(carriers.items())]
    if method == "maximum_entropy_route_walk_gap":
        return [_entropy(c, _largest_component(carriers[c])) for c in ("AA", "AS", "DL")]
    if method == "roundtrip_route_mds_distortion":
        return [_mds(_largest_component(carriers["AA"]))]
    raise ValueError(f"Unknown method: {method}")


def _modularity_oracle(edges):
    import numpy as np

    nodes = sorted({n for edge in edges for n in edge})
    index = {u: i for i, u in enumerate(nodes)}
    adjacency = np.zeros((len(nodes), len(nodes)), dtype=np.int64)
    for u, v in edges:
        adjacency[index[u], index[v]] = 1
    residual = len(edges) * adjacency - np.outer(adjacency.sum(axis=1), adjacency.sum(axis=0))
    gains = residual + residual.T
    groups = {u: {u} for u in nodes}
    while len(nodes) >= 2:
        upper = np.triu(gains, 1)
        a, b = np.unravel_index(np.argmax(upper), upper.shape)
        if upper[a, b] <= 0:
            break
        groups[nodes[a]].update(groups.pop(nodes[b]))
        gains[a, :] += gains[b, :]
        gains[:, a] += gains[:, b]
        gains = np.delete(np.delete(gains, b, axis=0), b, axis=1)
        nodes.pop(b)
    return _communities(groups)


def _link_oracle(carriers):
    import numpy as np

    weights, airports = _training(carriers)
    nodes = sorted(airports)
    index = {u: i for i, u in enumerate(nodes)}
    matrix = np.zeros((len(nodes), len(nodes)))
    for u, targets in weights.items():
        for v, w in targets.items():
            matrix[index[u], index[v]] = w
    degree = matrix.sum(axis=1)
    normalized = np.divide(
        matrix, degree[:, None], where=degree[:, None] != 0, out=np.zeros_like(matrix)
    )
    result = []
    for u in ("ANC", "LAX", "PDX", "SEA"):
        scores = np.around(matrix[index[u]] @ normalized, 12)
        ranked = np.lexsort((np.arange(len(nodes)), -scores))
        selected = [nodes[i] for i in ranked if nodes[i] != u and matrix[index[u], i] == 0]
        result.append(_precision_row(u, selected, {v for a, v in carriers["AS"] if a == u}))
    return result


def _component_matrix_oracle(nx, edges):
    graph = nx.DiGraph(sorted(edges))
    group = min(map(sorted, nx.strongly_connected_components(graph)), key=lambda c: (-len(c), c))
    return nx.to_numpy_array(graph.subgraph(group), nodelist=group, dtype=float)


def _matching_oracle(nx, carriers):
    from scipy.sparse import csr_matrix
    from scipy.sparse.csgraph import maximum_bipartite_matching

    result = []
    for carrier, edges in sorted(carriers.items()):
        matrix = _component_matrix_oracle(nx, edges)
        matched = maximum_bipartite_matching(csr_matrix(matrix))
        result.append(_matching_row(carrier, len(matrix), int((matched >= 0).sum())))
    return result


def _entropy_oracle(nx, carriers):
    import numpy as np
    from scipy.linalg import eigvals

    result = []
    for carrier in ("AA", "AS", "DL"):
        adjacency = _component_matrix_oracle(nx, carriers[carrier])
        degrees = adjacency.sum(axis=1)
        transition = adjacency / degrees[:, None]
        system = transition.T - np.eye(len(degrees))
        system[-1, :] = 1
        rhs = np.zeros(len(degrees))
        rhs[-1] = 1
        stationary = np.linalg.solve(system, rhs)
        result.append(
            _entropy_row(
                carrier, len(degrees), stationary @ np.log2(degrees), max(abs(eigvals(adjacency)))
            )
        )
    return result


def _mds_oracle(nx, edges):
    import numpy as np
    from scipy.linalg import eigh
    from scipy.sparse.csgraph import shortest_path
    from scipy.spatial.distance import pdist, squareform

    adjacency = _component_matrix_oracle(nx, edges)
    n = len(adjacency)
    directed = shortest_path(adjacency, directed=True, unweighted=True)
    distances = (directed + directed.T) / 2
    center = np.eye(n) - np.ones((n, n)) / n
    values, vectors = eigh(-0.5 * center @ distances**2 @ center, subset_by_index=(n - 2, n - 1))
    positions = vectors * np.sqrt(values)
    original = squareform(distances)
    stress = np.linalg.norm(original - pdist(positions)) / np.linalg.norm(original)
    return {
        "airports": n,
        "eigenvalue_1": float(values[1]),
        "eigenvalue_2": float(values[0]),
        "stress": float(stress),
    }


def oracle(method, rows):
    """Use independent curator algorithms."""
    import networkx as nx

    carriers = _edges(rows)
    if method == "directed_modularity_agglomeration":
        return _modularity_oracle(carriers["DL"])
    if method == "heldout_directed_resource_allocation":
        return _link_oracle(carriers)
    if method == "structural_matching_deficiency":
        return _matching_oracle(nx, carriers)
    if method == "maximum_entropy_route_walk_gap":
        return _entropy_oracle(nx, carriers)
    if method == "roundtrip_route_mds_distortion":
        return [_mds_oracle(nx, carriers["AA"])]
    raise ValueError(f"Unknown method: {method}")
