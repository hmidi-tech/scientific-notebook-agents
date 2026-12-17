# Datasheet: 1,064-task notebook-grounded scientific coding union

Structure follows *Datasheets for Datasets* (Gebru et al., CACM 2021). Counts
were recomputed on 16 December 2026 from the handoff ledger and union
(`paper/data/union_metrics.json`) unless marked as historical.

## Motivation

- **Purpose.** Tasks for training and evaluating scientific coding agents:
  each task asks for a computation on scientific data, with an executable
  reference and an automatic evaluator.
- **Creators.** The three student authors (EPFL CS-433, Fall 2026), supervised
  by Antonio Lopardo (University of Basel). Many instructions, references and
  oracles were written by LLM coding agents under the authors' direction.
- **Funding.** None specific; course project.

## Composition

| Item | Value |
|---|---|
| Tasks | 1,064 (union archive SHA-256 `b9e3a284ecff43e29d855b69fc1577550316460b9685a53d23f49462072e0cf6`) |
| Per task | `task_instruction.txt`, `benchmark/datasets/*`, `input_preview.txt`, `gold_program.py`, `computation.json` (1,062), `provenance.json`; evaluator and gold output in the curator archive |
| Families | Group-by aggregation 414; named method 472; named method with shared dispatcher 178 |
| Distinct units | 1,064 instructions; 425 reference programs; 89 program skeletons; 353 input datasets; 208 source notebooks |
| Input origin labels | REAL 822, SYNTHETIC 162, UNKNOWN 80 |
| Analysis origin (recorded for 548) | New analysis of published data 398; synthetic analysis of a notebook topic 81; published network data 28; other 41; not recorded 516 |
| Output | One JSON file per task (usually `pred_results/result.json`) |

A task count is not a count of scientific methods. The 414 group-by tasks run
five programs (the largest serves 371 tasks with 285 statistic sets), and one
dispatcher skeleton serves 24 different methods. Differently named methods can
be mathematically related: a model audit flagged 19 possible overlaps
(`docs/handoff/DUPLICATE_FLAGS.md`), 15 of which lie in different program
skeletons. Structural units are proxies, not semantic counts
(`paper/data/robustness.json`). All tasks share one byte-identical evaluator.

Most named-method tasks are new analyses of published data, or synthetic
experiments tied to a notebook's topic. They are not reproductions of notebook
cells. Source notebooks come mainly from a few GitHub repositories
(`pyviz/holoviews` 348, `mwaskom/seaborn` 310, `holoviz/panel` 112; historical
count from `LIMITATIONS.md`).

## Collection and processing

- **Sources.** Public notebooks at pinned commits, including notebooks catalogued
  by Samuel and Mietchen (GigaScience 2024; Zenodo 8226725), and the public
  datasets they load. Inputs are pinned by URL and SHA-256.
- **Construction.** Template generators and named-method task packs (see
  `docs/SCIENTIFIC_TASK_FACTORY.md`). In packs, one agent wrote the instruction
  and reference and a second agent wrote an oracle from the instruction and data
  only. A reviewer agent and a rule-based overlap gate filtered candidates.
  Of 426 candidates in the integrated packs, 281 were accepted, 128 rejected
  (83 weak source link, 29 duplicated method, 16 trivial or other), 14 held and
  3 failed validation.
- **Caps.** At most 10 tasks per notebook ID and per notebook hash, and at most
  30 per identified Zenodo record. These are team choices. Only 45 tasks have a
  recorded Zenodo record, so the record cap cannot be checked for the other
  1,019. Four tasks lack a notebook hash.

## Validation and known quality

| Evidence | Tasks | Status |
|---|---|---|
| Reference re-executed twice with identical output | 1,064 | historical log |
| Evaluator controls passed | 1,064 | historical log |
| Matches a previously stored pipeline output (371 pack validation references, 17 earlier oracle or evaluation files; never an original notebook output) | 388 (676 have none stored) | historical log; kinds recomputed 16 Dec |
| Separate-agent oracle / same-author oracle / archived receipt / none | 281 / 90 / 26 / 667 | historical log |
| Stratified sample of 60 (20 per family): two sandboxed runs equal the frozen gold output; 11 derived control types as expected | 60 / 60 (group-by sample covers 3 programs, dispatcher sample 9) | measured 16 Dec |
| Independent solver on the union; upstream D3-Gym workflow | — | NOT_RUN |

Re-execution and evaluator controls show determinism and evaluator behaviour,
not scientific correctness. No human expert reviewed the task packs; the
duplicate decisions and their provisional relationship classes are listed for
author review in `docs/AUTHOR_REVIEW_SHEET.md`.

## Related collections

The union overlaps with other team collections at different validation stages:
the 2,025-task curator archive; the 1,958 D3-Gym creations derived from it
(1,481 NOAA and 477 Zenodo tasks; they share 10 instructions and 5 reference
programs with the union); the 114-task factory ledger; and Omar's 157-task
curated set. Our supervisor ran a lab-scale pipeline on University of Basel
infrastructure and released it as Coding4Science RLVR
(<https://huggingface.co/datasets/AntonioLopardo/coding4science-rl>): 14,140
validated tasks from 6,155 permissively licensed repositories. Its card reports
that multi-turn Dr.GRPO training of Qwen3-8B improved SciCode Sub@1 from 21.53%
to 25.77% (supervisor-reported; overlap with the union not established). As of
17 December 2026 the task registry and data shards were still being uploaded;
the code is Apache-2.0 and tasks keep their upstream licenses. Never add these sizes.

The 1,958 creations are a cautionary baseline: they contain 111 reference
programs and 30 program skeletons, and 528 of their generated evaluator files
(27.0%) are model prose or tool-call text rather than code, although all four
creation stages were recorded as passed (`paper/data/creation_audit.json`).

## Uses

- **Intended.** Research on task generation, evaluator design and, after
  review, training or evaluation of scientific coding agents.
- **Not intended.** Claims about scientific validity of individual results;
  training or redistribution before rights review; giving any curator file to a
  solver.
- **Training eligibility** is separate from execution status. Exclude tasks with
  `UNKNOWN` dataset license (17) or input origin (80) until reviewed; check code
  licenses (some source repositories are GPL or LGPL) and dataset terms
  separately.

## Rights

Three kinds of rights are kept apart and must each be checked:

- **Repository code.** No software license has been chosen yet; until the
  authors choose one, default copyright applies and reuse needs their consent.
- **Source code of the notebooks and repositories** that tasks are grounded in.
  Each keeps its own license, recorded per task where known; some are GPL or
  LGPL, which matters if reference programs derived from them are redistributed.
- **Datasets.** Each keeps its own terms, recorded per task in
  `provenance.json`. A recorded license is a statement copied from the source,
  not a verified permission; 17 tasks have an `UNKNOWN` dataset license.
- The paper uses the unmodified IEEEtran class from the course template, which
  is distributed under the LaTeX Project Public License.

## Distribution and maintenance

- The union, curator archive and production kit are private and shared with
  authorized mentors and graders on request. The solver archive holds only
  instructions, inputs and previews under opaque IDs.
- Instructions and some wording can still identify source notebooks, and the
  public datasets can be found. Pretraining contamination cannot be excluded.
- Maintainers: the authors. Corrections are recorded as new, separately named
  artifacts; historical receipts are not edited.
