# Scientific diversity analysis

## Headline

| Measure | Value |
|---|---|
| Tasks | {{TASKS}} |
| Group-by aggregation family (potentially redundant) | {{GROUPBY}} |
| Tasks outside that family | {{OUTSIDE}} |
| Distinct reference programs (byte level) | {{PROGRAMS}} |
| Tasks sharing the most common program | {{LARGEST}} |
| Source notebooks | {{NOTEBOOKS}} |

Family counts: {{FAMILIES}}

## The group-by family

These tasks differ by input columns, grouping keys and requested summary
statistics. They have {{INPUTS}} distinct inputs and {{PAIRS}} distinct
(input, grouping) pairs; the largest such cluster holds {{CLUSTER}} variants.
They are kept unchanged in the historical union. For training or benchmarking,
we recommend capping or down-weighting them with the `diversity_family` column
of the evidence ledger, and reporting results with and without them.

A distinct instruction or computation hash is not evidence of a distinct
scientific method.

## Other families

`NAMED_METHOD_SHARED_DISPATCHER` tasks name a method but share a program file
with at least nine other tasks. The file dispatches to different calculations,
so sharing alone is not redundancy. These tasks were not re-reviewed pairwise
for this handoff, so related pairs may remain.

## Semantic review of the latest candidates

Rejected as duplicates:

{{REJECTED}}

Accepted with a recorded difference from the nearest tasks:

{{ACCEPTED}}

New candidates now pass `scripts/method_overlap.py`: a method in an already
covered family is held back until a relation review is recorded. The family
patterns are a heuristic, and cannot detect every equivalence.
