# Scientific Notebook Agents: task handoff

University of Basel, supervisor handoff of 10 December 2026.

**{{TASKS}} tasks.** Read the limitations before using the count: {{GROUPBY}} of
them form one group-by aggregation family, and {{OUTSIDE}} lie outside it. Some
newer tasks are flagged as possible duplicates (`DUPLICATE_FLAGS.md`).

| File | Content | May a solver see it? |
|---|---|---|
| `solver-inputs.zip` | Instruction, preview and datasets per task, opaque task IDs | Yes, one task at a time |
| `curator-PRIVATE.zip` | Verified union (`{{UNION}}`), reference outputs, evaluators, ID map | **No** |
| `production-kit-PRIVATE.zip` | Code, queue, 737-task parent checkpoint, pinned inputs, image recipe | **No** |
| `reports/` | Checkpoint verification reports | **No** |
| `evidence-ledger.PRIVATE.csv` | Per-task labels, family and verification status | **No** |
| `summary.json`, `release-checks.json`, `SHA256SUMS` | Counts, leak and secret scan, manifest | No |
| `DIVERSITY.md`, `LIMITATIONS.md` | Diversity analysis and known gaps | No |
| `DUPLICATE_FLAGS.md` | Task IDs suspected of overlap, and candidates held back | No |
| `REPRODUCE.md`, `D3GYM_INTEGRATION.md` | How to verify, extend and integrate | No |

Union SHA-256: `{{SHA}}`

Check the transfer with `sha256sum -c SHA256SUMS`.

## What was measured on this union

- Reference re-execution, twice in fresh network-less containers: {{REEXEC}}
- Evaluator controls (accept the reference, reject altered answers): {{CONTROLS}}
- Reproduction of previously archived outputs: {{ARCHIVE}}

These show that references run deterministically. They do **not** show that a
reference is scientifically correct.
