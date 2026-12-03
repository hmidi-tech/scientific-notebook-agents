# Scientific Notebook Agents

**20 November 2026 · Supervisor checkpoint**
Mohamed Amine Hmidi · Mohamed Yebari · Omar Marouane Bensaid
Antonio Lopardo · University of Basel

- Can scientific benchmark outputs be verified independently?
- Three candidates: molecular coordinates, protein FASTA, temperature kriging.
- We have measured molecular-verifier results, held-out kriging predictions and
  archived notebook cohorts.

*Speaker notes.* Propose leading the paper with evaluator reliability. This
keeps the notebook-agent project objective and builds the measurement layer
needed before a blinded agent study.

---

# What the molecular evaluator missed

- **60 atoms** · independent reference RMSD **0.00051026 Å**.
- **21 frozen controls:** native evaluation accepts both positives and three
  of 17 authored negatives. Strict v1 accepts both positives and rejects all 17.
- The disagreements concern atom name, dangling connectivity and coordinate columns.

![Native and strict verifier acceptances](../reports/figures/final-20261118-v2/task95-acceptances.png)

*Speaker notes.* The count pertains to purposefully constructed controls.
Two additional native acceptances need scientific judgement. Ask the reviewer
to decide whether REMARK must be preserved and what local error is acceptable.

---

# What the other data show

- **Kriging:** pooled held-out RMSE **2.13 vs. 2.97** for latitude regression,
  across **493 stations**. Latitude regression wins in the southeast.
- **FASTA:** 204 headers without a reliable gene/isoform map. Hold this task.
- **Notebooks:** **27,271 → 1,203 → 879** under the archived bit flags. The
  alternative **1,287 → 947** includes **84 → 68** timeout-marked records.

![Archived notebook counts and timeout-marked records](../reports/figures/pilot-20261118-v2/zenodo-counts.png)

*Speaker notes.* Kriging is a separate project-owned scientific result.
Native Task 290 scoring, new notebook executions and blinded agents remain
NOT_RUN. The three pinned notebook sources inform feasibility.

---

# Decisions for the next experiment

1. Endorse the focus and nominate a reviewer for Task 95 controls and tolerances.
2. Keep Task 290 as a supporting result and hold Task 88 pending a gene map.
3. Confirm the Zenodo cohort SQL and whether the next pilot should prioritize
   one isolated notebook recovery or one authorized blinded agent attempt.

*Speaker notes.* Bring a decision on the input rights, candidate, available
isolation and model or compute budgets. The course submission deadline is
17 December 2026 at 16:00. Materials are prepared for discussion.

[Supervisor memo](../deliverables/final_2026/SUPERVISOR_MEMO.md) ·
[Review manuscript](../reports/scientific_report.pdf)
