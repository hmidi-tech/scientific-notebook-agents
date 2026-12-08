# SCITAS production and local evidence

See the [8 December intake-12 handoff](SCITAS_INTAKE12_HANDOFF.md) for the
consolidated team artifacts, reconciled Stage G queue and Stage H probe.

## Autonomous intake and validation on SCITAS

The intake-10 controller runs in private SCITAS storage. It reuses the
deployed runtime, notebook caches and verified Stage G reports. The main
campaign directory on Jed is
`/home/hmidi/scientific-factory/releases/intake-10/experiments/runs/scitas-production/factory/supply-1000-01`.
Its plan, Slurm submissions, acquisition receipts, rights evidence, scientific
checkpoints and consolidated dashboard persist there.

```bash
ssh hmidi@jed.hpc.epfl.ch \
  /home/hmidi/scientific-factory/releases/intake-10/.runtime/factory-status
```

Jed array `42568032` completed six bounded waves. The waves acquired 27
catalog notebooks, recorded 289 distinct additional Zenodo records and
left 62 candidate dataset paths pending rights verification. The controller
records exact pinned paths and checks adjacent SPDX licenses and applicable
exact-path REUSE annotations before recovering repository data. The
download journal carries the 180,000,000-byte and 480-request ceilings
across waves and restarts. [REUSE Specification](https://reuse.software/spec/)

The Zenodo recovery job `42568164` verified the published checksums of two
notebooks and four data files associated with record 15130001. It retained
18 CSV archive members with their own SHA-256 hashes. Its code and data
evidence is stored separately in `zenodo-recovery/15130001`. The notebooks
await code license-scope review before admission. [Zenodo record 15130001](https://zenodo.org/records/15130001)

The schema-constrained local model repair used ten Kuma requests in
`5226094` followed by Jed validation in `42568071`. Six new distinct
tasks passed Stage G. Two additional Stage G results matched previously
recorded tasks and were excluded from the new candidate count. The
dashboard combines 13 distinct current Stage G candidates across the
intake-08, Swiss AI and Kuma repair runs. Stage H and promotion remain
subject to independent isolation and scientific approval. The verified
ledger holds 114 `FINAL_ACCEPTED` IDs.

Eight scheduled jobs `42568090` through `42568097` watch the approved
inbox over 48 hours. Each scheduled job exits after inspecting manifests
and validating newly eligible sources in its eight-minute allocation.
Slurm holds pending jobs without a waiting process on a compute node. The
schedule expires after 72 hours. The pending jobs and their terminal
receipts are visible through the same dashboard. [Slurm deferred submission](https://slurm.schedmd.com/sbatch.html#OPT_begin)

### Approved collaborator intake

Place complete recovery manifests under `supply-1000-01/approved-intake`
with the suffix `.approved.json`. Publish a completed manifest by atomic
rename after placing its artifacts underneath that private directory.
Use the [existing recovery manifest](../scripts/zenodo_import_recovered.py)
with `notebook_path`, `license_notice_path` and the pinned code notice.
Each notebook record may carry `approved_inputs` entries with a
`data_file`, a `license_receipt_file` and a `rights` record. The rights
record includes its exact notebook ID, repository-relative input path,
asset descriptor, data rights classification, data license receipt
SHA-256 and the authorized review reference. The intake verifies both
artifact hashes, then runs the reference and evaluator stages for the
eligible inputs. A manifest describing a notebook alone enters the
source cache with dataset rights pending.

Swiss AI ran in the distinct intake-09 tranche and its reservation ledger
remains attached to that campaign. Future Swiss AI synthesis requires the
verified additional account allowance and a source-scoped approval.
Local validation and preparation of blinded Stage H inputs remain
available in the meantime.

## Intake-07 through intake-09 operations

Intake-07 keeps the intake-04 source-scope digest and the 114 historical
accepted IDs. Jed verified 190 release files before setup. The scoped supply
contains 26 notebooks and 41 cached input blobs. The deployed recipe path uses
the standard library for static notebook parsing, pins the numeric reference
template and accepts structured Kuma recipe responses. Jed validates the
generated reference and all eight Stage G controls in the assessed runtime.

Kuma job `5225574` completed 19 synthesis requests for intake-07 and returned
46 structured proposals. The first pass exposed a mismatch between the
recipe's selected columns and its wider reviewed input projection. Intake-08
keeps the original row-selection and projection rules, then limits the
packaged table to the columns used by the recipe.

Jed replay `42567469` reused those Kuma receipts and validated two candidates
from notebook 5859 against independent references with all eight evaluator
controls. The Slurm-dependent preparation job `42567470` produced two private
Stage H input bundles. Independent solves remain `NOT_RUN`. The ledger holds
114 `FINAL_ACCEPTED` tasks.

Check the verified report and its Slurm receipts with one command.

```bash
./production.sh pair status --release intake-08 --campaign synthesis-replay-02
```

The paired workers persist their requests, reservations, receipts and reports
under `experiments/runs/scitas-production` in each remote release. Jed
checkpoints imported results by checksum. The allocations continue
after the submitting SSH commands exit. They stop when the approved supply or
time window is exhausted. A replay campaign can consume an earlier campaign's
verified Kuma responses without another GPU allocation. Use
`--full --kuma-synthesis --reuse-advice-from RELEASE/CAMPAIGN` for that route.

Intake-09 holds the same scientific files and source scope as intake-08. It
can reuse the pinned paired evidence for a separately approved Swiss AI policy.
Its private `.runtime/approved-intake` inbox is configured for bounded polling
while a campaign runs.

The completed discovery allocation `42566940` selected eight pinned catalog
sources and obtained seven notebooks and seven code notices. It also recorded
48 distinct Zenodo record IDs across two metadata queries. File-level license
checks in `42567041` and `42567420` inspected six paths from the new acquisition
and 24 paths from the earlier acquisition cache, respectively. Both tranches
found zero attributable file-specific license declarations. New sources remain
outside production intake pending data rights. Receipts are retained under
`/home/hmidi/scientific-factory/intake/discovery-01`, `file-rights-01` and
`file-rights-02`. The metadata search preserves the distinction between record
metadata and file-specific data rights. [Zenodo REST API](https://developers.zenodo.org/#records)
The file-level check uses the adjacent REUSE license declaration at the pinned
commit. [REUSE Specification](https://reuse.software/spec/)

After a Stage G campaign reaches a terminal report, `production.sh
stage-h-prepare --campaign NAME --destination experiments/runs/PRIVATE_QUEUE`
rechecks evidence and prepares hash-pinned instruction and dataset inputs for
eligible candidates. Keep the curator queue private. An independent Stage H
isolation and scientific-review protocol remains pending approval. The
[Swiss AI activation runbook](SWISSAI_BACKEND.md#activate-a-verified-scitas-tranche)
requires the account's verified allowance and the approved source scope.

`production.sh` drives a bounded CPU campaign using the existing factory
reference, export, evaluator and promotion contracts. On Jed the campaign
runs as a Slurm job with private per-source worker directories and a single
checkpoint owner. After submission, the SSH session and laptop can close.
The implemented campaign reaches Stage G. Stage H and acceptance still
require an independent solver boundary and scientific approval.

## Deployed SCITAS pilot on 7 December 2026

The operator authenticated as `hmidi` on `jed2` and `kuma1` and approved the
three-source pilot. The private checkout is `/home/hmidi/scientific-factory`.
The original transfer contained 88 files and 1,954,972 bytes, including three
notebooks, seven approved inputs, their rights, the factory code, and the 114
accepted IDs with their deduplication fingerprints. It excluded historical
proof artifacts and credentials. The active deployment checksum receipt
covers 90 files after the GPU-specific updates.

The same `pyvenv.cfg` inode and SHA-256 were visible from both frontends. Kuma
also read the isolation receipt written by the real Jed worker through
`/home`. The personal scratch directories are cluster-specific. The course
association is `cs-433` with `academic` on both clusters. Jed's academic QoS
reported seven days and at most eight nodes per job. Kuma reported three
days, a minimum of one GPU and at most four GPUs per user. Both approved
allocations had an estimated cost of CHF 0.00. The SCITAS personal quota tool
failed with a configuration validation error, so there is no direct personal
HOME quota measurement in this run.
[SCITAS file system overview](https://scitas-doc.epfl.ch/storage/file-system/)
[SCITAS storage quotas](https://scitas-doc.epfl.ch/faq/)

| Job | Allocation | Result |
| --- | --- | --- |
| 42563373 | Jed, 2 CPU, academic | Exited immediately because Slurm spooled the launcher and its relative path was wrong. |
| 42563374 | Jed, 2 CPU, 6 GiB, academic | Completed in 75 s including setup. Three references and three sets of eight evaluator controls passed. |
| 42563376 | Jed, 4 CPU, 16 GiB, academic | Completed shared model and runtime staging in 206 s. |
| 5223624 | Kuma, one L40S, 4 CPU, 22 GiB, l40s | Completed in 73 s. All three planned requests ran locally. The compiler rejected all three initial responses. |
| 5223646 | Kuma, one L40S, 4 CPU, 22 GiB, l40s | Completed in 54 s. The fourth and final request produced a compiler-verified repair for notebook 19519. |

The Jed worker used Apptainer `1.4.5-3.el9` on the allocated node and the public
Python image pinned by OCI digest. The staged SIF SHA-256 was
`f85204a48c562d100d04de3e6dadad713dea47e79f03939ba4858a041cc0afc4`.
The trusted isolation canary passed the read-only input, hidden host sentinel,
credential environment, private network namespace and private PID namespace
checks. The 23 collected receipts verified locally. The local authoritative
ledger remained identical to the original 114-ID baseline. No Stage H run or
promotion took place.

Kuma rejected the CPU-only preparation submission with `QOSMinGRES`. The
operator approved staging on Jed and temporary storage in shared HOME.
The pinned Qwen2.5-Coder-14B-Instruct snapshot
`aedcc2d42b622764e023cf882b6652e646b95671` comprised 29,551,681,303 declared
bytes and used approximately 3.03 GB of downloaded runtime wheels. The L40S
reported NVIDIA driver `560.35.03` and CUDA runtime `12.6`. The three initial
requests consumed 5,762 input tokens and 164 generated tokens. PyTorch
reported 30,774,756,864 peak allocated GPU bytes. The compiler rejected two
initial dependency closures and one proposed source mask. The single guided
repair used the compiler's diagnostic and source dependency trace, and
reserved the final request under the original four-request ceiling. The
repair used 1,335 input and 64 output tokens. On Jed its typed graph matched
the graph that had passed Stage G for notebook 19519. Across both Kuma jobs,
four requests used 7,097 input and 228 output tokens and 127 allocated
L40S seconds. No external model API was called. The checksum collection
contains eight receipts and excludes prompts and unverified completions.
[Qwen model and license](https://huggingface.co/Qwen/Qwen2.5-Coder-14B-Instruct)

From the established Jed checkout, the 12-hour launch command is

```bash
cd /home/hmidi/scientific-factory
PRODUCTION_PYTHON="$PWD/.runtime/jed/bin/python" ./production.sh run --profile scitas --hours 12 --target 1000
```

The prior release used a 24-hour ceiling. The current approval request proposes
a new cumulative maximum of 72 hours, up to 8 Jed CPUs/16 GiB, and one Kuma
L40S. Both planning gates and Slurm `--test-only` requests passed with the
deployed runtime. No 12-hour or 24-hour campaign was submitted. Slurm owns the
coordinator after submission.
The currently approved remote supply is three notebooks and exits on supply
exhaustion. Additional intake requires separately approved source manifests.
Jed's Slurm database did not recognize Kuma as a federated cluster. Kuma
GPU jobs are submitted on its frontend, then work through the shared personal
HOME. Long campaigns on Jed can ingest verified, authorized advice already
available in the shared inbox. Stage H remains separate.

The local compiler now also reconstructs a source-defined nonmissing group
count from a TSV input. The fourth candidate, notebook 5859, passed both
local reference replays, all eight evaluator controls and a missing-value
dependency control. The bounded 27-source local sweep now yields four
reference and evaluator passes, 22 unsupported workflows and one missing or
conflicting rights record. This additional source and the TSV compiler
revision were kept local and are outside the approved remote deployment.

## Local integration

Run from the curator checkout with the existing ml26 environment.

```bash
./production.sh doctor
./production.sh setup --profile local \
  --rights experiments/runs/mass_production_05/rights.json \
           experiments/runs/automated_mass_production_v2/rights_v2.json
./production.sh pilot --profile local --campaign local-pilot
./production.sh status --campaign local-pilot
./production.sh collect --campaign local-pilot --destination .local/local-pilot-evidence
./production.sh verify-collection .local/local-pilot-evidence
```

The pilot compiles notebook operations and runs repository-generated Python
references and deterministic evaluators. It never executes notebook cells or
model-written code on the host. The references compare against independent
pandas and NumPy replays of the retained source operations. A
`trusted_host` receipt is explicitly ineligible for promotion.

## Jed submission

Stage the curator code, the authoritative ledger, the required historical
metadata and reviewed source and asset receipts in approved personal storage.
Keep source blobs, generated references and gold private. Use a staged,
Python 3.12 environment with the scientific packages already installed. Set
`PRODUCTION_PYTHON` to its absolute executable path if needed. Setup records
the actual oracle versions and coordinator code digest. It uses the existing
environment and does not install software.

Create a private policy file in the deployed checkout. Values in this example
are placeholders for actual approvals and measured runtime pins.

```json
{
  "deployment_approval_reference": "<approval for compute, storage and data>",
  "apptainer": {
    "executable": "/usr/bin/apptainer",
    "runtime_version": "apptainer version 1.4.0-1.el9",
    "image": "/home/hmidi/scientific-factory/.runtime/python.sif",
    "image_sha256": "f85204a48c562d100d04de3e6dadad713dea47e79f03939ba4858a041cc0afc4",
    "isolation_approval_reference": "<approved boundary assessment reference>"
  }
}
```

The deployment pins the GASPAR identity `hmidi` and records
`hmidi@jed.hpc.epfl.ch` and `hmidi@kuma.hpc.epfl.ch` in the SCITAS manifest.
The local laptop account does not supply the remote username.

To establish an interactive login for a bounded read-only diagnostic, run
the following commands in the operator terminal and respond to prompts there.

```bash
ssh -MNf -o ControlMaster=yes -o ControlPersist=15m \
  -o 'ControlPath=~/.ssh/scitas-%r@%h-%p' hmidi@jed.hpc.epfl.ch
ssh -MNf -o ControlMaster=yes -o ControlPersist=15m \
  -o 'ControlPath=~/.ssh/scitas-%r@%h-%p' hmidi@kuma.hpc.epfl.ch
```

From the Jed frontend, submit the small pilot first.

```bash
./production.sh setup --profile scitas --policy .local/scitas-policy.json \
  --rights experiments/runs/mass_production_05/rights.json \
           experiments/runs/automated_mass_production_v2/rights_v2.json
./production.sh pilot --profile scitas
./production.sh status --campaign scitas-pilot
```

The default pilot analyzes notebooks 4256, 19519 and 20784. It uses account
`cs-433`, partition `academic`, two CPU workers, 4 GiB and a six-minute wall
limit. The job itself validates the SIF
digest and runtime version. The isolation probe checks read-only input, a
hidden host sentinel, credential environment, PID and network namespaces,
socket absence and effective UID. The Apptainer backend stages the
reference output in a disposable writable bind and captures it with the
same reference runner. The probe does not constitute approval to run an
arbitrary notebook. SCITAS isolation and process cleanup still require
institutional assessment on the deployed image and node configuration.
[SCITAS Jed](https://scitas-doc.epfl.ch/supercomputers/jed/)
[Apptainer bind paths](https://apptainer.org/docs/user/main/bind_paths_and_mounts.html)

Once Slurm records the pilot as completed and two distinct sources have
passed Stage G under the same deployment, the operator can submit a campaign.

```bash
# After the release transfer and policy are approved, configure the intake
# watcher and pair the exact scope (run these from the Jed frontend).
./production.sh setup --profile scitas \
  --policy .runtime/intake-04-deployment-policy.json \
  --intake-directory .runtime/approved-intake --intake-wait-seconds 60
./production.sh pair setup --release intake-04 \
  --manifest-sha 01c6e34e4fa01ba05c2668e6aed811b1c813dfa91d1690e351b0cfef7877f1a0

# The pilot is limited to the four non-Swiss-AI pilot sources.
./production.sh pair start --release intake-04 \
  --campaign production-auto-02-pilot --minutes 8 --target 1000
./production.sh pair status --release intake-04 \
  --campaign production-auto-02-pilot

# After the same-release pilot passes: from the operator terminal, the key
# input is hidden and never placed in a command.
ssh -t -o ControlPath=~/.ssh/scitas-%r@%h-%p hmidi@jed.hpc.epfl.ch \
  'cd /home/hmidi/scientific-factory/releases/intake-04 && read -r -s -p "Swiss AI API key: " SWISSAI_RESEARCH_API_KEY; printf "\n"; export SWISSAI_RESEARCH_API_KEY; ./production.sh pair _jed --campaign production-auto-02 --minutes 4320 --target 1000 --production --approval-sha REPLACE_WITH_APPROVED_POLICY_SHA256; unset SWISSAI_RESEARCH_API_KEY'
# Independently submit the credential-free local-model worker on Kuma.
ssh -T -o ControlPath=~/.ssh/scitas-%r@%h-%p hmidi@kuma.hpc.epfl.ch \
  'cd /home/hmidi/scientific-factory/releases/intake-04 && ./production.sh pair _kuma --campaign production-auto-02 --minutes 4320'
# Monitor and collect from the operator terminal (do not collect while active).
./production.sh pair status --release intake-04 --campaign production-auto-02
./production.sh pair collect --release intake-04 --campaign production-auto-02 \
  --destination .runtime/production-auto-02-evidence
```

The 72-hour command requires the new, checksum-pinned release and signed
production policy. Stop drains the active worker group and prevents further
dispatch. Resume retains the original deadline, task IDs, inference
reservations and ownership records. Results already written before a controller
exit can be imported on resume. Worker infrastructure failures get up to three
attempts with backoff. Scientific failures are written to the review queue. If
an interrupted submission cannot be reconciled in `squeue` or `sacct`, the
controller blocks resubmission. Resolve the original submission with SCITAS
accounting before changing its checkpoint.

The campaign exits at supply exhaustion by default. Configure bounded
polling with `--intake-wait-seconds` or resume the same campaign after
approved data arrive. Supply, failures, candidates, references and evaluator
passes have separate counters. The acceptance target is a stop condition
against the authoritative ledger. The coordinator does not write it.

Collection snapshots the inactive campaign's approved reports and evidence
receipts and checks every file against SHA-256. For cross-cluster or laptop
collection, transfer the generated evidence directory through an approved
channel and run `production.sh verify-collection PATH` on the receiving
checkout. The bundle excludes raw data, gold outputs and model prompts.
Personal HOME and scratch visibility across Jed and Kuma have to be verified
on the operator's allocation before configuring shared storage.
[SCITAS storage guidance](https://scitas-doc.epfl.ch/blog/2026/05/01/partial-access-restoration---data-retrieval-on-scitas-clusters/)

## Intake, model advice and acceptance

The coordinator uses the existing `sources/`, `notebooks/`, `licenses/`
and content-addressed `inputs/` contract. Separate reviewed rights files
record upstream data rights. Prior reviewed whole-asset data receipts can
also be used when their scope is clear. Each notebook, license notice and
input is checked against its pinned hash. The historical catalog provides
discovery metadata and does not by itself authorize any data.

The optional setup argument `--intake-directory` watches files named
`*.approved.json` in a private directory. Publish each complete manifest by
atomic rename after staging the files under the same approved directory.
It uses the existing teammate recovery manifest schema. Supply
`notebook_path` for the original repository-relative source location and
`license_notice_path` for the separately pinned code license when needed.
The data blobs and their reviewed rights receipts enter the existing cache
contract separately. The historical catalog and teammate recovery example
are available locally. No live teammate feed or unrestricted download has
been enabled.
[Recovery importer](../scripts/zenodo_import_recovered.py)
[Teammate recovery example](../experiments/track_b_recovery_estimate/README.md)

For explicitly approved notebook hashes, a SCITAS policy can contain an
`advice` object with `approval_reference`, `notebook_sha256` and a private
`directory`. Unsupported sources can emit a bounded, source-only request
under their worker directory. A reviewed response in that directory uses
the name `NOTEBOOK_SHA256.ROUND.json` and contains the object's `anchor`,
`cells` and `mask` fields. Responses are immutable once consumed and capped
at three rounds. The compiler re-derives the exact closure and permits only
standalone Matplotlib display magic to be omitted. Unrecognized science
and absent assets remain in review. This path never changes an oracle or
evaluator.

On Kuma, `scripts/hpc/submit_kuma.sh` submits one bounded L40S inference job.
Use a locally staged Transformers snapshot named by its 40-character model
revision and exact Torch and Transformers versions. Supply the approved
request file and scope reference explicitly.

```bash
RUN=experiments/runs/kuma-pilot \
MODEL=/approved/storage/model/snapshots/REVISION \
REVISION=REVISION PROMPTS=.local/approved-advisory-requests.json \
APPROVAL=APPROVAL_REFERENCE TORCH_VERSION=TORCH_PIN \
TRANSFORMERS_VERSION=TRANSFORMERS_PIN \
bash scripts/hpc/submit_kuma.sh
```

The worker loads local safetensors on the GPU, reserves requests before
generation and carries those reservations across restarts. Transfer only
approved requests and responses with a checksum manifest. Neither automated
Jed-to-Kuma submission nor cross-cluster transport is currently validated.
vLLM is a future batch runtime option. The existing Swiss AI and Codex
adapters remain separate and need explicit permission. Stage H is queued.
The local workspace-copy probe is insufficient to authorize unattended
solving. Use the existing verified promotion command after independent,
approved and isolated Stage H evidence exists.
[Kuma](https://scitas-doc.epfl.ch/supercomputers/kuma/)
[vLLM offline inference](https://docs.vllm.ai/en/latest/examples/basic/offline_inference/)
[Isolation protocol](ISOLATION_PROTOCOL.md)

## Measured evidence from 7 December 2026

| Observation | Result |
| --- | ---: |
| Catalog IDs | 879 |
| Source receipts | 237 |
| Checksum-verified acquired notebook records | 234 |
| Unique acquired notebook hashes | 224 |
| Source records with verified code notice | 233 |
| Source records with usable code notice and at least one reviewed cached asset | 29 |
| Eligible for this extraction run after excluding the two previously promoted seeds | 27 |
| Eligible sources processed in the bounded local supply check | 27 |
| New candidates | 2 |
| Two reference replays passed | 2 |
| Stage G evaluator passes | 2 |
| Independent solving | NOT_RUN |
| New acceptance | 0 |
| External inference requests | 0 |
| Historical accepted ID set | 114 preserved byte-for-byte in the ledger |

- Notebook 4256 produced `task_zenodo_4256_workflow_2b72c96e5665a00f84c7`.
  The Reproduction task reconstructs the published-workflow climate
  emulator score table from four cached, checksum-pinned CSV assets and
  independently replays 12 numerical outputs.
- Notebook 20784 produced
  `task_zenodo_20784_workflow_6eed257620009dd2ea4e`.
  The Subflow task reconstructs four Algoma temperature projection series,
  using the source filters and 119-year axis, with 476 numerical outputs.
- Both tasks passed all eight deterministic evaluator controls and changed
  under numerical perturbation of every required asset. The coordinator
  measured 5.174 seconds wall time and 2.755 seconds worker CPU time for the
  one-worker, 27-source check. A worker reached 82,004 KiB peak RSS. The worker
  CPU measure excludes child Python processes. These measurements are local
  and provide no SCITAS throughput estimate.
- The sweep left 24 unsupported workflows and one plan with missing or
  conflicting asset rights. The interrupted seven-source test resumed after
  one worker result and reached two evaluator passes. The evidence collection
  verified 20 files.
- Jed job submission, the Apptainer deployment probe and genuine Kuma
  inference are `NOT_RUN`. Both SCITAS hosts resolved and accepted TCP
  connections on port 22 in a network-authorized diagnostic. Both clusters
  rejected the locally configured SSH identity in noninteractive mode
  (`Permission denied (publickey,password)`). The remote account association,
  quotas and runtime could not be inspected. Locally, `sbatch`, `sacct` and
  Apptainer were unavailable,
  and the Docker daemon socket denied access. No new environment, model
  weights or data were downloaded.
- Broad support for XLSX, general-purpose joins and reshaping, SciPy, custom
  functions and isolated arbitrary notebook replay remains pending. The implemented
  grammar uses the existing static CSV aggregation path and new CSV-based
  table and series closures. The 1,000- and 10,000-task figures are targets.

Enable private Completion and Correction drafts with the optional
`pilot --experimental` flag. The Completion starter handles the first
scenario. The Correction starter has a seeded one-year data alignment
error checked against the unchanged parent oracle. These drafts have
separate IDs and counters and remain outside solver and acceptance queues.
The opt-in local pilot emitted one draft of each category. A synthetic check
confirmed that Completion omits the remaining scenarios and the shifted
Correction starter fails comparison against the parent oracle.

The full Python regression suite passed with 532 passes and 59 skips when
the mocked loopback HTTP fixtures could bind. Targeted Ruff checks passed.
Repository-wide Ruff reported 177 issues in the existing production patch
and related files. With loopback enabled, the local reproduction script
passed pytest and stopped at the repository-wide Ruff check.

## Historical GASPAR and local reshape-and-join follow-up

The read-only SSH diagnostic used the explicitly authorized `hmidi` identity.
Jed and Kuma both returned `Permission denied (publickey,password)` with
`BatchMode=yes`. The attempt verified that the servers respond and that
interactive authentication or a working key is still required. Remote account
association, quotas, Apptainer, Jed workers and Kuma inference remain
`NOT_RUN`.

The extraction path now recognizes a bounded two-input pandas workflow with
column removal, numeric-suffix wide-to-long reshaping, missing-value filters
and an inner join on the complete source key. It retains source-declared
measurements from each side. The standard-library implementation validates
dimensions, nonoverlapping measurements and one-to-one non-null join keys
before the pandas reconstruction. Unsupported reshape shapes remain in review.

The follow-up sweep processed the same 27 eligible sources. It produced
three candidates with three reference and three evaluator passes. Notebook
19519 added `task_zenodo_19519_workflow_6ba1c81b6ae797f038c6`, with 243
original matched site-year observations and four numerical measurements per
row. Each reference replay passed all 972 comparisons. All eight evaluator
controls passed. Independently perturbing the harmonics CSV or weather CSV
changed the output. The sweep took 6.245 seconds elapsed and 3.059 worker CPU
seconds, with subprocess CPU excluded. It left 23 unsupported workflows and
one missing or conflicting rights record. Collection verified 45 files.
The ledger still contains the same 114 accepted IDs. No solver or model
inference ran. The focused regression suite passed all 31 tests.

## Method sources

POSEIDON informs dependency-closed workflow derivations and bounded feedback.
This implementation uses its documented methodology. No PEARL or other
benchmark tasks were imported. The project preserves D3-Gym's verifiable
task contract and keeps the independent solver gate. AutoSDT and DSGym
provide related precedents for scientific task construction and verifiable
data-science environments.
[POSEIDON paper](https://arxiv.org/abs/2610.32448)
[POSEIDON PDF](https://arxiv.org/pdf/2610.32448)
[D3-Gym](https://github.com/OSU-NLP-Group/D3-Gym)
[AutoSDT](https://github.com/OSU-NLP-Group/AutoSDT)
[DSGym](https://github.com/fannie1208/DSGym)

## Paired intake and integration checkpoint

The reviewed inventory contained 237 receipts, 234 acquired notebook records,
224 unique notebook hashes and 233 verified code notices. Twenty-nine records
had both a notice and reviewed data. Excluding the two historical seeds left
27 deployable sources and 42 distinct reviewed assets. Omar's 20 sample rows
and 20 recovery receipts supplied no additional approved local source package.

Release `/home/hmidi/scientific-factory/releases/intake-01` was staged from the
approved source scope with SHA-256
`cc7553df15cab15980a8b4f8831731584cb972efec79bea73d4cb101f7243b50`.
The paired launcher submitted Jed job `42563432` and Kuma job `5223688`
independently. They shared a durable request, reservation and result queue
after the startup command exited. Jed completed in 93 seconds and Kuma in
70 seconds. Kuma reserved six offline requests and returned four parseable
advisories using 6,016 input tokens and 315 output tokens. No weights were
downloaded again and no external inference API was called.

The model selected the compiler closure for a genuinely new candidate from
notebook 22642. Independent replays checked 300 maximum moment values each.
All eight evaluator controls passed. Perturbing either input changed the
result. The candidate covers the multiplication subflow over the source
angle grid. The historical constrained-force optimization remains separate.
The original 114 accepted IDs and four prevalidated candidate IDs remain
intact. The new candidate is queued for Stage H.

The Codex Stage H adapter checks its exported file inventory and executes
predictions in Docker. The inventory check does not prove an OS read
boundary, and the adapter still receives `CODEX_HOME`. The verified Apptainer
reference boundary is for curator-side replay. A separately approved solver,
blinded export, credential boundary and prediction verifier are still
required before Stage H execution or promotion.

Run these commands from the curator checkout with the two SSH masters:

```bash
./production.sh pair setup --release intake-01 --manifest-sha cc7553df15cab15980a8b4f8831731584cb972efec79bea73d4cb101f7243b50
./production.sh pair start --release intake-01 --campaign paired-pilot-01 --minutes 8
./production.sh pair status --release intake-01 --campaign paired-pilot-01
./production.sh pair stop --release intake-01 --campaign paired-pilot-01
./production.sh pair resume --release intake-01 --campaign paired-pilot-01 --minutes 8
./production.sh pair collect --release intake-01 --campaign paired-pilot-01 --destination .runtime/paired-pilot-collection-02
```

Resume preserves the original deadline and inference reservations. The pilot
has exhausted its model budget. The post-pilot launcher changes remain local.
They add a separately approved production policy that binds the source scope,
verified paired-pilot receipt, CPU and GPU wall limits, inference ceiling and
Stage H queue-only disposition. After that update is approved and staged:

```bash
./production.sh pair start --release "$APPROVED_RELEASE" --campaign production-01 \
  --production --minutes 720 --gpu-minutes "$APPROVED_GPU_MINUTES" \
  --approval-sha "$PRODUCTION_APPROVAL_SHA"
```

Use `1440` only for an approved 24-hour policy. No long campaign was
submitted. The Lenovo is needed for startup through the two SSH frontends
and for optional monitoring. Both jobs are owned by Slurm after submission.
