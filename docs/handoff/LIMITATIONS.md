# Known limitations and missing evidence

1. **Correctness is not established by re-execution.** Historical evidence per
   task: {{HISTORY}}. `UNVERIFIED` tasks carry the union label
   `REFERENCE_AND_EVALUATOR_VALIDATED`, but no per-task receipt was found in the
   latest report. `SAME_AUTHOR_ORACLE_RECORDED` means a second calculation by
   the same curator agent agreed; it is not independent human review.
2. **Redundancy.** {{GROUPBY}} tasks are group-by variants (see `DIVERSITY.md`).
3. **Evidence labels.** {{LABELS}}. `UNKNOWN` was left where no earlier record
   states whether the input is real or synthetic. Recovered labels cite their
   source report in the ledger.
4. **Evaluators.** `evaluation/*/eval_script.py` in the private archive was
   generated at handoff (relative tolerance 1e-8, absolute 1e-9, order
   sensitive). Instructions that permit another ordering or rounding may be
   rejected wrongly. Original evaluators, where present, remain in the union.
5. **Upstream D3-Gym creation workflow and independent model solving: NOT_RUN.**
6. **Licences.** Dataset terms are listed below as recorded; they were not all
   re-verified for this handoff. Source notebook code carries its own licences,
   including GPL and LGPL repositories; notices are in each task's
   `provenance.json`. Review them before any redistribution or training use.
7. **Opaque solver IDs** hide method names in folder names, but instructions and
   some wording still identify source notebooks. Public datasets are findable.

| Dataset licence | Tasks |
|---|---|
{{LICENSES}}

## Agent-written task packs

Tasks whose history is `SEPARATE_AGENT_ORACLE_RECORDED` were written by one model
agent (instruction and reference) and checked against an oracle written by a
second agent that saw only the instruction and data. This is stronger than a
same-author check, but both are language-model agents: shared misconceptions are
possible and no human has reviewed these tasks. Pack tasks with a synthetic input
are tied to the topic of a real notebook cell, not to the notebook's own data.
Published-data pack tasks reuse a few small datasets (iris, auto-mpg, Palmer
penguins) many times: methods differ, but the data are concentrated. Notebook
assignment for these tasks follows the dataset the notebook loads; the method
itself usually does not appear in that notebook.

## Source concentration and the 30-per-record cap

Source notebooks come from GitHub repositories. Counts at the 1,064-task union:
`pyviz/holoviews` 348, `mwaskom/seaborn` 310, `holoviz/panel` 112, four other
repositories 29, and 265 tasks whose notebook is not in the recovered archive
manifest. A Zenodo record is recorded for only 45 tasks (largest record: 30), so
the 30-per-record cap is **not verifiable** for the other 1,019. The
`task_zenodo_` prefix is a naming convention, not evidence of a record.

## Sources that could not be recovered

The original complete notebook archive and four acquisition directories were not
found in the searched copies. See
`deliverables/diversified-source-recovery-20261210/` in the repository.
