# Scientific Notebook Agents · Supervisor checkpoint

**20 November 2026 · Prepared for Antonio Lopardo, University of Basel**
Mohamed Amine Hmidi, Mohamed Yebari and Omar Marouane Bensaid

We propose leading the course paper with **scientific evaluator reliability** and
using notebook reproducibility to motivate the evidence standards for a future
blinded agent study. A model score is hard to interpret until its evaluator can
distinguish a numerically plausible result from a valid scientific artifact.

**What we measured.** In the pinned molecular task, a 60-atom Decimal reference
agreed with an independent floating-point implementation to 0.00051026 Å RMSD.
The native evaluator accepted three of 17 authored negative controls involving
the atom name, connectivity, and coordinate field layout. Strict v1 rejected
all 17 negatives and accepted both positives. Two deliberately ambiguous
acceptances remain under review. The comparison quantifies behavior on this set
of controls. In geostatistics, our independent universal kriging method
reduced pooled held-out RMSE from 2.97 to 2.13 relative to latitude regression
on 493 stations, with worse RMSE in the southeast quadrant. Native scoring for
that task remains unmeasured. [Manuscript](../../reports/scientific_report.pdf)

**Notebook evidence.** Reanalysis confirms 27,271 archived notebooks, 1,203
clean finishes and 879 matching-output flags among those finishes. The alternate
missing-reason stage produces 1,287 and its zero-difference subset produces 947.
Those counts include 84 and 68 timeouts. Three inspected notebooks have
historical dependency, input or state blockers. Notebook recovery and blinded
agent benchmarking are **NOT_RUN**. [Cohort definitions](../../docs/FUNNEL_ANALYSIS.md)

**Decisions requested.**

- Endorse the evaluator-led narrative and nominate an independent reviewer for
  the three Task 95 defects and the REMARK and local-displacement decisions.
- Confirm whether the 426-notebook hypothesis matches the intended SQL,
  handling of timeouts and repository license scope.
- Choose the next bounded experiment. A rights-cleared notebook needs all of
  its inputs and a reviewed historical environment. A blinded agent trial
  needs a reviewed gold-free environment, rights, a model/harness choice and
  explicit budgets. We recommend retaining Task 290 as supporting evidence
  and holding Task 88 until a reliable gene map is available.

**Checkpoint materials.** Four slides, a compiled research manuscript and
the reproductions are linked from the [delivery index](README.md).
