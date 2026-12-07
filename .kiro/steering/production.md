---
inclusion: fileMatch
fileMatchPattern: ['production.sh', 'scripts/hpc/**', 'scripts/operator/**', 'scripts/zenodo_scitas.py', 'scripts/zenodo_autoproduction.py', 'docs/SCITAS_PRODUCTION.md', 'docs/HPC_SOURCE_GROUNDED.md', 'docs/PRODUCTION_AUTOMATION.md']
---

# Production & HPC operations steering

## Operator CLI (`production.sh`)
```bash
./production.sh doctor                                   # tested locally
./production.sh setup --profile scitas --policy P --rights R...
./production.sh pilot --profile scitas                   # 3-source ≤6 min Jed
./production.sh run --profile scitas --hours 24 --target 1000
./production.sh status | report | stop | resume
./production.sh collect --destination PATH
./production.sh verify-collection PATH
```
`scitas` profiles must be submitted from the Jed frontend (`on_jed()` guard).
Paired Jed+Kuma launcher lives under `./production.sh pair {setup,start,status,
stop,resume,collect}` in `scripts/hpc/scitas_pair.py`.

## Deployment discipline
- Never modify an active release (`intake-01`) in place — cut a new release id.
- Manifest SHA is recomputed from `transfer-manifest.json` at `pair setup` and
  verified; always recompute, never assume a prior approval covers new files.
- `paired-pilot-01` budget is exhausted — do not reset, bypass or extend it.
- Clusters are NOT federated: submit Jed and Kuma jobs independently via the
  paired launcher; they then communicate only through shared `/home`.
- Shared `/home` across Jed/Kuma is verified; scratch is cluster-specific and
  must not be the only durable copy of evidence.
- One authoritative aggregator updates the ledger; workers write isolated
  manifests. Never reset inference accounting on resume.

## Prior remote jobs (completed — do not rerun)
Jed `42563373/74/76`, `42563432`; Kuma `5223624`, `5223646`, `5223688`.

## Kuma model (reuse, do not redownload)
`Qwen/Qwen2.5-Coder-14B-Instruct` rev `aedcc2d42b622764e023cf882b6652e646b95671`,
~29.55 GB, L40S peak ~30.77 GB. Genuine local GPU inference, never an API proxy.

## Stages
- Stage G (reference + deterministic evaluator, 8 controls) runs remotely now.
- Stage H (independent solving) is BLOCKED on an approved OS read boundary; the
  Codex adapter's inventory check is insufficient and it still gets CODEX_HOME.
  Queue Stage-G candidates; never promote without independent solver evidence.
