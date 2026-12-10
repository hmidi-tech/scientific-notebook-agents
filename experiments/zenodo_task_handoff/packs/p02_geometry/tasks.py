"""Computational geometry, topology, depth and information structure on iris."""
from math import cos, dist, fsum, hypot, log, pi, radians, sin, sqrt

SL, SW, PL, PW = "sepal_length", "sepal_width", "petal_length", "petal_width"
FEATURES = [SL, SW, PL, PW]
SPECIES = ["setosa", "versicolor", "virginica"]
UNITS = ("All four feature values have one decimal; convert each to an integer number of tenths "
         "(round 10*value) and decide every equality or comparison exactly with these integers. ")
CASES = {}


def case(name, question, why):
    CASES[name] = {"data": "iris", "question": question, "why": why}


case("convex_layer_onion_peeling",
     UNITS + "Take the distinct points (sepal_length, sepal_width) in centimetres. Perform convex layer "
     "(onion) peeling: at each step compute the convex hull of the remaining distinct points and remove "
     "every remaining point lying on the hull boundary (corners and points interior to hull edges), "
     "until no point remains. Return one row per layer in peeling order with keys layer (integer, "
     "starting at 1), distinct_points (integer, removed in this layer), observations (integer, rows of "
     "the data located at those points) and hull_area (number, area in cm^2 of that layer's hull; 0 if "
     "degenerate).",
     "Convex layers give a nested geometric ordering of a planar point cloud.")
case("gabriel_proximity_graph",
     UNITS + "Take the distinct points (petal_length, petal_width). Build the Gabriel graph: distinct points "
     "p and q are adjacent when no other distinct point r lies in the closed disk having segment pq as "
     "diameter (that is, adjacent iff (p-r).(q-r) > 0 for every other r). Return one row with keys vertices "
     "(integer), edges (integer), total_length (number, sum of Euclidean edge lengths in cm), max_degree "
     "(integer) and leaves (integer, vertices of degree 1).",
     "The Gabriel graph is an empty-disk proximity structure.")
case("relative_neighborhood_graph",
     UNITS + "Take the distinct points (sepal_length, petal_length). Build Toussaint's relative neighborhood "
     "graph: distinct points p and q are adjacent unless some third point r satisfies both d(p,r) < d(p,q) "
     "and d(q,r) < d(p,q) strictly (Euclidean distance). Return one row with keys vertices (integer), edges "
     "(integer), total_length (number, cm), triangles (integer, number of 3-cliques) and mean_degree (number).",
     "The relative neighborhood graph uses an empty-lune criterion.")
case("tukey_halfspace_depth_median",
     UNITS + "Use the 150 points (sepal_length, sepal_width), duplicates counted. The Tukey halfspace depth of "
     "an observation p is the minimum, over all closed halfplanes whose boundary line passes through p, of "
     "the number of observations in the halfplane (p itself included). Compute it exactly (not by sampling "
     "directions) for all observations. Return one row with keys max_depth (integer), deepest_observations "
     "(integer, rows attaining it), deepest_mean_sepal_length and deepest_mean_sepal_width (numbers, cm, "
     "means over those rows), depth_one_observations (integer) and mean_depth (number).",
     "Halfspace depth is an affine-invariant center-outward ordering.")
case("liu_simplicial_depth_of_species_centroids",
     UNITS + "Use the (sepal_length, sepal_width) plane. For each species compute its centroid (mean of its 50 "
     "points) exactly (rational arithmetic). Its Liu simplicial depth with respect to the 150 observations "
     "is the fraction of all C(150,3) unordered triples of rows whose closed convex hull (a triangle, or a "
     "segment or point if degenerate) contains the centroid. Return rows in the order setosa, versicolor, "
     "virginica with keys species (string), containing_triples (integer) and depth (number).",
     "Simplicial depth measures centrality by random-simplex coverage.")
case("spatial_depth_deepest_flower",
     "Use the four features (cm) as points in R^4. For each species separately, the spatial (L1) depth of an "
     "observation x of that species is 1 - || (1/n) * sum_i s(x - x_i) ||, where the sum runs over all n rows of "
     "the species, s(v)=v/||v|| and s(0)=0. Return rows in the order setosa, versicolor, virginica with keys "
     "species (string), deepest_row (integer, 0-based data row index in the full dataset of the maximal-depth "
     "observation; among depths equal within 1e-12 take the smallest index), max_depth (number), min_depth "
     "(number) and mean_depth (number).",
     "Spatial depth is based on the average unit direction to the data.")
case("weiszfeld_spatial_median",
     "For each species, compute the spatial (geometric, L1) median in R^4 of its 50 observations over the four "
     "features (cm): the point minimizing the sum of Euclidean distances, iterated (for example by Weiszfeld "
     "steps from the mean) to full convergence (coordinate changes below 1e-13). Return rows in the order "
     "setosa, versicolor, virginica with keys species (string), sepal_length, sepal_width, petal_length, "
     "petal_width (numbers, median coordinates) and total_distance (number, minimized sum).",
     "The geometric median is a robust multivariate location with 50% breakdown.")
case("smallest_enclosing_circle",
     UNITS + "For each species, find the smallest-radius circle enclosing all its points (petal_length, "
     "petal_width). Return rows in the order setosa, versicolor, virginica with keys species (string), "
     "center_petal_length, center_petal_width, radius (numbers, cm) and boundary_observations (integer, rows "
     "of the species lying exactly on the circle, duplicates counted).",
     "The minimum enclosing circle is the Chebyshev center problem for points.")
case("minimum_area_bounding_rectangle",
     UNITS + "For each species, find the minimum-area rectangle of arbitrary orientation enclosing its points "
     "(sepal_length, sepal_width). Return rows in the order setosa, versicolor, virginica with keys species "
     "(string), area (number, cm^2), long_side and short_side (numbers, cm; if several orientations attain "
     "the minimum area, use the one with the smallest long side) and hull_vertices (integer, number of strict "
     "convex hull corners).",
     "Rotating-calipers rectangles give an orientation-free extent of a point set.")
case("vietoris_rips_zeroth_persistence_entropy",
     UNITS + "Take the distinct points in R^4 formed by the four features (cm). Compute 0-dimensional persistent "
     "homology of the Vietoris-Rips filtration with filtration value equal to the pairwise Euclidean distance: "
     "all components are born at 0 and one dies at each merge. Discard the single infinite bar. Return one row "
     "with keys finite_bars (integer), total_persistence (number, sum of bar lengths), longest_bar, "
     "second_longest_bar (numbers) and persistent_entropy (number, -sum p_i ln p_i with p_i = length_i / total).",
     "Persistent entropy summarizes the barcode of connected components.")
case("superlevel_density_peak_persistence",
     UNITS + "Build a 2D histogram of (sepal_length, sepal_width) with square bins of width 3 tenths: bin indices "
     "i = floor((L-43)/3), j = floor((W-20)/3), L and W in tenths. Consider only nonempty bins, two bins being "
     "adjacent if they share an edge or a corner. Compute 0-dimensional superlevel-set persistence of the counts: "
     "lower the threshold from the maximum; a component is born at its highest count; when components merge, the "
     "one with the lower birth dies at the current count (elder rule). A component that never merges dies at 0. "
     "Persistence is birth minus death. Return rows for all features of positive persistence, sorted by "
     "persistence descending, then birth descending, with keys birth, death, persistence (integers).",
     "Topological persistence separates prominent density modes from noise.")
case("mapper_graph_of_flower_shape",
     UNITS + "Build a Mapper graph. Filter = petal_length in tenths, with range [lo, hi] over all rows. Cover it "
     "with 8 closed intervals: with w=(hi-lo)/8, interval k (k=0..7) is [lo+k*w - 0.25*w, lo+(k+1)*w + 0.25*w]. "
     "Within each interval, cluster the rows falling in it as connected components of the graph linking rows "
     "whose Euclidean distance over all four features is at most 0.5 cm (inclusive). Each cluster is a node "
     "(singletons included); two nodes are joined if they share at least one row. Return one row with keys "
     "nodes, edges, connected_components, cycle_rank (edges - nodes + components) and largest_node_size "
     "(all integers).",
     "Mapper summarizes the topology of data through an overlapping filter cover.")
case("kozachenko_leonenko_differential_entropy",
     UNITS + "Take the n distinct points in R^4 formed by the four features (cm). Compute the Kozachenko-Leonenko "
     "differential entropy estimate with k=3 in nats: H = psi(n) - psi(k) + ln(V4) + (4/n) * sum_i ln r_i, where "
     "r_i is the Euclidean distance from point i to its 3rd nearest other point, V4 = pi^2/2 is the unit-ball "
     "volume and psi is the digamma function. Return one row with keys points (integer), entropy_nats (number) "
     "and mean_log_radius (number).",
     "Nearest-neighbor distances estimate differential entropy without binning.")
case("kraskov_mutual_information",
     UNITS + "Estimate the mutual information between petal_length and petal_width over all 150 rows with the "
     "Kraskov-Stogbauer-Grassberger estimator 1, k=5, no jitter. For each row i let e_i be the distance to its "
     "5th nearest other row in the max (Chebyshev) norm; n_x(i) is the number of other rows with |x_j-x_i| < e_i "
     "strictly, and n_y(i) likewise. I = psi(k) + psi(n) - mean_i[psi(n_x+1) + psi(n_y+1)] in nats (psi = "
     "digamma). Return one row with keys mutual_information_nats (number), mean_n_x and mean_n_y (numbers) and "
     "zero_radius_rows (integer, rows with e_i=0).",
     "KSG is an adaptive neighbor-based estimator of dependence.")
case("grassberger_procaccia_correlation_dimension",
     UNITS + "Use all 150 rows in R^4 (four features). For radii r = 0.3, 0.4, 0.6, 0.8, 1.2 cm compute the "
     "correlation sum C(r) = fraction of the C(150,2) unordered row pairs with Euclidean distance <= r. Fit "
     "ordinary least squares ln C(r) = a + D ln r over these five radii. Return one row per radius in "
     "increasing order with keys radius (number), pairs (integer), correlation_sum (number) and "
     "correlation_dimension (number, the fitted D, repeated on each row).",
     "Correlation sums estimate the fractal dimension of a point cloud.")
case("ripley_k_border_corrected",
     UNITS + "Treat the 150 points (sepal_length, sepal_width), duplicates kept, as a point pattern in their "
     "axis-aligned bounding rectangle of area A. With the border (minus-sampling) correction, for r = 0.2, 0.3, "
     "0.5 cm let the eligible points be those whose distance to the rectangle boundary is >= r; K(r) = (A/n) * "
     "(number of ordered pairs (i,j), j != i, i eligible, distance <= r) / (number of eligible points), n=150. "
     "L(r)=sqrt(K(r)/pi). Return rows in increasing r with keys radius (number), eligible_points (integer), "
     "neighbor_pairs (integer), k_value and l_minus_r (numbers).",
     "Ripley's K diagnoses clustering of a spatial pattern across scales.")
case("trustworthiness_continuity_of_petal_projection",
     UNITS + "Evaluate the 2D projection (petal_length, petal_width) of the 4D data (all four features), all 150 "
     "rows, Euclidean distances, k=10. In each space rank the other rows of row i by increasing distance, ties "
     "broken by smaller row index (ranks 1..149). Trustworthiness T = 1 - 2/(n k (2n-3k-1)) * sum_i sum over j in "
     "the projected k-neighbors but not in the original k-neighbors of (original_rank(i,j) - k). Continuity C is "
     "the same with the two spaces exchanged. Return one row with keys trustworthiness, continuity (numbers) "
     "and mean_neighbor_overlap (number, mean over i of shared neighbors divided by k).",
     "Rank-based neighborhood preservation separates false from missed neighbors.")
case("levina_bickel_intrinsic_dimension",
     UNITS + "Take the distinct points in R^4 (four features). Compute the Levina-Bickel maximum likelihood "
     "intrinsic dimension with k=10: with T_j(x) the distance from x to its j-th nearest other point, "
     "m(x) = [ (1/(k-1)) * sum_{j=1}^{k-1} ln(T_k(x)/T_j(x)) ]^(-1). Return one row with keys points (integer), "
     "dimension_mean (number, average of m(x)), dimension_inverse_average (number, reciprocal of the average of "
     "1/m(x)), minimum_local and maximum_local (numbers).",
     "Poisson-process likelihood of neighbor radii estimates manifold dimension.")
case("chow_liu_dependence_tree",
     UNITS + "Discretize each of the four features into 3 equal-width bins over its range over all rows: bin = "
     "min(2, floor(3*(v-min)/(max-min))). Together with species this gives five categorical variables. Compute "
     "plug-in mutual information (nats) for every pair and build the Chow-Liu maximum spanning tree. Return its "
     "four edges sorted by mutual information descending with keys node_a, node_b (strings, column names, in "
     "column order sepal_length, sepal_width, petal_length, petal_width, species) and mutual_information (number).",
     "Chow-Liu gives the best tree-structured approximation of a joint distribution.")
case("oja_simplex_volume_median",
     UNITS + "For each species, with points (petal_length, sepal_length), define the Oja objective of an "
     "observation p as the sum over all unordered pairs {a,b} of rows of that species of the area of triangle "
     "(p,a,b) in cm^2. The sample-restricted Oja median is the observation minimizing it (ties: smallest 0-based "
     "row index in the full dataset). Return rows in the order setosa, versicolor, virginica with keys species "
     "(string), median_row (integer), petal_length, sepal_length (numbers) and objective (number).",
     "The Oja median minimizes total simplex volume and is affine equivariant.")
case("modified_band_depth_flower_profiles",
     UNITS + "View each flower as a profile of its four features. For each species, the modified band depth (J=2) "
     "of a flower is the average, over all unordered pairs of flowers of that species (including pairs that "
     "contain the flower itself), of the fraction of the four coordinates at which its value lies in the closed "
     "interval between the two flowers' values. Return rows in the order setosa, versicolor, virginica with keys "
     "species (string), deepest_row (integer, 0-based full-dataset row index of the maximal depth, ties: "
     "smallest), max_depth, min_depth (numbers).",
     "Band depth orders multivariate profiles by how often bands contain them.")
case("stahel_donoho_projection_outlyingness",
     "Use points (petal_length, petal_width) in cm, all 150 rows. For the 180 unit directions at angles "
     "0,1,...,179 degrees project all points; for each direction compute the median and the raw MAD (median "
     "absolute deviation from the median, no consistency factor; median of an even count is the mean of the two "
     "middle values). Skip directions whose MAD is below 1e-9. Outlyingness of a row is the maximum over the "
     "remaining directions of |projection - median| / MAD; projection depth is 1/(1+outlyingness). Return the "
     "five rows with largest outlyingness (values equal within 1e-9: smaller index first) with keys row "
     "(integer, 0-based), outlyingness and projection_depth (numbers).",
     "Projection pursuit outlyingness is a robust affine-style multivariate depth.")


def tenths(rows, cols, species=None):
    return [tuple(round(10 * float(r[c])) for c in cols) for r in rows
            if species is None or r["species"] == species]


def cross(o, a, b):
    return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])


def hull(points):
    pts = sorted(set(points))
    if len(pts) < 3:
        return pts

    def chain(seq):
        out = []
        for p in seq:
            while len(out) > 1 and cross(out[-2], out[-1], p) <= 0:
                out.pop()
            out.append(p)
        return out[:-1]
    return chain(pts) + chain(pts[::-1])


def area2(h):
    return abs(sum(h[i - 1][0] * h[i][1] - h[i][0] * h[i - 1][1] for i in range(len(h))))


def on_segment(a, b, p):
    return cross(a, b, p) == 0 and all(min(a[i], b[i]) <= p[i] <= max(a[i], b[i]) for i in (0, 1))


def sq(a, b):
    return sum((x - y) ** 2 for x, y in zip(a, b))


def median(v):
    s = sorted(v)
    n = len(s)
    return (s[(n - 1) // 2] + s[n // 2]) / 2


def digamma(n):
    return -0.5772156649015328606 + fsum(1 / i for i in range(1, n))


def components(n, edges):
    parent = list(range(n))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    for a, b in edges:
        parent[find(a)] = find(b)
    return [find(i) for i in range(n)]


def circle(pts):
    best = None
    h = hull(pts)
    cands = []
    for i, a in enumerate(h):
        for j in range(i + 1, len(h)):
            b = h[j]
            cands.append(((a[0] + b[0]) / 2, (a[1] + b[1]) / 2))
            for c in h[j + 1:]:
                d = 2 * cross(a, b, c)
                if d:
                    p, q = sq(b, a), sq(c, a)
                    cands.append((a[0] + ((c[1] - a[1]) * p - (b[1] - a[1]) * q) / d,
                                  a[1] + ((b[0] - a[0]) * q - (c[0] - a[0]) * p) / d))
    for c in cands:
        r = max(sq(c, p) for p in h)
        if best is None or r < best[0]:
            best = (r, c)
    return best


def reference(method, rows):
    out = []
    n = len(rows)
    if method == "convex_layer_onion_peeling":
        obs = tenths(rows, [SL, SW])
        left = set(obs)
        while left:
            h = hull(left)
            layer = {p for p in left if p in h or any(on_segment(h[i - 1], h[i], p) for i in range(len(h)))}
            out.append({"layer": len(out) + 1, "distinct_points": len(layer),
                        "observations": sum(p in layer for p in obs),
                        "hull_area": area2(h) / 200 if len(h) > 2 else 0.0})
            left -= layer
        return out
    if method in ("gabriel_proximity_graph", "relative_neighborhood_graph"):
        gab = method.startswith("gabriel")
        pts = sorted(set(tenths(rows, [PL, PW] if gab else [SL, PL])))
        m = len(pts)
        d = [[sq(a, b) for b in pts] for a in pts]
        edges = []
        for i in range(m):
            for j in range(i + 1, m):
                if gab:
                    ok = all(d[i][r] + d[j][r] > d[i][j] for r in range(m) if r not in (i, j))
                else:
                    ok = not any(d[i][r] < d[i][j] and d[j][r] < d[i][j] for r in range(m))
                if ok:
                    edges.append((i, j))
        adj = [set() for _ in pts]
        for i, j in edges:
            adj[i].add(j)
            adj[j].add(i)
        res = {"vertices": m, "edges": len(edges), "total_length": fsum(sqrt(d[i][j]) / 10 for i, j in edges)}
        if gab:
            res.update(max_degree=max(map(len, adj)), leaves=sum(len(a) == 1 for a in adj))
        else:
            res.update(triangles=sum(len(adj[i] & adj[j]) for i, j in edges) // 3, mean_degree=2 * len(edges) / m)
        return [res]
    if method == "tukey_halfspace_depth_median":
        pts = tenths(rows, [SL, SW])
        depth, cache = [], {}
        for p in pts:
            if p not in cache:
                vec = [(q[0] - p[0], q[1] - p[1]) for q in pts]
                same = vec.count((0, 0))
                best = n
                for dx, dy in set(vec) - {(0, 0)}:
                    for sn in (1, -1):
                        side = [(sn * (dx * y - dy * x), dx * x + dy * y) for x, y in vec]
                        for st in (1, -1):
                            c = same + sum(a > 0 or (a == 0 and st * t > 0) for a, t in side)
                            best = min(best, c)
                cache[p] = best
            depth.append(cache[p])
        top = max(depth)
        deep = [p for p, v in zip(pts, depth) if v == top]
        return [{"max_depth": top, "deepest_observations": len(deep),
                 "deepest_mean_sepal_length": sum(p[0] for p in deep) / len(deep) / 10,
                 "deepest_mean_sepal_width": sum(p[1] for p in deep) / len(deep) / 10,
                 "depth_one_observations": depth.count(1), "mean_depth": sum(depth) / n}]
    if method == "liu_simplicial_depth_of_species_centroids":
        pts = tenths(rows, [SL, SW])
        total = n * (n - 1) * (n - 2) // 6
        for s in SPECIES:
            g = tenths(rows, [SL, SW], s)
            c = (sum(p[0] for p in g), sum(p[1] for p in g))
            v = [(50 * x - c[0], 50 * y - c[1]) for x, y in pts]
            # A triple misses the origin iff its directions fit in an open half-plane.
            nz = [p for p in v if p != (0, 0)]
            miss = 0
            for i, (ax, ay) in enumerate(nz):
                k = 0
                for j, (bx, by) in enumerate(nz):
                    z = ax * by - ay * bx
                    if z > 0 or (z == 0 and ax * bx + ay * by > 0 and j > i):
                        k += 1
                miss += k * (k - 1) // 2
            out.append({"species": s, "containing_triples": total - miss, "depth": (total - miss) / total})
        return out
    if method in ("spatial_depth_deepest_flower", "weiszfeld_spatial_median"):
        for s in SPECIES:
            idx = [i for i, r in enumerate(rows) if r["species"] == s]
            x = [[float(rows[i][c]) for c in FEATURES] for i in idx]
            m = len(x)
            if method.startswith("spatial"):
                dep = []
                for a in x:
                    u = [[(a[k] - b[k]) / dist(a, b) for b in x if dist(a, b) > 0] for k in range(4)]
                    dep.append(1 - hypot(*[fsum(col) / m for col in u]))
                top = max(dep)
                out.append({"species": s, "deepest_row": next(i for i, v in zip(idx, dep) if v >= top - 1e-12),
                            "max_depth": top, "min_depth": min(dep), "mean_depth": fsum(dep) / m})
            else:
                y = [fsum(a[k] for a in x) / m for k in range(4)]
                for _ in range(20000):
                    w = [1 / dist(a, y) for a in x]
                    z = [fsum(wi * a[k] for wi, a in zip(w, x)) / fsum(w) for k in range(4)]
                    done = max(abs(p - q) for p, q in zip(y, z)) < 1e-14
                    y = z
                    if done:
                        break
                out.append({"species": s, **dict(zip(FEATURES, y)), "total_distance": fsum(dist(a, y) for a in x)})
        return out
    if method == "smallest_enclosing_circle":
        for s in SPECIES:
            pts = tenths(rows, [PL, PW], s)
            r, c = circle(pts)
            out.append({"species": s, "center_petal_length": c[0] / 10, "center_petal_width": c[1] / 10,
                        "radius": sqrt(r) / 10,
                        "boundary_observations": sum(abs(sq(c, p) - r) < 1e-7 for p in pts)})
        return out
    if method == "minimum_area_bounding_rectangle":
        for s in SPECIES:
            h = hull(tenths(rows, [SL, SW], s))
            options = []
            for i in range(len(h)):
                dx, dy = h[i][0] - h[i - 1][0], h[i][1] - h[i - 1][1]
                a = [dx * x + dy * y for x, y in h]
                b = [dx * y - dy * x for x, y in h]
                u, v, q = max(a) - min(a), max(b) - min(b), dx * dx + dy * dy
                options.append((u * v / q / 100, max(u, v) / sqrt(q) / 10, min(u, v) / sqrt(q) / 10))
            low = min(o[0] for o in options)
            best = min((o for o in options if o[0] <= low * (1 + 1e-12)), key=lambda o: o[1])
            out.append({"species": s, "area": best[0], "long_side": best[1], "short_side": best[2],
                        "hull_vertices": len(h)})
        return out
    if method == "vietoris_rips_zeroth_persistence_entropy":
        pts = sorted(set(tenths(rows, FEATURES)))
        best = {i: sq(pts[0], pts[i]) for i in range(1, len(pts))}
        bars = []
        while best:
            j = min(best, key=best.get)
            bars.append(sqrt(best.pop(j)) / 10)
            for i in best:
                best[i] = min(best[i], sq(pts[i], pts[j]))
        bars.sort(reverse=True)
        t = fsum(bars)
        return [{"finite_bars": len(bars), "total_persistence": t, "longest_bar": bars[0],
                 "second_longest_bar": bars[1], "persistent_entropy": -fsum(b / t * log(b / t) for b in bars)}]
    if method == "superlevel_density_peak_persistence":
        h = {}
        for x, y in tenths(rows, [SL, SW]):
            k = ((x - 43) // 3, (y - 20) // 3)
            h[k] = h.get(k, 0) + 1
        parent, birth, bars = {}, {}, []

        def find(a):
            while parent[a] != a:
                a = parent[a]
            return a
        for k in sorted(h, key=lambda k: (-h[k], k)):
            parent[k], birth[k] = k, h[k]
            for di in (-1, 0, 1):
                for dj in (-1, 0, 1):
                    q = (k[0] + di, k[1] + dj)
                    if q != k and q in parent:
                        a, b = find(k), find(q)
                        if a != b:
                            if birth[a] < birth[b]:
                                a, b = b, a
                            parent[b] = a
                            bars.append((birth[b], h[k]))
        bars += [(birth[k], 0) for k in parent if parent[k] == k]
        bars = sorted((b for b in bars if b[0] > b[1]), key=lambda b: (-(b[0] - b[1]), -b[0]))
        return [{"birth": b, "death": d, "persistence": b - d} for b, d in bars]
    if method == "mapper_graph_of_flower_shape":
        pts = tenths(rows, FEATURES)
        f = [p[2] for p in pts]
        lo, w = min(f), (max(f) - min(f)) / 8
        nodes = []
        for k in range(8):
            ids = [i for i in range(n) if lo + (k - 0.25) * w - 1e-9 <= f[i] <= lo + (k + 1.25) * w + 1e-9]
            lab = components(len(ids), [(a, b) for a in range(len(ids)) for b in range(a)
                                        if sq(pts[ids[a]], pts[ids[b]]) <= 25])
            for c in sorted(set(lab)):
                nodes.append({ids[a] for a in range(len(ids)) if lab[a] == c})
        edges = [(a, b) for a in range(len(nodes)) for b in range(a) if nodes[a] & nodes[b]]
        comp = len(set(components(len(nodes), edges)))
        return [{"nodes": len(nodes), "edges": len(edges), "connected_components": comp,
                 "cycle_rank": len(edges) - len(nodes) + comp, "largest_node_size": max(map(len, nodes))}]
    if method in ("kozachenko_leonenko_differential_entropy", "levina_bickel_intrinsic_dimension"):
        pts = sorted(set(tenths(rows, FEATURES)))
        m = len(pts)
        near = [sorted(sqrt(sq(a, b)) / 10 for b in pts if b != a) for a in pts]
        if method.startswith("koza"):
            ml = fsum(log(r[2]) for r in near) / m
            return [{"points": m, "entropy_nats": digamma(m) - digamma(3) + log(pi * pi / 2) + 4 * ml,
                     "mean_log_radius": ml}]
        inv = [fsum(log(r[9] / r[j]) for j in range(9)) / 9 for r in near]
        loc = [1 / v for v in inv]
        return [{"points": m, "dimension_mean": fsum(loc) / m, "dimension_inverse_average": m / fsum(inv),
                 "minimum_local": min(loc), "maximum_local": max(loc)}]
    if method == "kraskov_mutual_information":
        pts = tenths(rows, [PL, PW])
        nx, ny, zero, terms = [], [], 0, []
        for i, (x, y) in enumerate(pts):
            e = sorted(max(abs(x - a), abs(y - b)) for j, (a, b) in enumerate(pts) if j != i)[4]
            zero += e == 0
            cx = sum(abs(x - a) < e for j, (a, b) in enumerate(pts) if j != i)
            cy = sum(abs(y - b) < e for j, (a, b) in enumerate(pts) if j != i)
            nx.append(cx)
            ny.append(cy)
            terms.append(digamma(cx + 1) + digamma(cy + 1))
        return [{"mutual_information_nats": digamma(5) + digamma(n) - fsum(terms) / n,
                 "mean_n_x": sum(nx) / n, "mean_n_y": sum(ny) / n, "zero_radius_rows": zero}]
    if method == "grassberger_procaccia_correlation_dimension":
        pts = tenths(rows, FEATURES)
        d = [sq(pts[i], pts[j]) for i in range(n) for j in range(i)]
        radii = [3, 4, 6, 8, 12]
        counts = [sum(v <= r * r for v in d) for r in radii]
        x = [log(r / 10) for r in radii]
        y = [log(c / len(d)) for c in counts]
        mx, my = fsum(x) / 5, fsum(y) / 5
        slope = fsum((a - mx) * (b - my) for a, b in zip(x, y)) / fsum((a - mx) ** 2 for a in x)
        return [{"radius": r / 10, "pairs": c, "correlation_sum": c / len(d), "correlation_dimension": slope}
                for r, c in zip(radii, counts)]
    if method == "ripley_k_border_corrected":
        pts = tenths(rows, [SL, SW])
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        a = (max(xs) - min(xs)) * (max(ys) - min(ys)) / 100
        for r in (2, 3, 5):
            ok = [i for i, (x, y) in enumerate(pts)
                  if min(x - min(xs), max(xs) - x, y - min(ys), max(ys) - y) >= r]
            c = sum(sq(pts[i], pts[j]) <= r * r for i in ok for j in range(n) if i != j)
            k = a / n * c / len(ok)
            out.append({"radius": r / 10, "eligible_points": len(ok), "neighbor_pairs": c,
                        "k_value": k, "l_minus_r": sqrt(k / pi) - r / 10})
        return out
    if method == "trustworthiness_continuity_of_petal_projection":
        full, low = tenths(rows, FEATURES), tenths(rows, [PL, PW])
        k, t, c, over = 10, 0, 0, 0
        for i in range(n):
            orders = [sorted((j for j in range(n) if j != i), key=lambda j: (sq(p[i], p[j]), j))
                      for p in (full, low)]
            ro, rl = [{j: q + 1 for q, j in enumerate(o)} for o in orders]
            a, b = set(orders[0][:k]), set(orders[1][:k])
            t += sum(ro[j] - k for j in b - a)
            c += sum(rl[j] - k for j in a - b)
            over += len(a & b)
        s = 2 / (n * k * (2 * n - 3 * k - 1))
        return [{"trustworthiness": 1 - s * t, "continuity": 1 - s * c, "mean_neighbor_overlap": over / (n * k)}]
    if method == "chow_liu_dependence_tree":
        cols = []
        for j in range(4):
            v = [p[j] for p in tenths(rows, FEATURES)]
            cols.append([min(2, 3 * (a - min(v)) // (max(v) - min(v))) for a in v])
        cols.append([r["species"] for r in rows])
        names = FEATURES + ["species"]
        pairs = []
        for i in range(5):
            for j in range(i + 1, 5):
                joint = list(zip(cols[i], cols[j]))
                mi = fsum(joint.count(u) / n * log(joint.count(u) * n / (cols[i].count(u[0]) * cols[j].count(u[1])))
                          for u in sorted(set(joint), key=str))
                pairs.append((mi, i, j))
        label = list(range(5))
        for mi, i, j in sorted(pairs, reverse=True):
            if label[i] != label[j]:
                old = label[j]
                label = [label[i] if v == old else v for v in label]
                out.append({"node_a": names[i], "node_b": names[j], "mutual_information": mi})
        return out
    if method in ("oja_simplex_volume_median", "modified_band_depth_flower_profiles"):
        for s in SPECIES:
            idx = [i for i, r in enumerate(rows) if r["species"] == s]
            if method.startswith("oja"):
                g = tenths(rows, [PL, SL], s)
                obj = [sum(abs(cross(p, g[a], g[b])) for a in range(len(g)) for b in range(a)) for p in g]
                q = obj.index(min(obj))
                out.append({"species": s, "median_row": idx[q], "petal_length": g[q][0] / 10,
                            "sepal_length": g[q][1] / 10, "objective": obj[q] / 200})
            else:
                g = tenths(rows, FEATURES, s)
                m = len(g)
                total = m * (m - 1) // 2
                score = []
                for p in g:
                    c = 0
                    for k in range(4):
                        below = sum(q[k] < p[k] for q in g)
                        above = sum(q[k] > p[k] for q in g)
                        c += total - below * (below - 1) // 2 - above * (above - 1) // 2
                    score.append(c)
                out.append({"species": s, "deepest_row": idx[score.index(max(score))],
                            "max_depth": max(score) / (4 * total), "min_depth": min(score) / (4 * total)})
        return out
    if method == "stahel_donoho_projection_outlyingness":
        pts = [(float(r[PL]), float(r[PW])) for r in rows]
        worst = [0.0] * n
        for deg in range(180):
            u, v = cos(radians(deg)), sin(radians(deg))
            z = [u * a + v * b for a, b in pts]
            med = median(z)
            mad = median([abs(a - med) for a in z])
            if mad >= 1e-9:
                worst = [max(w, abs(a - med) / mad) for w, a in zip(worst, z)]
        order = sorted(range(n), key=lambda i: (-round(worst[i], 8), i))[:5]
        return [{"row": i, "outlyingness": worst[i], "projection_depth": 1 / (1 + worst[i])} for i in order]
    raise ValueError(method)
