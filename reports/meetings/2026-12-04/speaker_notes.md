# Speaker notes — Scientific Notebook Agents progress

Meeting with Antonio Lopardo · 4 December 2026
EPFL CS-433 Machine Learning — ML4Science · Presenter: Mohamed Amine Hmidi
Branch `feat/zenodo-d3gym-batch`, latest delivered commit `dfe2723`.

Each slide targets roughly 60–90 seconds. Numbers below are traced to the
repository artifacts cited in each slide footer.

---

## Slide 1 — Contribution and place in the workflow (~75 s)

Our team turns public scientific notebooks into reproducible benchmark tasks,
and my piece sits in the middle. Omar recovers reproducible notebooks from the
Zenodo catalog; I convert them into standalone, reference-validated tasks; and
Simo turns those into D3-Gym tasks that a solver can be evaluated on.

My Notebook-to-Task Factory runs six stages. It acquires a source with its
provenance, slices the AST to isolate the computation being probed, builds a
recipe either from deterministic templates or by LLM synthesis, then attaches a
standalone gold program and an independent oracle. Every candidate is validated
in two isolated Docker runs before it is exported as `matched_tasks` for Simo.

Two design points: a task becomes reference-validated only after two isolated
Docker runs reproduce the oracle result, and data rights are checked separately
from code licences so an unlicensed input never enters a task. The selection and
slicing sequence follows AutoSDT, but the implementation is original and it feeds
directly into Simo's D3-Gym workflow.

---

## Slide 2 — 27 reference-validated candidates (~85 s)

These are measured results, not estimates. Starting from Omar's 879 historical
reproducible notebooks and 400 exploratory license matches, we acquired 125
sources in the Phase 2/3 state and produced 27 reference-validated candidate
artifacts across five batches: three in the pilot, then ten, nine, three and two,
cumulatively 3, 13, 22, 25, 27. Each accepted reference runs twice in
network-disabled Docker, matches an independent exact-rational oracle, and rejects
a SYNTHETIC negative control.

The table is a small paired probe, and I want to be careful about what it shows.
For notebooks 22642 and 22662 the full notebook fails on a dependency it never
reaches — sympy, then IPython — while the dependency slice runs and matches the
oracle on 300 and 15 values respectively. For 19519 both arms fail on missing
pandas, so that case is inconclusive. This is preliminary evidence from three
selected cases, not a population-level recovery estimate.

Separately, the pilot already demonstrated the full four-stage D3-Gym creation on
task 4083 with a reviewed evaluator that passed all eight controls. I am not
claiming that all 27 candidates are fully evaluated benchmark tasks — they are
reference-validated candidate artifacts.

---

## Slide 3 — Real LLM-assisted synthesis is demonstrated (~85 s)

Batch-04 is the first batch produced by a genuine unattended model. For a
previously unprocessed notebook, 5859, the fingeRNAt interaction table with about
ten thousand rows, the context — notebook cells and the dataset column schema, but
no gold program and no oracle — went through a Python ModelBackend to the Codex
CLI, using our existing ChatGPT authentication, model gpt-6.2-sol at medium
reasoning.

One call succeeded in about ten seconds. Across phases there were five recorded
attempts, including the earlier failures on an unsupported model name and a strict
schema. The model chose to summarize RNA–ligand contact distance grouped by
interaction type, producing two artifacts that together are one distinct
scientific computation family. We preserved the model's scientific choices and
only added mechanical plumbing plus a single cosmetic instruction fix. Four Docker
runs and 108 numerical comparisons gated the result.

So this is a working hybrid LLM-assisted synthesis proof of concept, not yet fully
intervention-free production. Next, I would scale synthesis across diverse,
rights-cleared notebooks and measure conversion yield; run Simo's Qwen and GLM
D3-Gym creation experiments with evaluator controls; and evaluate independent
blinded solvers to quantify reliability. The main limitations are dataset
eligibility, task diversity, model quota, an unverified isolation boundary, and
incomplete downstream evaluation.
