# Primary-source reading notes — 16 November 2026

Facts below come from the indicated pages/sections. Hypotheses and proposals are
in RESEARCH_QUESTIONS.md and NOTEBOOK_PROTOCOL.md. Published results are not
represented as measurements reproduced by this group.

| Source | Inspected section | Relevant observation |
|---|---|---|
| [EPFL AI4Science](https://www.epfl.ch/labs/mlo/ml4science/) | Project introduction | Official program page; groups of three |
| [CS-433](https://www.epfl.ch/labs/mlo/machine-learning-cs-433/) | Special Announcements/calendar | Project 2 due 17 December; 2026 edition |
| [ML_course](https://github.com/epfml/ML_course/blob/main/README.md) | README blob ca79210a1255bf624b68a17a4c0e2eba66750796 | Official repository read remotely; local course clone untouched |
| [D3 paper](https://aclanthology.org/2026.emnlp-main.1501/) and [arXiv v1](https://arxiv.org/html/2604.27977v1) | Abstract, section 2.1 and beginning of 2.2 | AutoSDT precedes the available driver; synthetic-input filtering, execution/judging, planner/coder generation; published numbers are not our measurements |
| [D3 code](https://github.com/OSU-NLP-Group/D3-Gym/tree/5c981359b0e1cde597e7f1142bb8ddc7ea0c3cdb/workflow) | Driver, four stages, router/Bedrock and utilities | Contracts, path inconsistencies and validation limits in D3_WORKFLOW_AUDIT.md |
| [Samuel–Mietchen, GigaScience 2024](https://academic.oup.com/gigascience/article/doi/10.1093/gigascience/giad113/7516267) | Abstract Results; Methods/Pipeline, environment setup and Rerun (2023) | 27,271 notebooks, 10,388 installations, 1,203 clean executions, 879 identical outputs; separates 2021/2023 runs and describes Conda environments |
| [Samuel–Mietchen preprint 2023](https://arxiv.org/abs/2308.07333) | Abstract | Same count sequence; does not resolve Antonio's SQL definitions |
| [Zenodo 8226725](https://zenodo.org/records/8226725) | Description/files, API JSON, ZIP directory, full README and internal LICENSE header | Exact metadata in DATA_PROVENANCE.md and sources/zenodo_8226725.json; actual database not inspected |
| [Kohler ACL](https://aclanthology.org/2026.emnlp-main.433/) and [arXiv v1](https://arxiv.org/html/2604.21965v1) | Abstract, sections 3.1–3.4/4.1 and Table A1 | Targeted synthesis in KOHLER_NOTES.md |

Access limitations: PMC page https://pmc.ncbi.nlm.nih.gov/articles/PMC10783158/
presented a browser challenge; the article was read on the publisher site instead.
Zenodo DOI/API access failed in the web tool; authorized Python later retrieved
API metadata. The EPFL-linked projects/project2/project2_description.pdf returned
404; a Markdown attempt also returned 404 and connector search found no result.
The four-page requirement remains a project instruction, not a verified PDF claim.
Web ZIP preview failed; bounded HTTP Range inspection replaced it.

Official Codex documentation inspected:
[noninteractive mode](https://learn.chatgpt.com/docs/non-interactive-mode),
[AGENTS.md](https://learn.chatgpt.com/docs/agent-configuration/agents-md),
[security](https://learn.chatgpt.com/docs/agent-approvals-security), and
[WSL](https://learn.chatgpt.com/docs/windows/wsl). Local codex exec --help was read,
version 0.167.0-alpha.4.1. Documentation/CLI presence does not prove authentication,
model access or equivalence to Claude. No real codex exec session was launched.

## Current evidence refresh — 17 November 2026

Reopened D3 ACL/arXiv (now v4), HF pinned rows and public source tree; consulted
Samuel–Mietchen on PMC directly (earlier browser challenge no longer applies),
Zenodo metadata/directory, Apertus/CSCS official pages, and primary EvalPlus,
SWE-agent and contamination papers. Scope, accessed dates and implications are in
[BENCHMARK_METHODS](BENCHMARK_METHODS.md) and
[APERTUS_EVALUATION_PROTOCOL](APERTUS_EVALUATION_PROTOCOL.md).
No new model access or scientific performance claim follows from these readings.

## Corpus evidence update — 18 November 2026

The 16 November Zenodo note above is historical and was superseded after
approved local acquisition. The extracted database was inspected read-only;
integrity/schema receipts and aggregate SQL are recorded in the repository.
Observed archived flags reproduce 27,271 / 1,203 / 879, while the
`reason IS NULL` / `diff_count=0` alternative yields 1,287 / 947. An exploratory
six-repository-license-key filter yields 426 distinct candidates, partitioned
as 400 clean-identical and 26 timeout-marked. This does not establish that the
filter is Antonio's intended definition or that the records' contents can be
redistributed. No notebook was rerun and no new scientific experiment or model
evaluation was performed. See [the measured definitions](FUNNEL_ANALYSIS.md)
and [partition receipt](../reports/zenodo-20261118/exploratory-six-license-partition-v1.local.json).

## Session verification — 18 November 2026

Primary records for [D3-Gym](https://aclanthology.org/2026.emnlp-main.1501/),
[EvalPlus](https://arxiv.org/abs/2305.01210),
[SWE-agent](https://arxiv.org/abs/2405.15793), and
[Samuel and Mietchen](https://academic.oup.com/gigascience/article/doi/10.1093/gigascience/giad113/7516267)
were checked during preparation of the [current report](../reports/scientific_report.md).
They motivate evaluator adequacy, interface controls and explicit reproduction
criteria; none independently validates this pilot's labels or data rights.
The course PDF's deadline, page limit, ethics section and AI disclosure rules
were verified separately in the [handoff](SESSION_HANDOFF_20261118.md).
