"""Independent oracle for the s05_algorithms pack (SYNTHETIC fixtures)."""

import itertools
import math
from collections import Counter
from fractions import Fraction

import numpy as np


def _ballots(rows):
    return [(int(r["count"]), r["ranking"].split(">")) for r in rows]


def _pairwise(ballots, cands):
    return {
        (x, y): sum(n for n, b in ballots if b.index(x) < b.index(y))
        for x in cands for y in cands if x != y
    }


def johnson_two_machine_flowshop_makespan(rows):
    jobs = [(int(r["job"]), int(r["m1"]), int(r["m2"])) for r in rows]
    order = sorted(jobs, key=lambda j: (0, j[1], j[0]) if j[1] < j[2] else (1, -j[2], j[0]))
    t1 = t2 = 0
    out = []
    for k, (j, a, b) in enumerate(order, 1):
        t1 += a
        s = max(t1, t2)
        t2 = s + b
        out.append({"position": k, "job": j, "start2": s, "finish2": t2})
    return out


def moore_hodgson_minimum_tardy_jobs(rows):
    jobs = [(int(r["d"]), int(r["job"]), int(r["p"])) for r in rows]
    kept, late = [], []
    for d, j, p in sorted(jobs):
        kept.append((p, j))
        while sum(x for x, _ in kept) > d:
            worst = max(kept)
            kept.remove(worst)
            late.append(worst[1])
    return [{"on_time_count": len(kept), "late_count": len(late),
             "on_time_work": sum(p for p, _ in kept), "late_job_id_sum": sum(late)}]


def weighted_interval_scheduling_dynamic_program(rows):
    import networkx as nx
    iv = [(int(r["request"]), int(r["start"]), int(r["end"]), int(r["value"])) for r in rows]
    g = nx.DiGraph()
    for a in iv:
        g.add_edge("S", a[0], weight=a[3])
        g.add_edge(a[0], "T", weight=0)
        for b in iv:
            if a[2] <= b[1]:
                g.add_edge(a[0], b[0], weight=b[3])
    path = nx.dag_longest_path(g)
    look = {a[0]: a for a in iv}
    total, out = 0, []
    for a in sorted((look[n] for n in path if n not in ("S", "T")), key=lambda a: a[1]):
        total += a[3]
        out.append({"request": a[0], "start": a[1], "end": a[2], "cumulative_value": total})
    return out


def critical_path_method_total_float(rows):
    import networkx as nx
    dur = {r["activity"]: int(r["duration"]) for r in rows}
    g = nx.DiGraph()
    g.add_nodes_from(dur)
    for r in rows:
        if r["predecessors"] != "-":
            g.add_edges_from((p, r["activity"]) for p in r["predecessors"].split(";"))
    order = list(nx.topological_sort(g))
    es, ls = {}, {}
    for a in order:
        es[a] = max((es[p] + dur[p] for p in g.pred[a]), default=0)
    end = max(es[a] + dur[a] for a in dur)
    for a in reversed(order):
        ls[a] = min((ls[s] for s in g.succ[a]), default=end) - dur[a]
    return [{"activity": a, "earliest_start": es[a], "latest_start": ls[a],
             "total_float": ls[a] - es[a],
             "free_float": min((es[s] for s in g.succ[a]), default=end) - es[a] - dur[a]}
            for a in sorted(dur)]


def longest_processing_time_parallel_machines(rows):
    import heapq
    heap = [(0, m, 0) for m in range(1, 5)]
    for p, _ in sorted(((int(r["p"]), int(r["job"])) for r in rows), key=lambda t: (-t[0], t[1])):
        load, m, n = heapq.heappop(heap)
        heapq.heappush(heap, (load + p, m, n + 1))
    span = max(h[0] for h in heap)
    return [{"machine": m, "job_count": n, "load": load, "idle_before_makespan": span - load}
            for load, m, n in sorted(heap, key=lambda h: h[1])]


def round_robin_quantum_scheduling(rows):
    arr = {int(r["process"]): int(r["arrival"]) for r in rows}
    burst = {int(r["process"]): int(r["burst"]) for r in rows}
    left = dict(burst)
    first, done = {}, {}
    queue, running, used = [], None, 0
    t = 0
    # unit-time simulation: arrivals at t are queued before a process preempted at t
    while len(done) < len(arr):
        queue += sorted(p for p in arr if arr[p] == t)
        if running is not None and used == 4:
            queue.append(running)
            running = None
        if running is None and queue:
            running, used = queue.pop(0), 0
            first.setdefault(running, t)
        t += 1
        if running is not None:
            left[running] -= 1
            used += 1
            if left[running] == 0:
                done[running] = t
                running = None
    return [{"process": p, "completion": done[p], "waiting": done[p] - arr[p] - burst[p],
             "response": first[p] - arr[p]} for p in sorted(arr)]


def erlang_c_staffing_level(rows):
    out = []
    for r in rows:
        lam, mu, target = float(r["arrival_rate"]), float(r["service_rate"]), float(r["target_wait"])
        a = lam / mu
        b, c = 1.0, 0
        while True:
            c += 1
            b = a * b / (c + a * b)
            if c * mu <= lam:
                continue
            pw = c * b / (c - a * (1 - b))
            wq = pw / (c * mu - lam)
            if wq <= target:
                break
        out.append({"station": r["station"], "servers": c, "wait_probability": pw,
                    "mean_queue_length": lam * wq})
    return out


def lindley_recursion_single_server_waits(rows):
    arrive = dep = 0.0
    waits, work = [], 0.0
    for r in rows:
        arrive += float(r["interarrival"])
        s = float(r["service"])
        start = max(arrive, dep)
        waits.append(start - arrive)
        dep = start + s
        work += s
    return [{"mean_wait": sum(waits) / len(waits), "max_wait": max(waits),
             "delayed_count": sum(w > 1e-12 for w in waits),
             "busy_period_count": sum(w <= 1e-12 for w in waits),
             "utilisation": work / dep}]


def exact_mean_value_analysis_closed_network(rows):
    s = np.array([float(r["service_time"]) for r in rows])
    v = np.array([float(r["visit_ratio"]) for r in rows])
    is_q = np.array([r["kind"] == "queue" for r in rows], dtype=float)
    q = np.zeros(len(rows))
    for n in range(1, 13):
        res = s * (1 + is_q * q)
        x = n / float(v @ res)
        q = x * v * res
    return [{"station": r["station"], "residence_time": float(res[i]),
             "mean_customers": float(q[i]), "utilisation": float(x * v[i] * s[i])}
            for i, r in enumerate(rows)]


def jackson_open_network_traffic_equations(rows):
    rows = sorted(rows, key=lambda r: int(r["node"]))
    p = np.array([[float(r[f"to{j}"]) for j in range(1, 6)] for r in rows])
    g = np.array([float(r["gamma"]) for r in rows])
    lam = np.linalg.solve(np.eye(5) - p.T, g)
    out = []
    for r, x in zip(rows, lam):
        mu, x = float(r["mu"]), float(x)
        out.append({"node": int(r["node"]), "throughput": x, "utilisation": x / mu,
                    "mean_number": (x / mu) / (1 - x / mu), "mean_sojourn_per_visit": 1 / (mu - x)})
    return out


def _lot_plans(rows):
    d = [int(r["demand"]) for r in rows]
    k = Fraction(rows[0]["setup_cost"])
    h = Fraction(rows[0]["holding_cost"])
    n = len(d)
    plans = []
    for mask in range(2 ** (n - 1)):
        starts = [0] + [i for i in range(1, n) if mask >> (i - 1) & 1]
        orders = []
        for a, b in zip(starts, starts[1:] + [n]):
            orders.append((a, b, sum(d[a:b]), k + h * sum((t - a) * d[t] for t in range(a, b))))
        plans.append((sum(o[3] for o in orders), orders))
    return plans


def wagner_whitin_dynamic_lot_sizing(rows):
    _, orders = min(_lot_plans(rows), key=lambda p: p[0])
    first = int(rows[0]["period"])
    return [{"period": first + a, "quantity": q, "covers_until": first + b - 1, "cost": float(c)}
            for a, b, q, c in orders]


def newsvendor_empirical_critical_fractile(rows):
    out = []
    for name in sorted({r["product"] for r in rows}):
        sub = [r for r in rows if r["product"] == name]
        price, cost, salv = (Fraction(sub[0][k]) for k in ("price", "cost", "salvage"))
        d = sorted(int(r["demand"]) for r in sub)
        n = len(d)
        cr = (price - cost) / (price - salv)
        q = next(x for x in d if Fraction(sum(y <= x for y in d), n) >= cr)
        profit = sum(price * min(q, y) + salv * max(q - y, 0) - cost * q for y in d) / n
        out.append({"product": name, "critical_ratio": float(cr), "order_quantity": q,
                    "expected_profit": float(profit),
                    "expected_lost_sales": sum(max(y - q, 0) for y in d) / n})
    return out


def all_units_quantity_discount_order_size(rows):
    out = []
    for item in sorted({r["item"] for r in rows}):
        sub = sorted((r for r in rows if r["item"] == item), key=lambda r: float(r["min_quantity"]))
        best = None
        for i, r in enumerate(sub):
            d, s, h = float(r["demand"]), float(r["setup_cost"]), float(r["holding_rate"])
            price, lo = float(r["unit_price"]), float(r["min_quantity"])
            hi = float(sub[i + 1]["min_quantity"]) if i + 1 < len(sub) else math.inf
            eoq = math.sqrt(2 * d * s / (h * price))
            if eoq >= hi:
                continue
            q = max(eoq, lo)
            c = d * price + d * s / q + h * price * q / 2
            if best is None or c < best[0]:
                best = (c, q, price)
        out.append({"item": item, "order_quantity": best[1], "unit_price": best[2],
                    "annual_cost": best[0]})
    return out


def zero_one_knapsack_capacity_values(rows):
    items = [(int(r["item"]), int(r["weight"]), int(r["value"])) for r in rows]
    reach = {0: 0}
    for _, w, v in items:
        for tw, tv in list(reach.items()):
            reach[tw + w] = max(reach.get(tw + w, 0), tv + v)
    out = []
    for cap in (50, 90, 130):
        best = max(v for w, v in reach.items() if w <= cap)
        minw = min(w for w, v in reach.items() if w <= cap and v == best)
        used = got = 0
        for _, w, v in sorted(items, key=lambda t: (-Fraction(t[2], t[1]), t[0])):
            if used + w <= cap:
                used += w
                got += v
        out.append({"capacity": cap, "best_value": best, "min_weight": minw,
                    "greedy_gap": best - got})
    return out


def greedy_weighted_set_cover_harmonic(rows):
    sets, cost = {}, {}
    for r in rows:
        sets.setdefault(r["set"], set()).add(r["element"])
        cost[r["set"]] = Fraction(r["cost"])
    todo = set().union(*sets.values())
    total, out = Fraction(0), []
    while todo:
        pick = min((s for s in sets if sets[s] & todo),
                   key=lambda s: (cost[s] / len(sets[s] & todo), s))
        new = len(sets[pick] & todo)
        todo -= sets[pick]
        total += cost[pick]
        out.append({"step": len(out) + 1, "set": pick, "newly_covered": new,
                    "price_per_element": float(cost[pick] / new), "cumulative_cost": float(total)})
    return out


def schulze_beatpath_ranking(rows):
    ballots = _ballots(rows)
    c = sorted(ballots[0][1])
    d = _pairwise(ballots, c)
    # strongest path by enumeration of all simple paths
    p = {}
    for x, y in itertools.permutations(c, 2):
        best = 0
        others = [z for z in c if z not in (x, y)]
        for k in range(len(others) + 1):
            for mid in itertools.permutations(others, k):
                path = (x, *mid, y)
                links = list(zip(path, path[1:]))
                if all(d[a, b] > d[b, a] for a, b in links):
                    best = max(best, min(d[e] for e in links))
        p[x, y] = best
    res = [{"candidate": x, "beaten_count": sum(p[x, y] > p[y, x] for y in c if y != x),
            "total_path_strength": sum(p[x, y] for y in c if y != x)} for x in c]
    return sorted(res, key=lambda r: (-r["beaten_count"], r["candidate"]))


def instant_runoff_vote_transfers(rows):
    ballots = _ballots(rows)
    alive = set(ballots[0][1])
    out = []
    while len(alive) > 1:
        t = {x: 0 for x in alive}
        for n, b in ballots:
            t[next(x for x in b if x in alive)] += n
        low = min(t.values())
        gone = max(x for x in alive if t[x] == low)
        lead = min(alive, key=lambda x: (-t[x], x))
        out.append({"round": len(out) + 1, "eliminated": gone, "eliminated_votes": t[gone],
                    "leader": lead, "leader_votes": t[lead]})
        alive.remove(gone)
    return out


def kemeny_young_consensus_ranking(rows):
    ballots = _ballots(rows)
    c = sorted(ballots[0][1])
    d = _pairwise(ballots, c)

    def score(o):
        return sum(d[x, y] for x, y in itertools.combinations(o, 2))

    best = max(itertools.permutations(c), key=score)  # first maximum is lexicographically smallest
    return [{"position": i + 1, "candidate": x,
             "pairwise_support": sum(d[x, y] for y in best[i + 1:]),
             "total_score": score(best)} for i, x in enumerate(best)]


def dhondt_highest_averages_apportionment(rows):
    votes = {}
    for r in rows:
        votes.setdefault(r["district"], {})[r["party"]] = int(r["votes"])
    parties = sorted({r["party"] for r in rows})
    seats = Counter()
    for v in votes.values():
        total = sum(v.values())
        quot = sorted((-Fraction(n, s), p) for p, n in v.items() if n * 20 >= total
                      for s in range(1, 12))
        seats.update(p for _, p in quot[:11])
    grand = sum(int(r["votes"]) for r in rows)
    n_seats = 11 * len(votes)
    return [{"party": p, "seats": seats[p],
             "vote_share": sum(v.get(p, 0) for v in votes.values()) / grand,
             "seat_share": seats[p] / n_seats} for p in parties]


def shapley_shubik_weighted_voting_power(rows):
    w = [int(r["weight"]) for r in rows]
    n, total = len(w), sum(w)
    quota = total // 2 + 1
    out = []
    for i, r in enumerate(rows):
        others = w[:i] + w[i + 1:]
        num = 0
        for k in range(n):
            for s in itertools.combinations(others, k):
                if sum(s) < quota <= sum(s) + w[i]:
                    num += math.factorial(k) * math.factorial(n - 1 - k)
        phi = Fraction(num, math.factorial(n))
        out.append({"voter": r["voter"], "weight": w[i], "power_index": float(phi),
                    "power_to_weight_ratio": float(phi / Fraction(w[i], total))})
    return out


def iterated_strict_dominance_pure_nash(rows):
    u = {(r["row_strategy"], r["col_strategy"]): (float(r["u_row"]), float(r["u_col"]))
         for r in rows}
    rs = sorted({k[0] for k in u})
    cs = sorted({k[1] for k in u})
    changed = True
    while changed:
        changed = False
        for a in list(rs):
            if any(all(u[b, c][0] > u[a, c][0] for c in cs) for b in rs if b != a):
                rs.remove(a)
                changed = True
        for a in list(cs):
            if any(all(u[r, b][1] > u[r, a][1] for r in rs) for b in cs if b != a):
                cs.remove(a)
                changed = True
    out = []
    for r in rs:
        for c in cs:
            rr = max(u[x, c][0] for x in rs) - u[r, c][0]
            cr = max(u[r, y][1] for y in cs) - u[r, c][1]
            out.append({"row_strategy": r, "col_strategy": c, "is_nash": int(rr == 0 and cr == 0),
                        "row_regret": rr, "col_regret": cr})
    return out


def gale_shapley_deferred_acceptance(rows):
    pref = {r["agent"]: r["preferences"].split(">") for r in rows}
    students = sorted(r["agent"] for r in rows if r["side"] == "student")
    nxt = {s: 0 for s in students}
    held = {}
    free = list(students)
    while free:
        s = free.pop()
        if nxt[s] >= len(pref[s]):
            continue
        lab = pref[s][nxt[s]]
        nxt[s] += 1
        cur = held.get(lab)
        if cur is None:
            held[lab] = s
        elif pref[lab].index(s) < pref[lab].index(cur):
            held[lab] = s
            free.append(cur)
        else:
            free.append(s)
    match = {s: lab for lab, s in held.items()}
    return [{"student": s, "lab": match[s], "student_rank": pref[s].index(match[s]) + 1,
             "lab_rank": pref[match[s]].index(s) + 1, "proposals_made": nxt[s]}
            for s in students]


def vcg_position_auction_payments(rows):
    ctr = sorted((float(r["value"]) for r in rows if r["kind"] == "slot"), reverse=True)
    bids = sorted(((float(r["value"]), r["name"]) for r in rows if r["kind"] == "bidder"),
                  reverse=True)

    def welfare(vals):
        return sum(c * v for c, v in zip(ctr, sorted(vals, reverse=True)))

    vals = [b for b, _ in bids]
    out = []
    for i, c in enumerate(ctr[:len(bids)]):
        pay = welfare(vals[:i] + vals[i + 1:]) - (welfare(vals) - c * vals[i])
        out.append({"bidder": bids[i][1], "click_rate": c, "vcg_payment": pay,
                    "vcg_price_per_click": pay / c,
                    "gsp_price_per_click": vals[i + 1] if i + 1 < len(vals) else 0.0})
    return out


def discounted_markov_decision_optimal_policy(rows):
    # Probabilities are used exactly as given (no renormalisation).
    states = sorted({r["state"] for r in rows})
    idx = {s: i for i, s in enumerate(states)}
    model = {}
    for r in rows:
        key = (r["state"], r["action"])
        vec, rew = model.setdefault(key, [np.zeros(len(states)), 0.0])
        p = float(r["probability"])
        vec[idx[r["next_state"]]] += p
        model[key][1] = rew + p * float(r["reward"])
    acts = {s: sorted(a for t, a in model if t == s) for s in states}

    def qval(s, a, v):
        return model[s, a][1] + 0.9 * float(model[s, a][0] @ v)

    policy = {s: acts[s][0] for s in states}
    while True:
        mat = np.eye(len(states)) - 0.9 * np.array([model[s, policy[s]][0] for s in states])
        v = np.linalg.solve(mat, [model[s, policy[s]][1] for s in states])
        new = {}
        for s in states:
            best = max(acts[s], key=lambda a: qval(s, a, v))
            new[s] = best if qval(s, best, v) > qval(s, policy[s], v) + 1e-10 else policy[s]
        if new == policy:
            break
        policy = new
    out = []
    for s in states:
        q = [qval(s, a, v) for a in acts[s]]
        top = max(q)
        best = next(a for a, x in zip(acts[s], q) if x >= top - 1e-10)
        ordered = sorted(q, reverse=True)
        out.append({"state": s, "action": best, "value": float(v[idx[s]]),
                    "advantage_gap": float(ordered[0] - ordered[1])})
    return out


def kemeny_constant_mean_first_passage(rows):
    states = sorted({int(r["from_state"]) for r in rows} | {int(r["to_state"]) for r in rows})
    n = len(states)
    idx = {s: i for i, s in enumerate(states)}
    p = np.zeros((n, n))
    for r in rows:
        p[idx[int(r["from_state"])], idx[int(r["to_state"])]] += float(r["probability"])
    pi = np.linalg.lstsq(np.vstack([p.T - np.eye(n), np.ones(n)]),
                         np.r_[np.zeros(n), 1.0], rcond=None)[0]
    m = np.zeros((n, n))
    for j in range(n):
        keep = [i for i in range(n) if i != j]
        m[keep, j] = np.linalg.solve(np.eye(n - 1) - p[np.ix_(keep, keep)], np.ones(n - 1))
    k = float(m[0] @ pi)
    one = idx[1]
    return [{"state": s, "stationary_probability": float(pi[i]),
             "mean_return_time": float(1 / pi[i]),
             "mean_passage_from_state_1": float(m[one, i]), "kemeny_constant": k}
            for s, i in idx.items()]


def huffman_optimal_prefix_code(rows):
    import heapq
    counts = [int(r["count"]) for r in rows]
    total = sum(counts)
    heap = list(counts)
    heapq.heapify(heap)
    bits = 0
    while len(heap) > 1:
        merged = heapq.heappop(heap) + heapq.heappop(heap)
        bits += merged
        heapq.heappush(heap, merged)
    ent = -sum(c / total * math.log2(c / total) for c in counts if c)
    return [{"symbol_count": len(counts), "total_encoded_bits": bits,
             "mean_code_length": bits / total, "entropy_bits": ent,
             "redundancy_bits": bits / total - ent}]


def burrows_wheeler_run_length_transform(rows):
    out = []
    for r in rows:
        t = r["text"] + "$"
        rot = sorted(t[i:] + t[:i] for i in range(len(t)))
        b = "".join(x[-1] for x in rot)
        out.append({"id": int(r["id"]), "bwt": b, "primary_index": rot.index(t),
                    "runs_before": len(list(itertools.groupby(t))),
                    "runs_after": len(list(itertools.groupby(b)))})
    return out


def _edit(a, b, transpose):
    d = [[i + j if i * j == 0 else 0 for j in range(len(b) + 1)] for i in range(len(a) + 1)]
    for i in range(1, len(a) + 1):
        for j in range(1, len(b) + 1):
            best = min(d[i - 1][j] + 1, d[i][j - 1] + 1, d[i - 1][j - 1] + (a[i - 1] != b[j - 1]))
            if transpose and i > 1 and j > 1 and a[i - 1] == b[j - 2] and a[i - 2] == b[j - 1]:
                best = min(best, d[i - 2][j - 2] + 1)
            d[i][j] = best
    return d[-1][-1]


def damerau_optimal_string_alignment_distance(rows):
    queries = [r["query"] for r in rows if r["query"]]
    words = [r["word"] for r in rows if r["word"]]
    out = []
    for q in queries:
        dist = {w: _edit(q, w, True) for w in set(words)}
        low = min(dist.values())
        cand = sorted(w for w in dist if dist[w] == low)
        out.append({"query": q, "best_word": cand[0], "distance": low,
                    "levenshtein_to_best": _edit(q, cand[0], False),
                    "candidates_at_minimum": len(cand)})
    return out


def smith_waterman_local_alignment_score(rows):
    out = []
    for r in rows:
        a, b = r["first"], r["second"]
        h = np.zeros((len(a) + 1, len(b) + 1), dtype=int)
        for i in range(1, len(a) + 1):
            for j in range(1, len(b) + 1):
                s = 3 if a[i - 1] == b[j - 1] else -2
                h[i, j] = max(0, h[i - 1, j - 1] + s, h[i - 1, j] - 2, h[i, j - 1] - 2)
        i, j = (int(x) for x in np.unravel_index(np.argmax(h), h.shape))
        score, end_i, end_j = int(h[i, j]), i, j
        cols = matches = 0
        while h[i, j] > 0:
            s = 3 if a[i - 1] == b[j - 1] else -2
            if h[i, j] == h[i - 1, j - 1] + s:
                matches += a[i - 1] == b[j - 1]
                i, j = i - 1, j - 1
            elif h[i, j] == h[i - 1, j] - 2:
                i -= 1
            else:
                j -= 1
            cols += 1
        out.append({"pair": int(r["pair"]), "score": score, "end_first": end_i,
                    "end_second": end_j, "aligned_columns": cols, "matches": int(matches)})
    return out


def minimum_cost_transportation_plan(rows):
    import networkx as nx
    g = nx.DiGraph()
    for r in rows:
        g.add_node(("s", r["source"]), demand=-int(r["supply"]))
        g.add_node(("t", r["target"]), demand=int(r["demand"]))
        g.add_edge(("s", r["source"]), ("t", r["target"]), weight=int(r["unit_cost"]))
    cost, flow = nx.network_simplex(g)
    return [{"source": s, "target": t, "flow": int(f), "total_cost": int(cost)}
            for s, t, f in sorted((u[1], v[1], f) for u, d in flow.items() for v, f in d.items())
            if f > 0]


def oracle(method, rows):
    return globals()[method](rows)
