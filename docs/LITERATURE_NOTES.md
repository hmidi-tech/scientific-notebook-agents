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
