# Operator production profiles

Real, runnable launchers for the autonomous Zenodo task factory. Each wraps the
persistent controller `scripts/zenodo_autoproduction.py`. Set a campaign
directory once; every command resumes the same campaign.

All scripts read secrets from the environment at call time and never echo or
commit them. None perform external inference without an explicit
`--confirm-external` (set via `CONFIRM_EXTERNAL=1`).

| Profile | Script | External inference | HPC |
|---|---|---|---|
| Offline | `run_offline.sh` | no (acquisition + deterministic extraction + eligible validation) | no |
| Local | `run_local.sh` | yes, with `CONFIRM_EXTERNAL=1` (WSL + ml26 + Docker + Swiss AI + Codex) | no |
| Jed (CPU) | `submit_jed_workers.sbatch` | no (CPU validation workers) | Slurm, account cs-433, partition academic |
| Kuma (L40S) | `submit_kuma_inference.sbatch` | yes (batched open-weight inference) | Slurm, account cs-433, partition l40s |
| Monitor | `monitor.sh` | no | no |

## Quick start (local, bounded pilot → auto-scale)

```bash
export CAMPAIGN=experiments/runs/campaign_prod_01
export SWISSAI_RESEARCH_API_KEY=...        # operator terminal; never committed
export CONFIRM_EXTERNAL=1                   # explicit external-inference authorization
bash scripts/operator/run_local.sh --target 1000 --hours 12
```

Monitor / stop / resume:

```bash
bash scripts/operator/monitor.sh                 # status snapshot
cat $CAMPAIGN/campaign.pid                        # PID
kill "$(cat $CAMPAIGN/campaign.pid)"              # graceful stop (checkpointed)
bash scripts/operator/run_local.sh --target 1000 --hours 12   # resume (same CAMPAIGN)
```

## Boundaries (institutional)

* Jed/Kuma scripts are real `sbatch` jobs but must be submitted from the
  respective login node by an authorized `cs-433` member. They never run on a
  login node, never use `/work/cs-433` as production storage, and never execute
  untrusted notebook code outside the validated Docker isolation backend.
* RCP is intentionally not wired (access blocked). Local production does not
  depend on any HPC integration.
* One controller per writable campaign directory (enforced by `campaign.lock`).
  HPC workers write to their own output directories; a single aggregator
  (`zenodo_factory_final`) reconciles them.
