# Methodology recovery — why 114 happened and how to scale it (7 December 2026)

Mission priority #1: explain the gap between the historical 114 accepted tasks
(36 notebooks) and the latest SCITAS campaign (~4 static + 1 GPU-assisted
Stage-G candidate from 27 sources). Traced from the ledger, batch READMEs and
the synthesis source, cross-checked with the GitNexus graph index.

## How the 114 were actually produced (ledger `synthesis` field)

| Synthesis method | Accepted tasks | Autonomous? |
|---|---|---|
| **CURATOR_REVIEWED** | **81 (71%)** | No — a human read each notebook and hand-wrote a structured recipe |
| TEMPLATE_OR_SESSION | 14 | Partly — interactive curator session |
| SESSION_ASSISTED | 9 | No — interactive session |
| AUTOMATIC_TEMPLATE | 2 | Yes — deterministic static compiler |
| UNATTENDED_MODEL | 6 | **Yes — genuine LLM recipe authoring (Swiss AI / Codex)** |
| SOURCE_GROUNDED_EXTRACTION | 2 | Yes — POSEIDON-inspired, curator-reviewed |

Confirmed against batch READMEs: the largest batches (07/08/09, 62 tasks) state
*"No model inference was run; recipes are CURATOR_REVIEWED and oracle-checked."*

## The honest conclusion (no regression)

The SCITAS campaign did **not** regress. The historical high yield came
overwhelmingly from **human curator effort** (71% hand-authored recipes), which
by definition cannot run autonomously. The static compiler the campaign runs
reproduces only the `AUTOMATIC_TEMPLATE` path (2 of 114 historically) plus the
Kuma "select-closure" advisory — so ~4–5 candidates from 27 sources is exactly
what that deterministic path yields. The two pipelines are not comparable: one
was curator-driven, the other is the deterministic subset.

## What a curator recipe actually is (and how to automate it)

A recipe is structured JSON the factory executes deterministically against the
real data with an independent oracle:
`{template, columns, group, metric, cells, notebook_sha256, question, title,
domain, oracle_method, output_schema, inputs, output}`.

The human curator's only irreplaceable act is **reading a notebook and choosing
a meaningful computation, then writing that JSON**. That is precisely what
`zenodo_factory_synthesis.ModelBackend` does autonomously: it feeds a source's
static analysis + dataset schemas to an LLM (Swiss AI transport or Kuma local
model) and gets back the same structured recipe, labelled `UNATTENDED_MODEL`.
Every downstream gate (reference, independent oracle, Stage G evaluator, dedup,
Stage H) is unchanged.

**Recovery = run `ModelBackend` with Swiss AI/Kuma at scale over the acquired
notebooks, replacing the human curator for the recipe-writing step only.** This
is the AutoSDT "Adapt" step and the POSEIDON seed→task derivation, implemented
in our existing code — not a redesign.

## The real supply (already measured by mass-discovery)

- **384 candidate computations** identified across **154 unique acquired
  notebooks** (10 task types), one per AST-identified computation.
- **93 acquired notebooks carry scientific signals but have no recipe yet.**
- Only **14 of 154** notebooks have been converted to tasks so far.
- Rights: 12 auto-cleared (CC content), 7 content-licensed, 105 pending
  per-input data review, 20 no-license (confirmed remotely this session).

## Feasibility toward 1,000 / 10,000 (grounded)

- Empirical multiplier: 114 accepted / 36 productive notebooks = **3.17/nb**.
- To reach **1,000**: ~200–315 productive notebooks. We have 154 acquired with
  signals; converting the 93 un-recipe'd ones via model synthesis could yield
  roughly 93 × 2–4 ≈ **200–370 more candidates**, of which a fraction pass all
  gates. Reaching 1,000 therefore needs: (a) model recipe-authoring at scale,
  (b) clearing the 105 pending-rights sources, and (c) acquiring beyond 234
  toward the full 879 catalog.
- To reach **10,000**: ~2,000–3,150 productive notebooks — far beyond 879.
  Requires large-scale authorized acquisition (Omar's pipeline over and beyond
  the catalog). This is a data+rights throughput problem, not compute.

## The two levers that actually move the number

1. **Model recipe-authoring (Swiss AI + Kuma)** over the 93+ un-recipe'd
   notebooks — needs the Swiss AI key + token budget (Kuma already proven).
2. **Rights clearance + acquisition** — needs human/Omar review; the 105
   pending cannot be auto-cleared without risking license violations.

Compute is not the bottleneck. These two are.
