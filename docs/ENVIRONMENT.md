# Observed environment — unchanged

Initial observation: 16 November 2026. Project root:
`/home/amine/Projects_WSL/project2ML`; WSL2 Linux x86_64; kernel
`6.18.58.1-microsoft-standard-WSL2`. Active Conda environment ml26, Python
3.12.14 at `/home/amine/miniforge3/envs/ml26/bin/python`, Conda 26.9.4.
24 logical CPUs; approximately 774 GiB free at the initial df -h diagnostic.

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
