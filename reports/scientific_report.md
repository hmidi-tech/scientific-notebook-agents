# Auditing Scientific Benchmark Evaluators with Real-Input Controls

Mohamed Amine Hmidi, Mohamed Yebari and Omar Marouane Bensaid
· EPFL CS-433 ML4Science, Autumn 2026
· Supervisor Antonio Lopardo, University of Basel

The [compiled manuscript](scientific_report.pdf) and its [LaTeX source](scientific_report.tex)
are the review copy. The [delivery index](../deliverables/final_2026/README.md)
links the evidence and reproductions.

- **Molecular evaluator audit.** The trusted Decimal reference achieves RMSD
  0.00051026 Å for 60 atoms. The native evaluator accepted two positive controls,
  three of 17 authored contract negatives, and two review-required cases. The
  independent strict v1 policy accepts both positives and rejects all 17 negatives.
  The disputed fields are atom identity, connectivity and fixed-width coordinates.
  [Frozen-artifact review](../docs/TASK95_SCIENTIFIC_REVIEW.md)
- **Independent kriging experiment.** Across 493 held-out station predictions,
  pooled RMSE is 2.13 for universal kriging, 2.97 for latitude-only regression
  and 3.32 for a training-mean baseline. The southeast result favors latitude
  regression. Task 88 is excluded from longest-isoform scoring pending a gene map.
  [Additional task evidence](../docs/ADDITIONAL_TASKS_INSPECTION.md)
- **Notebook metadata.** Read-only analysis reproduces 27,271 stored notebooks,
  1,203 clean finishes and 879 identical-output flags among them. Alternative
  cohorts of 1,287 and 947 include 84 and 68 timeout-marked records.
  [Funnel definitions](../docs/FUNNEL_ANALYSIS.md)

Human review and dataset rights remain open. Notebook recovery and blinded agent
scoring are **NOT_RUN**. The PDF includes an ethical-risk assessment and an
AI-tool disclosure.
