# Reproducibility guide

This guide lists what can be reproduced, with which inputs and commands, and
what remains unverified. Commands are run from the repository root.

## Environment used for the reported results

| Item | Value |
|---|---|
| OS | Linux (WSL2, kernel 6.18), x86-64 |
| Python | 3.12.14 (conda environment `ml26`); package versions in `requirements.txt` |
| Docker | 29.9.3, seccomp default profile |
| Sandbox image | `sna-sci:v3`, ID `sha256:60b4f5f9c6775654cf80585c199b7efbbf9d43020742e3c279d3bde85265bd51` (local build: Python 3.12.14 with NumPy, SciPy, pandas, scikit-learn, Matplotlib and others). Not published; recipe in `docker/sna-sci.Dockerfile` (a rebuild gets another ID and was not run here). The two examples need only Python: they pass with the stock `python:3.12` image pinned in `scripts/zenodo_d3_batch.py`. |
| TeX | TeX Live with `latexmk`, `pdflatex`, BibTeX; template class `paper/IEEEtran.cls` from the official course example |

On the development machine, a bare `python` resolves to a different base
interpreter. Use the project environment's interpreter explicitly.

## Evidence statuses

| Status | Meaning |
|---|---|
| `MEASURED_IN_THIS_RUN` | Recomputed on 16 December 2026 by a script in this repository; output in `paper/data/` |
| `REPORTED_IN_HISTORICAL_LOG` | Read from an earlier receipt or report (for example the handoff `summary.json` or `reports/final-acceptance.json`); not re-run |
| `SUPERVISOR_REPORTED` | Communicated by the supervisor (for example the Coding4Science RLVR dataset card: 14,140 tasks and the Qwen3-8B Dr.GRPO results); not audited by us |
| `NOT_RUN` | No experiment was performed; never counted as a pass or a zero |

## Level 1: public reproduction (no private data)

```bash
python -m pip install -r requirements.txt && python -m pip install -e .
python scripts/preflight.py
python -m pytest -q
ruff check src tests scripts examples experiments/synthetic_solution
bash examples/real_task.sh                  # REAL task (notebook 4083); add --docker-image sna-sci:v3
bash examples/quickstart.sh                 # add --docker-image <image> for the sandbox (python:3.12-slim suffices)
python scripts/paper_figures.py             # paper/figures/*.pdf, paper/generated/numbers.tex
(cd paper && latexmk -pdf -interaction=nonstopmode main.tex)
```

Expected results on 16 December 2026: `pytest` reports 0 failures (see the test
log below); the real task prints `REAL TASK task_zenodo_4083 PASS` (inputs match
the manifest, two identical runs equal to the recorded output hash `a0bee2f9...`,
agreement with the exact oracle and with the notebook's printed
`PRC = 0.47 +/- 0.01  ROC = 0.79 +/- 0.00`, 12/12 evaluator controls as expected); the quickstart prints `QUICKSTART PASS` with every applicable control as
expected (10/10 and 11/11 for the two SYNTHETIC tasks); `paper_figures.py` regenerates `numbers.tex` byte for byte (CI checks this
with `git diff --exit-code`).

## Level 2: corpus statistics from the private handoff

The handoff archive is given to authorized graders and mentors by the team on
request. It is not in Git, because it contains reference programs and gold
outputs.

```bash
mkdir -p .local/handoff && cd .local/handoff
sha256sum SNA-handoff-1064-tasks-20261210.zip
# ae4a0de28cac8d278073b9acb91b02a6d666c3b8a3140db1288605d233b0eff3
unzip -q SNA-handoff-1064-tasks-20261210.zip && cd SNA-handoff-1064
sha256sum -c SHA256SUMS                         # 46 entries
mkdir curator && cd curator && unzip -q ../curator-PRIVATE.zip
sha256sum 1064-task-diversified-union.zip
# b9e3a284ecff43e29d855b69fc1577550316460b9685a53d23f49462072e0cf6
mkdir union && unzip -q 1064-task-diversified-union.zip -d union
cd ../../../..
H=.local/handoff/SNA-handoff-1064
python scripts/paper_union_audit.py --handoff $H --union $H/curator/union \
    --union-zip $H/curator/1064-task-diversified-union.zip
python scripts/paper_sandbox_audit.py --handoff $H --curator $H/curator \
    --image <local image with Python 3> --per-family 20 --seed 20261216
python scripts/paper_figures.py
```

`.local/` is ignored by Git. Before extracting, check that no member is absolute,
contains `..` or is a symbolic link. This was checked for the outer archive and
all three inner archives on 16 December. The audit reads only the ledger, the
task directories and the tracked pack specifications. It writes aggregates only.
The sandbox audit executes the team's reference programs and the frozen
evaluators in containers with `--network none --read-only --user 65534:65534
--cap-drop ALL --security-opt no-new-privileges --cpus 1 --memory 1g
--pids-limit 128 --tmpfs /tmp`. It stores task IDs and verdicts only, no gold values or output hashes.

Design choices and seeds:

- Rarefaction: 2,000 subsamples per budget, seed 42, budgets 25 to 400. Bands
  are subsampling quantiles, not population confidence intervals. The analytical
  expectation (Hurlbert 1971) and variance (Heck et al. 1975) are recomputed by
  `scripts/paper_figures.py` from `paper/data/abundances.json` into
  `paper/generated/rarefaction_check.csv`; the largest gap to the Monte Carlo
  mean is 0.25 distinct units.
- Matched-source comparison: both pools restricted to the 40 source notebooks
  they share (190 and 196 tasks), budgets up to 190, same seed.
- Sandbox sample: 20 tasks per diversity family (3 families), seed 20261216,
  drawn from all 1,064 ledger rows sorted by task ID, without regard to
  outcomes. Tasks share reference programs (3 distinct in the group-by sample,
  9 in the dispatcher sample) and one evaluator, so the Wilson interval and the
  exact per-family bound assume an independence that does not hold; they are
  descriptive only. Relative-tolerance controls use a value with |v| >= 1e-3;
  absolute offsets test values near zero.
- Same-pool filter comparison: the 18 task packs that entered the union. Pack
  `a01_acquired` is `NOT_VALIDATED` and `s05_algorithms` was not integrated.
  Together with the 30 `s05` candidates, the 426 candidates match the
  historical count of 456. A survivorship check over all 20 packs (469
  candidates, adding the 13 unvalidated `a01` candidates) is stored in
  `paper/data/robustness.json`.

## Level 2b: the 1,958-task D3-Gym creation export

The export of the team's two D3-Gym creation runs is private curator material
(reference programs, gold outputs and generated evaluators). Graders can obtain
`d3_creation_1958_combined.zip` (364,857,597 bytes, SHA-256
`2737967b4d244a24be82ab67114d9fdf7973fba416eb4c230f5ffa5b5e367dfb`) from the
team. Both scripts verify this hash before reading it.

```bash
python scripts/paper_creation_audit.py --creation-zip <zip> \
    --handoff .local/handoff/SNA-handoff-1064 --union .local/handoff/SNA-handoff-1064/curator/union
python scripts/paper_creation_evaluators.py --creation-zip <zip> --image sna-sci:v3
```

The audit (about 20 s) reads the archive with `zipfile` and parses programs
with `ast`; it executes nothing and writes `paper/data/creation_audit.json`.
The evaluator check (about 4 min) draws 20 tasks per source with seed 20261216
and runs each generated evaluator, which is untrusted model-written code, only
inside the Docker sandbox, on four controls (correct output, wrong value,
missing file, malformed JSON). It writes `paper/data/creation_evaluators.json`
(task IDs and verdicts only). Measured on 16 December 2026: 1,958 tasks, 111
programs, 30 skeletons, 528 evaluator files that are not Python; 66 of the 100
sampled evaluators were correct on all four controls, all 33 non-code files
crashed and one executable evaluator rejected the correct output. The sample
has 20 tasks per source while the sources hold 306, 684, 491, 371 and 106
tasks, so the unweighted 66% (Wilson 56.3-74.5%) describes the sample. Weighting
each source by its size gives 69.4% (95% CI 59.9-78.9%, finite-population
correction), computed in `scripts/paper_figures.py`. The NOAA tasks of one
variable share a reference program, but each evaluator was generated separately
(1,953 distinct files), so treating evaluators as independent is closer to the
truth here than in the union sandbox sample.

The 14,140-task lab-scale release by our supervisor is public at
<https://huggingface.co/datasets/AntonioLopardo/coding4science-rl>; on 17
December 2026 its data files were still being uploaded. Its training results
cannot be reproduced from this repository.

## Seeded random task sample (any seed)

The simplest route needs only the archive file, Docker and the `sna-sci:v3`
image (`docker build -t sna-sci:v3 -f docker/sna-sci.Dockerfile docker/`):

```bash
bash examples/check_random_tasks.sh --archive "/path/to/SNA-handoff-1064-tasks-20261210.zip" \
    --seed 42 --per-family 2
```

It verifies the archive SHA-256, all 46 entries of its `SHA256SUMS` and the
inner task archive's hash; rejects members with absolute paths, `..` or
symbolic links; extracts only the ledger, evaluators and task folders to
`.local/handoff-cache/`; and calls `run_audit` in `scripts/paper_sandbox_audit.py`
(the same code that produced the 60-task audit; `--seed 20261216 --per-family 20`
selects the same 60 tasks). Selection uses the ledger sorted by task ID and never
looks at outcomes. The receipt (`.local/random_check/<time>-seed<S>-n<N>/receipt.json`)
holds task IDs and verdicts, no reference values or output hashes. Exit codes:
0 all checks passed, 1 a task or control failed, 2 a prerequisite or integrity
check failed.

Measured on 16 December 2026: seed 42, 2 per family: 6/6 tasks passed (14 s
including verification and first extraction; a repeat selected the same 6
tasks and passed in 9 s); seed 2026, 5 per family: 15/15 passed (25 s). A wrong
or truncated archive, a missing file or image, and invalid arguments stop with
exit code 2 and a message.

## Solver results (curator run records)

`scripts/paper_solver_summary.py --runs <curator>/experiments/runs [--output F]` reads the
Stage H `solver-state.json` files written by `scripts/zenodo_factory_solver.py`
and writes aggregates to `paper/data/solver_summary.json`. The run records stay
in curator storage because their workspaces contain task data. Result on
16 December 2026 (`MEASURED_FROM_RECORDS`): 117 tasks attempted from 36
notebooks (8 duplicate `PREPARED` records ignored, 5 fixture records dropped),
116 solved at the first attempt, one task wrong twice (later invalidated);
Wilson 95% 95.3-99.8% (assumes independent tasks). The script also stores a
bootstrap over notebooks (97.3-100%, 10,000 draws, seed 42), but the report does
not use it: only one of 36 notebooks has a failure, so the percentile bootstrap
is unreliable this close to 100%; median 16,238 tokens and 27 s per attempt; Codex CLI with the account
default model and medium reasoning. Five validated ledger tasks were never
attempted. Acceptance required a solve, so these rates are not a benchmark. No
open-weight model was evaluated as a solver (`NOT_RUN`).

## Level 3: rebuilding the corpus

Rebuilding the union needs the private production kit, Docker and many hours. A
replay on the producing machine reached 1,039 of 1,043 tasks. Two tasks were
imported from another checkout, and two others predate the overlap gate and are
now held by it. A replay of the later waves, or on another machine, is
`NOT_RUN`. See [`handoff/REPRODUCE.md`](handoff/REPRODUCE.md) and
[`SCIENTIFIC_TASK_FACTORY.md`](SCIENTIFIC_TASK_FACTORY.md). Several historical
generators need archives that were not recovered and are not reproducible from
a clean clone.

## Test and lint record (16 December 2026, `ml26`, Python 3.12.14)

| Check | Baseline `9cf8880` | This version |
|---|---|---|
| `pytest -q` | 665 passed, 66 skipped, 3 failed | 703 passed, 66 skipped, 0 failed (702 at commit `44ccb48`, from a clean `git clone` and fresh venv) |
| Same with CI's dependency set (no pandas, openpyxl, requests) | 17 additional failures | 0 failed (dependencies added as the `science` extra) |
| `ruff check` | 251 findings | 0 |
| `ruff format --check` (CI paths) | 76 files | 0 (narrow, documented exclusions) |

The three baseline failures were caused by two ledger entries in
`batch-sourcepilot01`, whose package directory is excluded from Git by
`.gitignore`. The inventory builder now reports such tasks under
`packages_not_in_checkout` (reason `PACKAGE_NOT_IN_CHECKOUT`, or
`TASK_NOT_IN_PACKAGE` when a package lacks the task) instead of raising
`KeyError`, and then also emits `ledger_accepted_count`, so accepted status
(114 in the ledger) is never confused with artifact availability (112 tasks
reconstructable in this checkout). A test pins `batch-sourcepilot01` as the
only allowed gap. The ledger and the committed inventory were not edited.

Formatting was resolved by classifying the 49 modules that remained
unformatted. (A) Nine SCITAS campaign modules are hashed into
`zenodo_scitas.code_signature()` (`PIPELINE_FILES`), which binds a campaign to
its code and is checked on resume; two of them are also pinned by hash in
`docs/SCITAS_INTAKE04_MANIFEST.json`. They are excluded from formatting in
`pyproject.toml` with that reason. (B) The other 40 were formatted; their ASTs
are identical before and after (checked with `ast.dump`), and seven long shell
strings were split by implicit concatenation, which also leaves the AST
unchanged. (C) New and modified code is formatted and linted normally. Files
formatted earlier in this finalization also received ruff autofixes (import
sorting I001, `datetime.UTC` UP017, `capture_output` UP022, and one unused
import removed in a test); these are behaviour-equivalent but not
AST-identical. Generators whose source is embedded into task programs
(`scripts/zenodo_static_subflows.py` through `inspect.getsource`, and the
historical task builders) keep their earlier exclusions.

Two campaign modules that had been formatted earlier in this finalization
(`scripts/zenodo_task_factory.py`, `scripts/zenodo_factory_creation.py`) were
restored to their exact bytes on `main` and added to the exclusions, because
they are also in `PIPELINE_FILES`. No `PIPELINE_FILES` module differs from
`main`, so `code_signature()` is unchanged (`5f7c1a07...`), and the two modules
pinned in `docs/SCITAS_INTAKE04_MANIFEST.json` still match their recorded
hashes.

Environment note: the shared `ml26` environment may also have an editable
install of `scientific_notebook_agents` from another checkout. The paper scripts
and `pytest` (`pythonpath = ["src", "."]`) put this checkout's `src` first; in a
fresh environment, run `pip install -e .` from this checkout.

The 66 skipped tests need resources that are absent from a clean clone: a
pinned D3-Gym checkout or its Git objects (27), private Stage 1/2 archives and
reviewed pilot material (31), cached pinned datasets (4), two private reference
templates (2), and two opt-in checks (real `db.sqlite`, Docker).
