# Current execution update — 18 November 2026

Current: initial shell base/Python 3.14.9; tests explicitly use unchanged ml26/Python 3.12.14 and Conda 26.9.4. Docker Desktop 4.99.0 / Engine 29.9.3 is available through the existing docker group. Task_95 runtime: Python 3.9.25, NumPy 2.0.2. No packages installed.

See [verified real results](TASK95_REAL_RESULTS.md) and [current status](STATUS.md).

---

## Historical observations and earlier protocol (retained)

The text below records the state before the current execution update. Statements
about missing Docker/images or unrun task_95 controls are historical. Current
authorization comes from the user, not this manual runbook.

# Observed environment — unchanged

Initial observation: 16 November 2026. The resolved project root was a WSL2
Linux x86_64 checkout; kernel `6.18.58.1-microsoft-standard-WSL2`. The active
Conda environment was `ml26`, Python 3.12.14, Conda 26.9.4. The host reported
24 logical CPUs and approximately 774 GiB of free disk at the initial diagnostic.

| Tool/package | Observed version |
|---|---|
| Codex CLI | 0.167.0-alpha.4.1 |
| pytest | 9.1.1 |
| Ruff | 0.16.7 |
| nbformat | 5.11.1 |
| NumPy | 2.5.3 |
| pandas | 3.0.5 |
| matplotlib | 3.11.1 |
| setuptools | 84.0.0 |
| Docker / Claude CLI | absent |
| GitHub CLI, checked 17 November | 2.45.0 |

Runtime code uses the standard library; notebook inspection uses JSON even when
nbformat is installed. This table describes the host, not a historical notebook
environment or a complete lockfile. conda info --envs confirmed ml26 active.
No secret environment dump, package installation or base-environment change.

reports/preflight.local.json is a regenerable local diagnostic excluded from
Git. reports/reproducibility.json records source/configuration hashes and the
commit when available. Neither receipt establishes a scientific result.

Rechecked 17 November for the pilot: the same Python/Conda/ml26 and tool versions;
Docker version/info exit 127. No environment changes. New source receipts record
base commit and uncommitted state under reports/local-runs/; the original receipt
is retained as historical evidence.
