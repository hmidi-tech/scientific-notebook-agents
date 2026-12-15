"""Operations research and discrete algorithm tasks on authored synthetic inputs."""

from collections import Counter
from fractions import Fraction
from itertools import permutations
from math import factorial, fsum

CASES = {}
INPUTS = {}


def add(name, notebook, cell, question, why, csv_text):
    CASES[name] = {
        "data": "synthetic",
        "input": name,
        "notebook": notebook,
        "cell": cell,
        "question": question,
        "why": why,
    }
    INPUTS[name] = csv_text.strip().replace(" ", "") + "\n"


def table(header, text):
    return header + "\n" + "\n".join(text.split())


add(
    "johnson_two_machine_flowshop_makespan", "4427", 1,
    "Each row is a job processed first on machine 1 (time m1) and then on machine 2 (time m2); "
    "each machine handles one job at a time. Apply Johnson's rule: jobs with m1 < m2 come first "
    "in increasing m1, then all other jobs in decreasing m2; ties go to the smaller job number. "
    "Output one row per job in processed order with keys position (integer, from 1), job "
    "(integer), start2 (integer start time on machine 2) and finish2 (integer completion time "
    "on machine 2), with time starting at 0.",
    "Optimal sequencing rule for the two-machine flow shop.",
    table("job,m1,m2", "1,7,3 2,2,9 3,8,8 4,4,6 5,11,2 6,3,5 7,9,12 8,6,4 9,5,10 10,12,7"),
)
add(
    "moore_hodgson_minimum_tardy_jobs", "4427", 3,
    "Single machine, all jobs available at time 0, each with processing time p and due date d. "
    "Use the Moore-Hodgson algorithm to minimise the number of late jobs: scan jobs by "
    "increasing due date (ties: smaller job number), add each to the on-time set, and whenever "
    "the set's total processing time exceeds the current due date, remove the job with the "
    "largest p in the set (ties: larger job number). Rejected jobs are late. Output one row with "
    "keys on_time_count (integer), late_count (integer), on_time_work (integer total p of "
    "on-time jobs) and late_job_id_sum (integer sum of late job numbers).",
    "Greedy exchange algorithm for minimising the number of tardy jobs.",
    table("job,p,d", "1,6,8 2,4,9 3,7,15 4,8,20 5,3,21 6,5,22 7,9,30 8,2,31 9,10,34 10,4,36 "
          "11,6,38 12,5,40"),
)
add(
    "weighted_interval_scheduling_dynamic_program", "4427", 4,
    "Each row is a request occupying the half-open interval [start, end) with a value. Select a "
    "set of non-overlapping requests (one may start exactly when another ends) of maximum total "
    "value by dynamic programming; the optimum is unique. Output one row per selected request "
    "ordered by start with keys request (integer), start (integer), end (integer) and "
    "cumulative_value (integer running total of selected values).",
    "Dynamic program over predecessor-compatible intervals.",
    table("request,start,end,value", "1,0,4,11 2,2,6,17 3,5,9,13 4,6,11,22 5,8,12,9 "
          "6,10,15,19 7,12,14,8 8,13,18,16 9,16,20,14 10,17,23,25 11,19,22,7 12,3,5,6 "
          "13,9,13,15 14,21,26,12"),
)
add(
    "critical_path_method_total_float", "932", 1,
    "Rows give project activities with duration and predecessors (activity letters joined by "
    "';', or '-' for none). Apply the critical path method with project start 0: earliest start "
    "is the maximum earliest finish of predecessors; the latest finish of an activity without "
    "successors is the project duration, otherwise the minimum latest start of its successors. "
    "Output one row per activity in alphabetical order with keys activity (string), "
    "earliest_start (integer), latest_start (integer), total_float (integer, latest minus "
    "earliest start) and free_float (integer: minimum successor earliest start, or project "
    "duration if none, minus the activity's earliest finish).",
    "Forward and backward passes on a precedence network.",
    table("activity,duration,predecessors", "A,4,- B,6,- C,3,A D,7,A E,5,B;C F,2,B G,6,D;E "
          "H,9,F I,3,E;F J,4,G;I K,2,H;I L,5,J;K"),
)
add(
    "longest_processing_time_parallel_machines", "932", 2,
    "Schedule all jobs on 4 identical machines (numbered 1 to 4) with the Longest Processing "
    "Time list rule: take jobs by decreasing p (ties: smaller job number) and assign each to the "
    "machine with the smallest current load (ties: smaller machine number). Output one row per "
    "machine in numerical order with keys machine (integer), job_count (integer), load (integer) "
    "and idle_before_makespan (integer, makespan minus load).",
    "Greedy approximation algorithm for makespan on identical machines.",
    table("job,p", "1,23 2,17 3,31 4,8 5,26 6,14 7,19 8,29 9,11 10,22 11,7 12,16 13,13 14,27 "
          "15,9"),
)
add(
    "round_robin_quantum_scheduling", "932", 4,
    "Simulate preemptive round-robin CPU scheduling on one processor with time quantum 4 and no "
    "switching cost. A process joins the tail of the ready queue at its arrival time (equal "
    "arrivals in increasing process number). When a slice ends, processes that arrived during or "
    "exactly at the end of the slice are queued before the preempted process. If the queue is "
    "empty the processor waits for the next arrival. Output one row per process in increasing "
    "process number with keys process (integer), completion (integer time), waiting (integer: "
    "completion minus arrival minus burst) and response (integer: first start minus arrival).",
    "Event simulation of a time-sharing queue discipline.",
    table("process,arrival,burst", "1,0,11 2,1,5 3,3,9 4,4,3 5,8,13 6,12,2 7,15,7 8,60,6 "
          "9,62,10"),
)
add(
    "erlang_c_staffing_level", "953", 1,
    "Each row is a service station modelled as an M/M/c queue with arrival_rate and service_rate "
    "per server (same time unit). For each station find the smallest integer number of servers c "
    "with c*service_rate > arrival_rate such that the Erlang C expected waiting time in queue "
    "Wq = C/(c*service_rate - arrival_rate) is at most target_wait, where C is the Erlang C "
    "probability of waiting. Output one row per station in input order with keys station "
    "(string), servers (integer), wait_probability (number C) and mean_queue_length (number "
    "arrival_rate*Wq).",
    "Erlang delay formula inverted for staffing.",
    table("station,arrival_rate,service_rate,target_wait", "A,12,5,0.05 B,30,4,0.02 "
          "C,7.5,2,0.25 D,55,6,0.01 E,3,1.25,0.4 F,18,2.5,0.1"),
)
add(
    "lindley_recursion_single_server_waits", "953", 2,
    "Rows list customers in arrival order of a first-come first-served single-server queue, with "
    "interarrival (time since the previous customer; for the first customer it is the arrival "
    "time from 0) and service time. Compute waiting times with Lindley's recursion: W1=0, "
    "W(n+1)=max(0, W(n)+S(n)-A(n+1)). Output one row with keys mean_wait (number, over all "
    "customers), max_wait (number), delayed_count (integer with W>0), busy_period_count "
    "(integer number of customers with W=0) and utilisation (number: total service divided by "
    "the departure time of the last customer).",
    "Pathwise recursion for G/G/1 waiting times.",
    table("interarrival,service", "1.5,2.25 1.0,3.0 2.5,1.75 0.75,2.0 4.0,1.25 6.5,3.5 "
          "1.25,2.75 0.5,1.5 2.0,4.25 3.0,0.75 7.5,2.0 0.25,3.25 1.75,1.0 2.25,2.5 5.0,1.5 "
          "0.5,2.0 8.0,4.0 1.5,1.25"),
)
add(
    "exact_mean_value_analysis_closed_network", "953", 4,
    "A closed single-class product-form queueing network has stations with visit_ratio and "
    "mean service_time; kind 'queue' is a single-server FCFS station and kind 'delay' is an "
    "infinite-server station. Run exact Mean Value Analysis for population 1 to 12: residence "
    "R_k = S_k*(1+Q_k(n-1)) at queues and S_k at delays, throughput X = n / sum(V_k*R_k), "
    "Q_k(n)=X*V_k*R_k, with Q_k(0)=0. Output one row per station in input order, evaluated at "
    "population 12, with keys station (string), residence_time (number R_k per visit), "
    "mean_customers (number Q_k) and utilisation (number X*V_k*S_k; for the delay station this "
    "is its mean number of busy servers).",
    "Recursive arrival-theorem solution of closed queueing networks.",
    table("station,kind,visit_ratio,service_time", "cpu,queue,5,0.04 disk1,queue,2,0.09 "
          "disk2,queue,1.5,0.11 net,queue,1,0.07 think,delay,1,1.8"),
)
add(
    "jackson_open_network_traffic_equations", "953", 5,
    "An open Jackson network has single-server nodes 1..5. Each row gives node, external Poisson "
    "arrival rate gamma, service rate mu and routing probabilities to1..to5 (the remainder of a "
    "row leaves the network). Solve the traffic equations lambda_j = gamma_j + sum_i lambda_i "
    "P_ij exactly, then treat every node as M/M/1. Output one row per node in numerical order "
    "with keys node (integer), throughput (number lambda), utilisation (number lambda/mu), "
    "mean_number (number rho/(1-rho)) and mean_sojourn_per_visit (number 1/(mu-lambda)).",
    "Product-form analysis of an open network with feedback.",
    table("node,gamma,mu,to1,to2,to3,to4,to5", "1,3,12,0,0.4,0.3,0,0 2,1,9,0.1,0,0,0.5,0.2 "
          "3,0.5,7,0,0.2,0,0.3,0.1 4,0,10,0.15,0,0,0,0.45 5,0.8,8,0,0,0.25,0,0"),
)
add(
    "wagner_whitin_dynamic_lot_sizing", "925", 1,
    "Rows give demand per period with a fixed setup_cost charged in every period with an order "
    "and a holding_cost per unit carried from one period to the next. Starting with zero "
    "inventory and with no shortages, find the minimum total setup plus holding cost plan "
    "(Wagner-Whitin); the optimum is unique. Output one row per ordering period in increasing "
    "order with keys period (integer), quantity (integer), covers_until (integer last period "
    "served) and cost (number: setup plus holding cost of that order).",
    "Exact dynamic program for time-varying deterministic demand.",
    table("period,demand,setup_cost,holding_cost", "1,69,206,1.3 2,29,206,1.3 3,36,206,1.3 "
          "4,61,206,1.3 5,61,206,1.3 6,26,206,1.3 7,34,206,1.3 8,67,206,1.3 9,45,206,1.3 "
          "10,67,206,1.3 11,79,206,1.3 12,56,206,1.3"),
)
add(
    "newsvendor_empirical_critical_fractile", "925", 2,
    "Each row is one historical daily demand for a product with unit price, cost and salvage "
    "value (constant per product). For each product take the empirical demand distribution and "
    "choose the order quantity Q as the smallest observed demand whose empirical CDF is at least "
    "the critical ratio (price-cost)/(price-salvage). Output one row per product in alphabetical "
    "order with keys product (string), critical_ratio (number), order_quantity (integer), "
    "expected_profit (number: mean over observed demands D of price*min(Q,D) + "
    "salvage*max(Q-D,0) - cost*Q) and expected_lost_sales (number: mean of max(D-Q,0)).",
    "Single-period stochastic inventory optimum from data.",
    "product,demand,price,cost,salvage\n" + "\n".join(
        f"{n},{d},{p},{c},{s}"
        for n, p, c, s, ds in [
            ("bagel", 3.5, 1.2, 0.3, [41, 55, 38, 62, 47, 51, 33, 70, 44, 58, 49]),
            ("cake", 18, 11, 4, [7, 12, 9, 4, 15, 10, 8, 13, 6, 11, 5]),
            ("paper", 2.0, 1.5, 0.1, [120, 95, 143, 108, 131, 88, 117, 150, 102, 126, 99]),
        ]
        for d in ds
    ),
)
add(
    "all_units_quantity_discount_order_size", "925", 1,
    "Each row is a price break of an item: ordering Q >= min_quantity (integer units) gives "
    "unit_price on all units, until the next break. Annual cost is demand*unit_price + "
    "demand*setup_cost/Q + holding_rate*unit_price*Q/2. For each item find the cost-minimising "
    "real-valued Q over all price ranges (a range's candidate is its EOQ sqrt(2*demand*"
    "setup_cost/(holding_rate*unit_price)) clipped to [min_quantity, next min_quantity]; a "
    "candidate clipped to the upper boundary may be ignored since the next range is cheaper). "
    "Output one row per item in alphabetical order with keys item (string), order_quantity "
    "(number), unit_price (number) and annual_cost (number).",
    "Piecewise EOQ optimisation under all-units discounts.",
    table("item,demand,setup_cost,holding_rate,min_quantity,unit_price",
          "bolt,12000,75,0.25,1,4.0 bolt,12000,75,0.25,1000,3.8 bolt,12000,75,0.25,2500,3.7 "
          "gear,3000,120,0.2,1,30 gear,3000,120,0.2,200,29.5 gear,3000,120,0.2,800,27 "
          "seal,50000,40,0.3,1,1.2 seal,50000,40,0.3,5000,1.15 seal,50000,40,0.3,20000,1.1"),
)
add(
    "zero_one_knapsack_capacity_values", "891", 1,
    "Each row is an item with integer weight and value, usable at most once. Solve the 0/1 "
    "knapsack problem exactly for capacities 50, 90 and 130. Output one row per capacity in "
    "increasing order with keys capacity (integer), best_value (integer), min_weight (integer: "
    "smallest total weight achieving best_value) and greedy_gap (integer: best_value minus the "
    "value of the greedy solution that scans items by decreasing value/weight, ties by smaller "
    "item number, and takes every item that still fits).",
    "Exact pseudo-polynomial dynamic program compared with density greedy.",
    table("item,weight,value", "1,23,92 2,31,57 3,29,49 4,44,68 5,53,60 6,38,43 7,63,67 "
          "8,17,41 9,11,24 10,27,52 11,35,71 12,19,29 13,41,83 14,13,22"),
)
add(
    "greedy_weighted_set_cover_harmonic", "891", 1,
    "Each row says that a set (with a positive cost, constant per set) contains an element. Run "
    "Chvatal's greedy weighted set cover: repeatedly pick the set minimising cost divided by the "
    "number of still uncovered elements it contains (ties: alphabetically smaller set) until "
    "all elements are covered. Output one row per picked set in pick order with keys step "
    "(integer from 1), set (string), newly_covered (integer), price_per_element (number) and "
    "cumulative_cost (number).",
    "Logarithmic-factor approximation for covering problems.",
    "set,cost,element\n" + "\n".join(
        f"{n},{c},{e}"
        for n, c, es in [
            ("s1", 7, [1, 2, 3, 4, 5]), ("s2", 4, [4, 6, 7]), ("s3", 9, [5, 8, 9, 10, 11, 12]),
            ("s4", 3, [1, 8]), ("s5", 6.5, [2, 6, 9, 13]), ("s6", 5, [10, 13, 14]),
            ("s7", 8, [3, 7, 11, 14, 15]), ("s8", 2.5, [12, 15]), ("s9", 11, [1, 6, 10, 12, 15]),
        ]
        for e in es
    ),
)

BALLOTS = table("count,ranking", "9,A>C>B>E>D 7,A>D>E>C>B 11,B>E>D>A>C 5,C>A>B>E>D "
                "10,C>A>E>B>D 3,C>B>A>D>E 8,D>C>E>B>A 6,E>B>A>D>C 4,B>D>C>E>A")
BALLOT_TEXT = (
    "Each row gives count voters sharing a complete strict ranking of candidates A-E (best "
    "first, separated by '>'). "
)
add(
    "schulze_beatpath_ranking", "885", 1,
    BALLOT_TEXT + "Apply the Schulze method with winning votes: d(x,y) is the number preferring "
    "x to y; a direct link x->y of strength d(x,y) exists only if d(x,y)>d(y,x); path strength "
    "is its weakest link and p(x,y) is the strongest path strength (0 if no path). x beats y if "
    "p(x,y)>p(y,x). Output one row per candidate ordered by decreasing number of candidates "
    "beaten (ties alphabetical) with keys candidate (string), beaten_count (integer) and "
    "total_path_strength (integer sum of p(x,y) over other y).",
    "Condorcet completion via widest paths.",
    BALLOTS,
)
add(
    "instant_runoff_vote_transfers", "885", 1,
    BALLOT_TEXT + "Count by instant-runoff voting: in each round every ballot counts for its "
    "highest-ranked remaining candidate; eliminate the candidate with the fewest votes (ties: "
    "alphabetically last is eliminated), and continue eliminating until one candidate remains. "
    "Output one row per elimination round in order with keys round (integer from 1), eliminated "
    "(string), eliminated_votes (integer), leader (string: most votes in that round, ties "
    "alphabetically first) and leader_votes (integer).",
    "Sequential elimination with preference transfer.",
    table("count,ranking", "14,A>C>B>D>E 12,B>D>A>E>C 9,C>E>D>B>A 8,D>C>E>A>B 6,E>D>C>B>A "
          "5,E>B>A>C>D 3,A>B>E>D>C"),
)
add(
    "kemeny_young_consensus_ranking", "885", 1,
    BALLOT_TEXT + "Compute the Kemeny-Young consensus: over all 120 orderings, maximise the sum "
    "over ordered pairs (x above y in the ordering) of the number of voters preferring x to y "
    "(ties between orderings: lexicographically smallest ordering). Output one row per candidate "
    "in consensus order with keys position (integer from 1), candidate (string), "
    "pairwise_support (integer: sum over candidates below it of voters preferring it to them) "
    "and total_score (integer score of the consensus, repeated on every row).",
    "Median ranking under Kendall tau distance.",
    BALLOTS,
)
add(
    "dhondt_highest_averages_apportionment", "885", 1,
    "Each row gives a district, a party and its votes. In each district allocate 11 seats by the "
    "D'Hondt method (quotients votes/(s+1); ties go to the alphabetically first party), with "
    "only parties reaching at least 5 percent of that district's votes eligible. Output one row "
    "per party in alphabetical order with keys party (string), seats (integer total over "
    "districts), vote_share (number: its fraction of all votes) and seat_share (number).",
    "Divisor apportionment with a legal threshold.",
    table("district,party,votes", "north,P,41200 north,Q,33800 north,R,12900 north,S,6100 "
          "north,T,3900 south,P,18700 south,Q,29500 south,R,21100 south,S,3300 south,T,9800 "
          "east,P,52300 east,Q,17600 east,R,8800 east,S,11900 east,T,4100"),
)
add(
    "shapley_shubik_weighted_voting_power", "875", 1,
    "Each row is a voter with an integer weight in a weighted majority game whose quota is the "
    "smallest integer strictly greater than half the total weight; a coalition wins if its "
    "weight reaches the quota. Compute each voter's Shapley-Shubik power index exactly (fraction "
    "of all orderings in which the voter is pivotal). Output one row per voter in input order "
    "with keys voter (string), weight (integer), power_index (number) and power_to_weight_ratio "
    "(number: power_index divided by weight share).",
    "Shapley value of a simple cooperative game.",
    table("voter,weight", "A,29 B,23 C,17 D,13 E,9 F,6 G,4 H,2"),
)
add(
    "iterated_strict_dominance_pure_nash", "875", 1,
    "Each row is one pure-strategy profile of a two-player game with payoffs u_row and u_col. "
    "First perform iterated elimination of strategies strictly dominated by another pure "
    "strategy (the surviving set does not depend on order). Then find the pure Nash equilibria "
    "of the reduced game. Output one row per surviving profile, sorted by row_strategy then "
    "col_strategy, with keys row_strategy (string), col_strategy (string), is_nash (integer 0 or "
    "1), row_regret (number: best row payoff against that column among survivors minus u_row) "
    "and col_regret (number, analogously).",
    "Rationalisability reduction followed by equilibrium search.",
    "row_strategy,col_strategy,u_row,u_col\n" + "\n".join(
        f"r{i+1},c{j+1},{a},{b}"
        for i, line in enumerate([
            [(7, 4), (2, 6), (5, 3), (1, 2)],
            [(4, 3), (8, 7), (3, 5), (0, 1)],
            [(3, 8), (1, 2), (6, 9), (2, 0)],
            [(2, 5), (1, 4), (2, 6), (9, 1)],
        ])
        for j, (a, b) in enumerate(line)
    ),
)
add(
    "gale_shapley_deferred_acceptance", "875", 3,
    "Each row gives an agent, its side (student or lab) and its complete strict preference list "
    "over the other side (best first, separated by '>'). Run student-proposing Gale-Shapley "
    "deferred acceptance with one position per lab. Output one row per student in alphabetical "
    "order with keys student (string), lab (string), student_rank (integer, 1 = first choice), "
    "lab_rank (integer rank of the student in the lab's list) and proposals_made (integer number "
    "of proposals that student made).",
    "Stable matching by deferred acceptance.",
    table("agent,side,preferences",
          "s1,student,L2>L1>L3>L4>L5>L6 s2,student,L2>L3>L1>L6>L4>L5 "
          "s3,student,L1>L2>L5>L3>L6>L4 s4,student,L3>L2>L4>L1>L5>L6 "
          "s5,student,L1>L3>L2>L5>L4>L6 s6,student,L2>L1>L6>L3>L5>L4 "
          "L1,lab,s4>s2>s6>s1>s5>s3 L2,lab,s3>s5>s4>s6>s1>s2 L3,lab,s1>s6>s5>s2>s3>s4 "
          "L4,lab,s2>s3>s1>s4>s6>s5 L5,lab,s6>s1>s4>s3>s2>s5 L6,lab,s5>s4>s3>s2>s1>s6"),
)
add(
    "vcg_position_auction_payments", "893", 1,
    "Rows list either advertising slots (kind 'slot', value = click-through rate) or bidders "
    "(kind 'bidder', value = bid per click). Allocate slots efficiently (highest bid to highest "
    "click rate, one slot per bidder) and charge Vickrey-Clarke-Groves total payments (the "
    "externality on other bidders' bid-weighted clicks). Output one row per winning bidder in "
    "slot order with keys bidder (string), click_rate (number), vcg_payment (number, total), "
    "vcg_price_per_click (number) and gsp_price_per_click (number: the next-highest bid).",
    "Truthful externality pricing contrasted with generalised second price.",
    table("kind,name,value", "slot,top,0.31 slot,second,0.22 slot,third,0.13 slot,fourth,0.07 "
          "bidder,ann,4.2 bidder,bo,6.8 bidder,cy,2.9 bidder,di,5.5 bidder,ed,1.7 "
          "bidder,fi,3.6 bidder,gu,0.9"),
)
add(
    "discounted_markov_decision_optimal_policy", "893", 3,
    "Each row gives a transition of a finite Markov decision process: state, action, next_state, "
    "probability and reward received on that transition. With discount factor 0.9, compute the "
    "exact optimal value function (fixed point of the Bellman optimality equation, converged to "
    "machine precision) and the optimal policy (ties: alphabetically first action). Output one "
    "row per state in alphabetical order with keys state (string), action (string), value "
    "(number) and advantage_gap (number: optimal action value minus the second-best action "
    "value in that state).",
    "Bellman optimality solution of a controlled Markov chain.",
    table("state,action,next_state,probability,reward",
          "good,run,good,0.7,10 good,run,worn,0.3,8 good,service,good,0.95,5 "
          "good,service,worn,0.05,5 worn,run,worn,0.6,7 worn,run,bad,0.4,4 "
          "worn,service,good,0.8,1 worn,service,worn,0.2,1 bad,run,bad,0.7,2 "
          "bad,run,failed,0.3,-1 bad,service,worn,0.75,-3 bad,service,bad,0.25,-3 "
          "failed,run,failed,1.0,-5 failed,service,failed,0.5,-6 failed,replace,good,1.0,-20 "
          "failed,run,bad,0.0,0 bad,replace,good,1.0,-14"),
)
add(
    "kemeny_constant_mean_first_passage", "976", 1,
    "Each row gives a transition probability of an irreducible Markov chain (missing pairs are "
    "0). Compute the stationary distribution pi, the mean first passage times m(i,j) for i!=j, "
    "and Kemeny's constant K = sum over j!=i of pi_j*m(i,j) (the same for every start i; "
    "excluding the return term). Output one row per state in numerical order with keys state "
    "(integer), stationary_probability (number), mean_return_time (number 1/pi), "
    "mean_passage_from_state_1 (number m(1,state), and 0 for state 1) and kemeny_constant "
    "(number, repeated).",
    "Fundamental-matrix invariants of an ergodic chain.",
    table("from_state,to_state,probability",
          "1,1,0.5 1,2,0.3 1,4,0.2 2,2,0.4 2,3,0.45 2,1,0.15 3,3,0.25 3,4,0.5 3,5,0.25 "
          "4,1,0.1 4,5,0.6 4,4,0.3 5,1,0.35 5,2,0.25 5,5,0.4"),
)
add(
    "huffman_optimal_prefix_code", "877", 4,
    "Each row is a symbol with its occurrence count. Build a binary Huffman code. Output one row "
    "with keys symbol_count (integer), total_encoded_bits (integer sum of count times code "
    "length), mean_code_length (number per symbol occurrence), entropy_bits (number, Shannon "
    "entropy of the count distribution, log base 2) and redundancy_bits (number: mean length "
    "minus entropy).",
    "Optimal prefix coding by greedy merging.",
    table("symbol,count", "e,127 t,91 a,82 o,75 i,70 n,67 s,63 h,61 r,60 d,43 l,40 c,28 u,27 "
          "m,24 w,23 f,22 g,20 y,19 p,18 b,15 v,10 k,8 j,2 x,1"),
)
add(
    "burrows_wheeler_run_length_transform", "877", 4,
    "Each row is a text of lowercase letters. For each, append the terminator '$' (sorting "
    "before all letters), form the Burrows-Wheeler transform from the sorted cyclic rotations, "
    "and count maximal runs of equal characters. Output one row per input in order with keys id "
    "(integer), bwt (string, including '$'), primary_index (integer, 0-based row of the sorted "
    "rotation equal to the terminated original), runs_before (integer runs in the terminated "
    "text) and runs_after (integer runs in the transform).",
    "Reversible block-sorting transform used in compression and indexing.",
    table("id,text", "1,mississippi 2,abracadabraabracadabra 3,thethemethenthere "
          "4,bananabandana 5,tobeornottobeortobeornot"),
)
add(
    "damerau_optimal_string_alignment_distance", "857", 1,
    "The columns query and word are two independent lists (not row pairs; empty cells are "
    "ignored): typed queries and dictionary words. For each query compute the "
    "optimal string alignment distance (unit-cost insertion, deletion, substitution and "
    "adjacent transposition, no substring edited twice) to every dictionary word, and plain "
    "Levenshtein distance too. Output one row per query in input order with keys query (string), "
    "best_word (string: minimum alignment distance, ties alphabetically first), distance "
    "(integer), levenshtein_to_best (integer) and candidates_at_minimum (integer).",
    "Edit distance with transpositions for spelling correction.",
    table("query,word", "bioolgy,biology chmeistry,chemistry pyhsics,physics mathmatics,"
          "mathematics georgaphy,geography ecnoomy,economy ,ecology ,geology ,geometry "
          ",astronomy staitstics,statistics ,statics ,biometry gelogy,"),
)
add(
    "smith_waterman_local_alignment_score", "886", 4,
    "Each row is a pair of strings. Compute the Smith-Waterman local alignment with match score "
    "+3, mismatch -2 and linear gap penalty -2 per gap symbol. Take the end cell as the maximum "
    "score cell with smallest i (position in first), then smallest j; trace back until a zero "
    "cell, preferring diagonal, then up (consumes first), then left. Output one row per pair "
    "with keys pair (integer), score (integer), end_first (integer 1-based), end_second "
    "(integer), aligned_columns (integer) and matches (integer).",
    "Local sequence alignment by dynamic programming.",
    table("pair,first,second", "1,turquoiseviolet,purplequiseolive 2,aquamarinecoral,"
          "marinacoralline 3,chartreusegreen,treasuregreed 4,lavendermagenta,vendormargin "
          "5,goldenrodyellow,oldrodmellow"),
)
add(
    "minimum_cost_transportation_plan", "20392", 1,
    "Each row is a shipping lane with its unit cost, the supply of its source and the demand of "
    "its target (total supply equals total demand). Solve the balanced transportation linear "
    "programme minimising total cost; the optimal plan is unique. Output one row per lane with "
    "positive flow, sorted by source then target, with keys source (string), target (string), "
    "flow (integer) and total_cost (integer cost of the whole plan, repeated).",
    "Classical transportation linear programme.",
    "source,target,unit_cost,supply,demand\n" + "\n".join(
        f"{s},{t},{c},{supply},{demand}"
        for s, supply, costs in [
            ("A", 35, [19, 30, 50, 12, 41]), ("B", 50, [70, 32, 40, 60, 23]),
            ("C", 42, [40, 11, 73, 20, 37]), ("D", 28, [55, 47, 14, 33, 65]),
        ]
        for t, demand, c in zip("VWXYZ", [30, 41, 27, 33, 24], costs)
    ),
)


def solve(matrix, rhs):
    n = len(rhs)
    a = [row[:] + [v] for row, v in zip(matrix, rhs)]
    for k in range(n):
        p = max(range(k, n), key=lambda i: abs(a[i][k]))
        a[k], a[p] = a[p], a[k]
        for i in range(n):
            if i != k and a[i][k]:
                f = a[i][k] / a[k][k]
                a[i] = [x - f * y for x, y in zip(a[i], a[k])]
    return [a[i][n] / a[i][i] for i in range(n)]


def ballots(rows):
    return [(int(r["count"]), r["ranking"].split(">")) for r in rows]


def pairwise(rows):
    d = Counter()
    for n, order in ballots(rows):
        for i, x in enumerate(order):
            for y in order[i + 1:]:
                d[x, y] += n
    return d, sorted(ballots(rows)[0][1])


def edit(a, b, swap):
    d = [[i + j if i * j == 0 else 0 for j in range(len(b) + 1)] for i in range(len(a) + 1)]
    for i in range(1, len(a) + 1):
        for j in range(1, len(b) + 1):
            d[i][j] = min(d[i-1][j] + 1, d[i][j-1] + 1, d[i-1][j-1] + (a[i-1] != b[j-1]))
            if swap and i > 1 and j > 1 and a[i-1] == b[j-2] and a[i-2] == b[j-1]:
                d[i][j] = min(d[i][j], d[i-2][j-2] + 1)
    return d[-1][-1]


def transport(supply, demand, cost, banned=None):
    flow = Counter()
    left_s, left_d = dict(supply), dict(demand)
    while any(left_s.values()):
        dist = {("s", s): 0 for s in supply if left_s[s]}
        prev = {}
        for _ in range(len(supply) + len(demand)):
            for (s, t), c in cost.items():
                u, v = ("s", s), ("t", t)
                if (s, t) != banned and u in dist and dist[u] + c < dist.get(v, 10**9):
                    dist[v], prev[v] = dist[u] + c, u
                if flow[s, t] and v in dist and dist[v] - c < dist.get(u, 10**9):
                    dist[u], prev[u] = dist[v] - c, v
        ends = [t for t in demand if left_d[t] and ("t", t) in dist]
        if not ends:
            return None, None
        end = min(ends, key=lambda t: dist["t", t])
        node, path = ("t", end), []
        while node in prev:
            path.append((prev[node], node))
            node = prev[node]
        amount = min([left_s[node[1]], left_d[end]]
                     + [flow[v[1], u[1]] for u, v in path if u[0] == "t"])
        for u, v in path:
            if u[0] == "s":
                flow[u[1], v[1]] += amount
            else:
                flow[v[1], u[1]] -= amount
        left_s[node[1]] -= amount
        left_d[end] -= amount
    return flow, sum(cost[k] * v for k, v in flow.items())


def reference(method, rows):
    if method == "johnson_two_machine_flowshop_makespan":
        jobs = [(int(r["job"]), int(r["m1"]), int(r["m2"])) for r in rows]
        order = sorted(jobs, key=lambda x: (0, x[1], x[0]) if x[1] < x[2] else (1, -x[2], x[0]))
        t1 = t2 = 0
        out = []
        for pos, (j, a, b) in enumerate(order, 1):
            t1 += a
            start = max(t1, t2)
            t2 = start + b
            out.append({"position": pos, "job": j, "start2": start, "finish2": t2})
        return out
    if method == "moore_hodgson_minimum_tardy_jobs":
        kept, late, total = [], [], 0
        for d, j, p in sorted((int(r["d"]), int(r["job"]), int(r["p"])) for r in rows):
            kept.append((p, j))
            total += p
            if total > d:
                worst = max(kept)
                kept.remove(worst)
                total -= worst[0]
                late.append(worst[1])
        return [{"on_time_count": len(kept), "late_count": len(late), "on_time_work": total,
                 "late_job_id_sum": sum(late)}]
    if method == "weighted_interval_scheduling_dynamic_program":
        jobs = sorted(tuple(int(r[k]) for k in ("end", "start", "request", "value"))
                      for r in rows)
        best = [(0, [])]
        for i, (_, start, _, value) in enumerate(jobs):
            p = sum(1 for j in jobs[:i] if j[0] <= start)
            take = (best[p][0] + value, best[p][1] + [jobs[i]])
            best.append(max(best[-1], take, key=lambda x: x[0]))
        total, out = 0, []
        for end, start, request, value in best[-1][1]:
            total += value
            out.append({"request": request, "start": start, "end": end,
                        "cumulative_value": total})
        return out
    if method == "critical_path_method_total_float":
        dur = {r["activity"]: int(r["duration"]) for r in rows}
        pre = {r["activity"]: [] if r["predecessors"] == "-" else r["predecessors"].split(";")
               for r in rows}
        es = {}
        for a in sorted(dur):
            es[a] = max((es[p] + dur[p] for p in pre[a]), default=0)
        end = max(es[a] + dur[a] for a in dur)
        succ = {a: [b for b in dur if a in pre[b]] for a in dur}
        ls = {}
        for a in sorted(dur, reverse=True):
            ls[a] = min((ls[b] for b in succ[a]), default=end) - dur[a]
        return [{"activity": a, "earliest_start": es[a], "latest_start": ls[a],
                 "total_float": ls[a] - es[a],
                 "free_float": min((es[b] for b in succ[a]), default=end) - es[a] - dur[a]}
                for a in sorted(dur)]
    if method == "longest_processing_time_parallel_machines":
        load, count = [0] * 4, [0] * 4
        for p, _ in sorted(((int(r["p"]), int(r["job"])) for r in rows),
                           key=lambda x: (-x[0], x[1])):
            m = load.index(min(load))
            load[m] += p
            count[m] += 1
        return [{"machine": m + 1, "job_count": count[m], "load": load[m],
                 "idle_before_makespan": max(load) - load[m]} for m in range(4)]
    if method == "round_robin_quantum_scheduling":
        info = {int(r["process"]): (int(r["arrival"]), int(r["burst"])) for r in rows}
        pending = sorted((a, p) for p, (a, _) in info.items())
        left = {p: b for p, (_, b) in info.items()}
        queue, first, done, t = [], {}, {}, 0
        while pending or queue:
            if not queue:
                t = max(t, pending[0][0])
            while pending and pending[0][0] <= t:
                queue.append(pending.pop(0)[1])
            p = queue.pop(0)
            first.setdefault(p, t)
            run = min(4, left[p])
            t += run
            left[p] -= run
            while pending and pending[0][0] <= t:
                queue.append(pending.pop(0)[1])
            if left[p]:
                queue.append(p)
            else:
                done[p] = t
        return [{"process": p, "completion": done[p], "waiting": done[p] - a - b,
                 "response": first[p] - a} for p, (a, b) in sorted(info.items())]
    if method == "erlang_c_staffing_level":
        out = []
        for r in rows:
            lam, mu, target = (float(r[k]) for k in
                               ("arrival_rate", "service_rate", "target_wait"))
            a, c, b = lam / mu, 0, 1.0
            while True:
                c += 1
                b = a * b / (c + a * b)
                if c * mu > lam:
                    prob = c * b / (c - a * (1 - b))
                    wq = prob / (c * mu - lam)
                    if wq <= target:
                        break
            out.append({"station": r["station"], "servers": c, "wait_probability": prob,
                        "mean_queue_length": lam * wq})
        return out
    if method == "lindley_recursion_single_server_waits":
        a = [float(r["interarrival"]) for r in rows]
        s = [float(r["service"]) for r in rows]
        w = [0.0]
        for n in range(1, len(rows)):
            w.append(max(0.0, w[-1] + s[n-1] - a[n]))
        return [{"mean_wait": fsum(w) / len(w), "max_wait": max(w),
                 "delayed_count": sum(x > 0 for x in w),
                 "busy_period_count": sum(x == 0 for x in w),
                 "utilisation": fsum(s) / (fsum(a) + w[-1] + s[-1])}]
    if method == "exact_mean_value_analysis_closed_network":
        st = [(r["station"], r["kind"], float(r["visit_ratio"]), float(r["service_time"]))
              for r in rows]
        q = [0.0] * len(st)
        for n in range(1, 13):
            res = [s * (1 + q[i]) if k == "queue" else s for i, (_, k, _, s) in enumerate(st)]
            x = n / fsum(v * res[i] for i, (_, _, v, _) in enumerate(st))
            q = [x * v * res[i] for i, (_, _, v, _) in enumerate(st)]
        return [{"station": name, "residence_time": res[i], "mean_customers": q[i],
                 "utilisation": x * v * s} for i, (name, _, v, s) in enumerate(st)]
    if method == "jackson_open_network_traffic_equations":
        n = len(rows)
        m = [[(i == j) - float(rows[i][f"to{j+1}"]) for i in range(n)] for j in range(n)]
        lam = solve(m, [float(r["gamma"]) for r in rows])
        out = []
        for r, x in zip(rows, lam):
            mu = float(r["mu"])
            out.append({"node": int(r["node"]), "throughput": x, "utilisation": x / mu,
                        "mean_number": x / (mu - x), "mean_sojourn_per_visit": 1 / (mu - x)})
        return out
    if method == "wagner_whitin_dynamic_lot_sizing":
        d = [int(r["demand"]) for r in rows]
        k, h = float(rows[0]["setup_cost"]), float(rows[0]["holding_cost"])
        best = [(0.0, [])]
        for t in range(1, len(d) + 1):
            options = []
            for j in range(1, t + 1):
                cost = k + h * sum((i - j) * d[i-1] for i in range(j, t + 1))
                row = {"period": j, "quantity": sum(d[j-1:t]), "covers_until": t, "cost": cost}
                options.append((best[j-1][0] + cost, best[j-1][1] + [row]))
            best.append(min(options, key=lambda x: x[0]))
        return best[-1][1]
    if method == "newsvendor_empirical_critical_fractile":
        out = []
        for name in sorted({r["product"] for r in rows}):
            sub = [r for r in rows if r["product"] == name]
            p, c, s = (float(sub[0][k]) for k in ("price", "cost", "salvage"))
            d = sorted(int(r["demand"]) for r in sub)
            ratio = (p - c) / (p - s)
            q = next(x for x in d if sum(y <= x for y in d) / len(d) >= ratio)
            out.append({"product": name, "critical_ratio": ratio, "order_quantity": q,
                        "expected_profit": fsum(p * min(q, x) + s * max(q - x, 0) - c * q
                                                for x in d) / len(d),
                        "expected_lost_sales": sum(max(x - q, 0) for x in d) / len(d)})
        return out
    if method == "all_units_quantity_discount_order_size":
        out = []
        for item in sorted({r["item"] for r in rows}):
            sub = sorted((r for r in rows if r["item"] == item),
                         key=lambda r: int(r["min_quantity"]))
            options = []
            for i, r in enumerate(sub):
                d, k, h = (float(r[x]) for x in ("demand", "setup_cost", "holding_rate"))
                price, low = float(r["unit_price"]), float(r["min_quantity"])
                q = max(low, (2 * d * k / (h * price)) ** 0.5)
                if i + 1 < len(sub) and q >= float(sub[i+1]["min_quantity"]):
                    continue
                options.append((d * price + d * k / q + h * price * q / 2, q, price))
            cost, q, price = min(options)
            out.append({"item": item, "order_quantity": q, "unit_price": price,
                        "annual_cost": cost})
        return out
    if method == "zero_one_knapsack_capacity_values":
        items = [(int(r["item"]), int(r["weight"]), int(r["value"])) for r in rows]
        out = []
        for cap in (50, 90, 130):
            best = {0: 0}
            for _, w, v in items:
                for used, value in list(best.items()):
                    if used + w <= cap and value + v > best.get(used + w, -1):
                        best[used + w] = value + v
            top = max(best.values())
            weight = value = 0
            for _, w, v in sorted(items, key=lambda x: (-Fraction(x[2], x[1]), x[0])):
                if weight + w <= cap:
                    weight += w
                    value += v
            out.append({"capacity": cap, "best_value": top,
                        "min_weight": min(w for w, v in best.items() if v == top),
                        "greedy_gap": top - value})
        return out
    if method == "greedy_weighted_set_cover_harmonic":
        sets, cost = {}, {}
        for r in rows:
            sets.setdefault(r["set"], set()).add(r["element"])
            cost[r["set"]] = float(r["cost"])
        left = set().union(*sets.values())
        total, out = 0.0, []
        while left:
            name = min((n for n in sets if sets[n] & left),
                       key=lambda n: (cost[n] / len(sets[n] & left), n))
            new = len(sets[name] & left)
            total += cost[name]
            left -= sets[name]
            out.append({"step": len(out) + 1, "set": name, "newly_covered": new,
                        "price_per_element": cost[name] / new, "cumulative_cost": total})
        return out
    if method == "schulze_beatpath_ranking":
        d, names = pairwise(rows)
        p = {(x, y): d[x, y] if d[x, y] > d[y, x] else 0 for x in names for y in names}
        for k in names:
            for i in names:
                for j in names:
                    if len({i, j, k}) == 3:
                        p[i, j] = max(p[i, j], min(p[i, k], p[k, j]))
        out = [{"candidate": x, "beaten_count": sum(p[x, y] > p[y, x] for y in names),
                "total_path_strength": sum(p[x, y] for y in names if y != x)} for x in names]
        return sorted(out, key=lambda r: (-r["beaten_count"], r["candidate"]))
    if method == "instant_runoff_vote_transfers":
        votes = ballots(rows)
        remaining = set(votes[0][1])
        out = []
        while len(remaining) > 1:
            tally = dict.fromkeys(sorted(remaining), 0)
            for n, order in votes:
                tally[next(c for c in order if c in remaining)] += n
            loser = min(sorted(tally, reverse=True), key=tally.get)
            leader = max(tally, key=tally.get)
            out.append({"round": len(out) + 1, "eliminated": loser,
                        "eliminated_votes": tally[loser], "leader": leader,
                        "leader_votes": tally[leader]})
            remaining.remove(loser)
        return out
    if method == "kemeny_young_consensus_ranking":
        d, names = pairwise(rows)

        def score(order):
            return sum(d[x, y] for i, x in enumerate(order) for y in order[i+1:])

        best = max(permutations(names), key=score)
        return [{"position": i + 1, "candidate": x,
                 "pairwise_support": sum(d[x, y] for y in best[i+1:]),
                 "total_score": score(best)} for i, x in enumerate(best)]
    if method == "dhondt_highest_averages_apportionment":
        parties = sorted({r["party"] for r in rows})
        seats, total = Counter(), Counter()
        for district in {r["district"] for r in rows}:
            v = {r["party"]: int(r["votes"]) for r in rows if r["district"] == district}
            ok = [p for p in sorted(v) if 20 * v[p] >= sum(v.values())]
            local = Counter()
            for _ in range(11):
                local[max(ok, key=lambda p: Fraction(v[p], local[p] + 1))] += 1
            seats.update(local)
            total.update(v)
        return [{"party": p, "seats": seats[p], "vote_share": total[p] / sum(total.values()),
                 "seat_share": seats[p] / sum(seats.values())} for p in parties]
    if method == "shapley_shubik_weighted_voting_power":
        w = [int(r["weight"]) for r in rows]
        n, quota = len(w), sum(w) // 2 + 1
        out = []
        for i, r in enumerate(rows):
            others = w[:i] + w[i+1:]
            count = 0
            for mask in range(1 << (n - 1)):
                members = [others[j] for j in range(n - 1) if mask >> j & 1]
                if quota - w[i] <= sum(members) < quota:
                    count += factorial(len(members)) * factorial(n - 1 - len(members))
            index = count / factorial(n)
            out.append({"voter": r["voter"], "weight": w[i], "power_index": index,
                        "power_to_weight_ratio": index * sum(w) / w[i]})
        return out
    if method == "iterated_strict_dominance_pure_nash":
        u = {(r["row_strategy"], r["col_strategy"]):
             (float(r["u_row"]), float(r["u_col"])) for r in rows}
        rs, cs = sorted({k[0] for k in u}), sorted({k[1] for k in u})
        changed = True
        while changed:
            changed = False
            for a in list(rs):
                if any(all(u[b, c][0] > u[a, c][0] for c in cs) for b in rs):
                    rs.remove(a)
                    changed = True
            for a in list(cs):
                if any(all(u[x, b][1] > u[x, a][1] for x in rs) for b in cs):
                    cs.remove(a)
                    changed = True
        out = []
        for a in rs:
            for b in cs:
                rr = max(u[x, b][0] for x in rs) - u[a, b][0]
                cr = max(u[a, y][1] for y in cs) - u[a, b][1]
                out.append({"row_strategy": a, "col_strategy": b,
                            "is_nash": int(rr == 0 and cr == 0), "row_regret": rr,
                            "col_regret": cr})
        return out
    if method == "gale_shapley_deferred_acceptance":
        pref = {r["agent"]: r["preferences"].split(">") for r in rows}
        students = sorted(r["agent"] for r in rows if r["side"] == "student")
        made, held, free = Counter(), {}, list(students)
        while free:
            s = free.pop(0)
            lab = pref[s][made[s]]
            made[s] += 1
            other = held.get(lab)
            if other is None:
                held[lab] = s
            elif pref[lab].index(s) < pref[lab].index(other):
                held[lab] = s
                free.append(other)
            else:
                free.append(s)
        match = {s: lab for lab, s in held.items()}
        return [{"student": s, "lab": match[s], "student_rank": pref[s].index(match[s]) + 1,
                 "lab_rank": pref[match[s]].index(s) + 1, "proposals_made": made[s]}
                for s in students]
    if method == "vcg_position_auction_payments":
        ctr = sorted((float(r["value"]) for r in rows if r["kind"] == "slot"), reverse=True)
        bids = sorted(((float(r["value"]), r["name"]) for r in rows if r["kind"] == "bidder"),
                      reverse=True)
        out = []
        for i, a in enumerate(ctr):
            pay = fsum(bids[j][0] * (ctr[j-1] - (ctr[j] if j < len(ctr) else 0))
                       for j in range(i + 1, len(ctr) + 1))
            out.append({"bidder": bids[i][1], "click_rate": a, "vcg_payment": pay,
                        "vcg_price_per_click": pay / a, "gsp_price_per_click": bids[i+1][0]})
        return out
    if method == "discounted_markov_decision_optimal_policy":
        model = {}
        for r in rows:
            model.setdefault(r["state"], {}).setdefault(r["action"], []).append(
                (r["next_state"], float(r["probability"]), float(r["reward"])))
        v = dict.fromkeys(model, 0.0)

        def q(s, a):
            return fsum(p * (rew + 0.9 * v[n]) for n, p, rew in model[s][a])

        for _ in range(500):
            v = {s: max(q(s, a) for a in model[s]) for s in model}
        out = []
        for s in sorted(model):
            ranked = sorted(sorted(model[s]), key=lambda a: -q(s, a))
            out.append({"state": s, "action": ranked[0], "value": v[s],
                        "advantage_gap": q(s, ranked[0]) - q(s, ranked[1])})
        return out
    if method == "kemeny_constant_mean_first_passage":
        p = {(int(r["from_state"]), int(r["to_state"])): float(r["probability"]) for r in rows}
        n = max(k[0] for k in p)
        ids = range(1, n + 1)
        m = [[(i == j) - p.get((i, j), 0.0) for i in ids] for j in ids]
        m[-1] = [1.0] * n
        pi = solve(m, [0.0] * (n - 1) + [1.0])

        def passage(target):
            other = [i for i in ids if i != target]
            h = solve([[(i == j) - p.get((i, j), 0.0) for j in other] for i in other],
                      [1.0] * len(other))
            return dict(zip(other, h))

        from1 = {j: passage(j).get(1, 0.0) for j in ids}
        k = fsum(pi[j-1] * from1[j] for j in ids)
        return [{"state": j, "stationary_probability": pi[j-1], "mean_return_time": 1 / pi[j-1],
                 "mean_passage_from_state_1": from1[j], "kemeny_constant": k} for j in ids]
    if method == "huffman_optimal_prefix_code":
        from math import log2
        counts = [int(r["count"]) for r in rows]
        heap, bits, total = sorted(counts), 0, sum(counts)
        while len(heap) > 1:
            merged = heap[0] + heap[1]
            bits += merged
            heap = sorted(heap[2:] + [merged])
        h = -fsum(c / total * log2(c / total) for c in counts)
        return [{"symbol_count": len(counts), "total_encoded_bits": bits,
                 "mean_code_length": bits / total, "entropy_bits": h,
                 "redundancy_bits": bits / total - h}]
    if method == "burrows_wheeler_run_length_transform":
        def runs(s):
            return 1 + sum(a != b for a, b in zip(s, s[1:]))

        out = []
        for r in rows:
            s = r["text"] + "$"
            rot = sorted(s[i:] + s[:i] for i in range(len(s)))
            bwt = "".join(x[-1] for x in rot)
            out.append({"id": int(r["id"]), "bwt": bwt, "primary_index": rot.index(s),
                        "runs_before": runs(s), "runs_after": runs(bwt)})
        return out
    if method == "damerau_optimal_string_alignment_distance":
        words = sorted({r["word"] for r in rows if r["word"]})
        out = []
        for query in (r["query"] for r in rows if r["query"]):
            d = {w: edit(query, w, True) for w in words}
            best = min(words, key=d.get)
            out.append({"query": query, "best_word": best, "distance": d[best],
                        "levenshtein_to_best": edit(query, best, False),
                        "candidates_at_minimum": sum(x == d[best] for x in d.values())})
        return out
    if method == "smith_waterman_local_alignment_score":
        out = []
        for r in rows:
            a, b = r["first"], r["second"]
            h = [[0] * (len(b) + 1) for _ in range(len(a) + 1)]
            best, bi, bj = 0, 0, 0
            for i in range(1, len(a) + 1):
                for j in range(1, len(b) + 1):
                    h[i][j] = max(0, h[i-1][j-1] + (3 if a[i-1] == b[j-1] else -2),
                                  h[i-1][j] - 2, h[i][j-1] - 2)
                    if h[i][j] > best:
                        best, bi, bj = h[i][j], i, j
            i, j, columns, matches = bi, bj, 0, 0
            while h[i][j]:
                columns += 1
                if h[i][j] == h[i-1][j-1] + (3 if a[i-1] == b[j-1] else -2):
                    matches += a[i-1] == b[j-1]
                    i, j = i - 1, j - 1
                elif h[i][j] == h[i-1][j] - 2:
                    i -= 1
                else:
                    j -= 1
            out.append({"pair": int(r["pair"]), "score": best, "end_first": bi,
                        "end_second": bj, "aligned_columns": columns, "matches": int(matches)})
        return out
    if method == "minimum_cost_transportation_plan":
        supply = {r["source"]: int(r["supply"]) for r in rows}
        demand = {r["target"]: int(r["demand"]) for r in rows}
        cost = {(r["source"], r["target"]): int(r["unit_cost"]) for r in rows}
        flow, total = transport(supply, demand, cost)
        for lane in [k for k, v in flow.items() if v]:
            other = transport(supply, demand, cost, lane)[1]
            if other is not None and other <= total:
                raise ValueError("Transportation optimum is not unique")
        return [{"source": s, "target": t, "flow": flow[s, t], "total_cost": total}
                for s, t in sorted(flow) if flow[s, t]]
    raise KeyError(method)
