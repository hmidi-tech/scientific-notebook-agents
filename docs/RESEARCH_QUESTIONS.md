# Proposed research questions and hypotheses — not results

Central question: can diverse real-world scientific coding tasks be packaged into
secure, reproducible, independently verifiable environments suitable for evaluating
open language models such as Apertus? The model, harness, environment and verifier
are separate objects. See BENCHMARK_METHODS for the current pilot endpoints.


- RQ1: What fraction of a small approved D3 sample can a blinded solver complete?
  Distinguish authorship/execution/evaluation, model/version and budget.
- RQ2: Which version/attempt/join definitions explain the discrepancy between
  Antonio's funnel and the article? Investigate definitions before counts.
- RQ3: Does historically justified pinning recover baseline failures? Use paired
  comparisons, retain failures and do not select examples based on success.
- RQ4: Which code cells can become independent tasks after reviewing state and
  data dependencies? Do not count dependent cells as independent tasks.
- RQ5: Which tolerances reduce false rejection without increasing scientific false
  acceptance? Fix policies and negative examples before measurement.

Proposed measures include attempted, eligible and executed counts, evaluator
verdicts, failure causes, runtime, reruns and a verifier confusion matrix
against independent labels. Record model plausibility judgments separately
from independent annotations. See [current evidence](STATUS.md) and the
[recovery sampling proposal](NOTEBOOK_PROTOCOL.md).
