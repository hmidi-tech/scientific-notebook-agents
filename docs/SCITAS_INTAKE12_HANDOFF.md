# Intake-12 private team handoff

The authoritative ledger is `reports/final-acceptance.json`. The 8 December
2026 local regeneration matched it byte for byte and preserved the 114
historical accepted IDs. Its SHA-256 is
`43265e1c0fa278879c693f35a2a7169a2f8d6c05faf29d1340c6f09b6fdfda9f`.
Five additional ledger entries are `EVALUATOR_VALIDATED` and held pending
rights review. Three duplicate entries also remain in the ledger.

## Team artifacts

| Artifact | Contents | Access |
| --- | --- | --- |
| `intake12-team-curator.tar.gz` | 114 accepted tasks and 35 Stage G candidates with task manifests, instructions, projected inputs, reference programs, independent oracle outputs, deterministic evaluators, verification summaries, and source and license attribution | Authorized team curators |
| `intake12-blinded.tar.gz` | 108 directories of instructions and required datasets | Fresh, approved solver environments |
| Jed `stage-g-release/` | 33 checksum-verified Stage G candidates from the reconciliation of intake-08 through intake-12 | Private SCITAS research storage |
| Jed `stage-g-crc/` | Two checksum-verified deterministic follow-up candidates | Private SCITAS research storage |

Retrieve the archive assigned to your role from the approved project handoff
and extract it with `tar -xzf intake12-team-curator.tar.gz` or
`tar -xzf intake12-blinded.tar.gz`. The curator archive includes a checksum
manifest. Run `sha256sum --check SHA256SUMS` from its extraction directory.
Keep these archives outside public Git. The six accepted entries with pending
institutional permission are omitted from the blinded archive. Any reuse for
model inference requires its own applicable authorization.

Curators with the private source package and historical receipts can rebuild
and check the export with the existing ml26 environment.

```bash
python -m scripts.zenodo_team_delivery --destination .local/intake12-team-delivery
```

The Jed exports are under
`/home/hmidi/scientific-factory/releases/intake-12/experiments/runs/team-delivery-intake12`.
For a collaborator with approved filesystem access, the curator retrieval
command for the main Stage G export is:

```bash
scp -r "$SCITAS_AUTHORIZED_USER@jed.hpc.epfl.ch:/home/hmidi/scientific-factory/releases/intake-12/experiments/runs/team-delivery-intake12/stage-g-release/curator" .
```

The Stage G candidates remain `EVALUATOR_VALIDATED` and `QUEUE_ONLY`. The
Stage G task indexes record their own status, evidence digests and Slurm
ownership. Keep the curator artifacts and those indexes under curator control.

## D3-Gym use

The curator archive uses the existing `matched_tasks/task_*/` layout for
accepted tasks. Its `stage-g/` directory holds the two candidate inventories
and their own `curator/matched_tasks/` trees. Use a
copy for the pinned D3-Gym workflow because upstream preparation can write
previews into the tree. The task manifests pin the result filename and
tolerances. The supplied evaluators use `eval_script.py` and read predictions
from `pred_results/` and the independent oracle from
`benchmark/eval_programs/gold_results/`. The existing factory evaluators were
tested against their archived eight-control sets. [Pinned integration details](ZENODO_D3GYM_HANDOFF.md)

The blinded archive contains only the `matched_tasks` folder with instructions
and required datasets. Mount only one reviewed task directory read-only in
each fresh solver session. Freeze the solution and predictions at solver exit.
A trusted evaluation process then uses the curator-side evaluator and oracle.
Record the run identity, resource use and verdict with the sealed prediction
hashes. [Isolation and submission protocol](ISOLATION_PROTOCOL.md)

## Independent Stage H approval

Jed job `42588259` passed a `SYNTHETIC` Apptainer probe. The instruction and
dataset were readable. The gold program, expected result, evaluator and
credential canaries were unreadable. The probe observed private PID and
network namespaces, read-only public inputs and no external interface. It used
Apptainer `1.4.5-3.el9` and the existing Python SIF pinned at
`f85204a48c562d100d04de3e6dadad713dea47e79f03939ba4858a041cc0afc4`.

A real Stage H pilot needs a reviewed gold-free solver image or equivalent
runtime, an approved independent solver identity, a model transport outside
the tool sandbox or a pinned offline model, and an explicit task, call and time
budget. The pilot must demonstrate the same boundary with the actual solver
runtime and a separate trusted prediction verifier. Use one task and one fresh
attempt for the initial pilot. The independent solve is `NOT_RUN`.

## Production checkpoint

The consolidated dashboard in the curator archive records 35 unique Stage G
candidates, up from 31. Intake-10 contributed an earlier dashboard checkpoint
at 13. Its acquisition recorded 27 notebooks and 289 extra Zenodo references.
Intake-12 screened the original catalog of 879 entries, considered 268 cached
source records and verified the code notices for 96 notebooks in its working
cache. Nine notebooks had separately admitted data. Of 66 unresolved file
reviews, 60 lacked an explicit data grant and six needed manual code notice
classification.

- Kuma `5226352` received four requests before startup and filled all four
  reservations. Loading six checkpoint shards took 38 seconds. The time from
  reservation to publication of each reply ranged from 3.5 to 11.4 seconds.
  The worker then waited for about 32 minutes and 51 seconds after the last
  publication. The local worker change checks budget exhaustion before waiting
  on an empty queue and records model loading, generation and wait durations.
  It awaits deployment with the next approved GPU tranche.
- Jed `42588205` reused all four Kuma responses without new inference. Four
  of six proposals failed template column arity. Two passed both reference
  executions and all eight evaluator controls. They compute the same grouped
  statistic on the training and validation inputs and remain a single
  scientific objective for review. The local preparation prompt now states
  the compiler's exact value-column arity for each template.
- Jed `42588378` completed three new reference checks from notebook
  `1006543497001`. The data-applicability and conditional access-channel
  tasks passed all eight evaluator controls and are in `stage-g-crc/`.
  The conditional online-reproducibility task passed both reference runs.
  Its export rejected the two filter columns under the single-column summary
  check, leaving Stage G `NOT_RUN` for that task. The completed receipts were
  reconciled after Slurm recorded a nonzero exit.
- Jed `42588386` recovered a 458,068-byte archive and verified the depositor
  checksum and six CSV member hashes. None of the members matched the original
  notebook's literal dependencies. The recovery used one reservation from the
  existing intake ledger, which now records 385 of 480 requests and 48,653,151
  of 165,000,000 response bytes. [Zenodo record 10590233](https://zenodo.org/records/10590233)

The three existing Jed windows `42568095`, `42568096` and `42568097` were
still pending at reconciliation. There were no active GPU jobs and no new Swiss
AI calls. Stage H and rights admission are the next constraints on acceptance.
