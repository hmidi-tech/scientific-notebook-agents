# Mass candidate campaign handoff

Campaign `mass-candidate-1000-01` covers Omar's checksum-pinned 879-entry
catalog. The continuation is stored in private SCITAS storage under
`releases/intake-14-extension`. Its supplemental budget ledger is separate
from the original ledger. Source restrictions travel with every record.

## Team delivery

- `mass-curator-v2.tar.gz` contains the 114 accepted task directories, the 35
  earlier Stage G exports, and the newly validated CRC task. It includes
  trusted reference and evaluator material. Only authorized curators should
  extract it. Run `sha256sum --check SHA256SUMS` after extracting it.
- `mass-blinded-stage-g-v2.tar.gz` contains only task instructions and input
  datasets for the deterministic, verified CC-BY record subset. Preserve the
  accompanying attribution outside the solver directory. This archive is an
  isolated-runtime input preparation. Independent Stage H remains `QUEUE_ONLY`.
- `mass-candidate-review-v2.tar.gz` contains private review metadata, locally
  drafted task specifications and diagnostic flags. Raw historical model
  responses remain in the private candidate pool.

After receiving the role-specific archive via the authorized team handoff,
extract it with `tar -xzf "$SNA_AUTHORIZED_ARCHIVE"`. For D3-Gym, use
`matched_tasks/task_*/` from the blinded archive as input to the isolated
solver. Keep the curator archive out of that environment. Evaluate sealed
predictions separately with the matching candidate manifest and saved
evaluator. [Pinned D3-Gym integration](ZENODO_D3GYM_HANDOFF.md)

## Status and recovery

From an authorized Jed session, query the extension by running:

```bash
cd /home/hmidi/scientific-factory/releases/intake-14-extension
PYTHONPATH="$PWD/src" /home/hmidi/scientific-factory/.runtime/jed/bin/python \
  -m scripts.hpc.scitas_mass_extension status
```

The acquisition and array receipts are in
`experiments/runs/scitas-production/factory/mass-candidate-1000-01/extension-01`.
The Kuma worker uses `experiments/runs/scitas-production/mass-candidate-1000-01-extension-kuma`.
Check `advice/gpu-status.json`, `gpu-submission.json` and the approved receipt
before considering more work. The original queue is sealed. Do not resubmit a
completed synthesis request. Compilation can reuse the archived model reply.

The independent solver requires a separately approved model and runtime,
verified isolation with the actual solver, and a separate trusted prediction
verifier. The existing synthetic isolation receipt is evidence for the probe
only. [Isolation protocol](ISOLATION_PROTOCOL.md)
