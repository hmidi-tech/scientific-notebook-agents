# Kohler et al. — targeted reading and comparison

Sources: [ACL EMNLP 2026](https://aclanthology.org/2026.emnlp-main.433/) and
[arXiv 2604.21965v1](https://arxiv.org/html/2604.21965v1), consulted 16 November 2026.
Sections 3.1–3.4 describe methods/data extraction, blinded tables, isolated
reimplementation, numeric comparison and error attribution. The solver receives
neither original code, results nor PDF. Section 4.1/A1 describes a final sample
of 48 I4Replication papers with human-verified reproducibility. Section 3.3 compares
table values, signs and deviations; 3.4 separates data/method issues from
extraction/agent errors. Leakage auditing is distinct from correctness judging.
These protocols were read, not reproduced here.

| Unit | Kohler protocol | Our proposed experiment |
|---|---|---|
| Cell | Numeric result-table cell | Jupyter code cell and dependencies |
| Solver input | Blinded methods and original data | Approved instruction/datasets/previews |
| Evaluation | Structured reference comparison | Prevalidated numeric policy and verifier |

Before 17 December, propose a small licensed notebook sample, manual review and
exact/tolerant comparisons. Access and rights for each social-science package
remain unverified; none has been retrieved or redistributed. This note does not
claim a complete appendix reading or reimplementation.
