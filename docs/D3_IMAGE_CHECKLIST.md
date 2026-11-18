# Current execution update — 18 November 2026

Docker is installed. Task_95 uses the previously installed digest; tasks 88/290 were explicitly approved and pulled for stopped inspection. Do not repeat these pulls. Task_95 trusted execution is measured; the other images have not been started.

See [verified real results](TASK95_REAL_RESULTS.md) and [current status](STATUS.md).

---

## Historical observations and earlier protocol (retained)

The text below records the state before the current execution update. Statements
about missing Docker/images or unrun task_95 controls are historical. Current
authorization comes from the user, not this manual runbook.

# Approved-image preparation — no pull or execution authorized

Observed 17 November 2026: `command -v docker` exit 1; `docker version` and
`docker info` exit 127. The public Docker Hub tag API advertises linux/amd64 images:

| Task | Compressed registry size | Immutable registry digest |
|---|---:|---|
| 95 | 171,377,184 bytes | sha256:5198bf29dc812e5cec1c45f5ad366e8ecbac573291b7af0f627de5714a527e9d |
| 88 | 163,479,662 bytes | sha256:704abce16f89f4113831a64176a63fb33f27473f07850bc8c93593dac77b60f9 |
| 290 | 249,079,288 bytes | sha256:dcf820f89c0b7418ca062855df51acd3ed499d0d92e9b11a7c7a7527897914b2 |

Receipt: [pilot sources](sources/pilot_20261117.json). Recheck mutable tags before
approval. These are not local RepoDigests; expanded sizes, runtime and peak RAM
are UNKNOWN. Start with task_95 if the supervisor accepts the selection. Every
pull needs separate user approval, including the two images below 200 MB.

1. User makes Docker/WSL integration available and approves the specific digest,
   transfer size, storage and an inspection-only budget. No automatic installation.
2. Trusted curator verifies local digest/platform and inspects layers/config,
   entrypoint, public inputs, private inventories, licenses and actual dependencies.
3. Hash the exact inputs and evaluator; establish benchmark/datasets versus
   /task/datasets mapping. Record nonroot/read-only compatibility. Do not start
   an unreviewed entrypoint merely to inspect the filesystem.
4. Prepare a separate gold-free solver image; inspect all layers, mounts and tool
   access. No host home, repo, Docker socket, credentials or external network.
5. Approve bounded positive/negative trusted evaluation controls; verify verdict
   contract and scientific acceptance. Then, separately approve a fresh model run.

After step 1 approval only, the exact proposed task_95 retrieval is:

```bash
docker pull hananemoussa/d3-gym@sha256:5198bf29dc812e5cec1c45f5ad366e8ecbac573291b7af0f627de5714a527e9d
docker image inspect hananemoussa/d3-gym@sha256:5198bf29dc812e5cec1c45f5ad366e8ecbac573291b7af0f627de5714a527e9d
```

These commands are a reviewable proposal, NOT_RUN. A digest-only pull may lack
the task tag required by the existing evaluator guard; do not bypass that guard.
Resolve the tag/digest attestation during inspection before a real evaluation.
The existing dry-run planner remains safe to display:

```bash
python scripts/d3_smoke.py --dry-run --image hananemoussa/d3-gym:task_95 --solution experiments/synthetic_solution/solution.py
```

Its solution is SYNTHETIC and unrelated to task_95. Its run_and_eval argv is a
planning artifact, not authorization or an acceptable blinded solver launch.
Actual production commands depend on inspection; unsupported flags/entrypoint
contracts are not invented here. Proposed caps are 1 CPU, 2 GB, 128 PIDs and 300 s,
network none, nonroot, read-only root, dropped capabilities and no-new-privileges.
They are not measured sufficiency. Any command expected to exceed ten minutes
requires approval. Preserve logs and ownership-safe cleanup before deletion.

## Task 95 P1 evidence and operator sequence — 18 November 2026

Current status remains G0 PASS; G1 and G2 BLOCKED; G3-G6 NOT_RUN. The local
registry validator passes, but does not execute a task. Docker is unavailable
(`command -v docker` found no executable; `docker --version` and `docker info`
exit 127). Host free space was observed as 826,377,277,440 bytes; this says
nothing about Docker storage, expanded image size or available isolated storage.
See the [static-audit receipt](../reports/pilot-task95-static-audit-20261118-v1.json).

Before any retrieval, the operator must obtain explicit approval for the exact
digest, inspection-only purpose, transfer/storage budget, rights basis and named
isolated host. Then:

1. Recheck the mutable tag's registry digest and platform, and pull only the
   approved digest. Record the registry digest and the local RepoDigest; stop
   if they disagree.
2. Inspect image metadata and filesystem contents without starting the
   container or invoking its entrypoint. Use an approved static layer-inspection
   method; do not invoke `docker run ... inspect`, `run_and_eval`, `eval`,
   `shell`, or task code.
3. Inventory the actual instruction, public inputs, previews, private
   gold/reference/evaluator files, entrypoint and dependencies. Keep private
   inventories out of the public bundle and solver environment.
4. Hash actual input/evaluator bytes; compare public inputs with the current
   source snapshots without assuming equivalence. Verify the
   `benchmark/datasets/...` to `/task/datasets/` mapping and export paths.
5. Obtain documented per-input rights and independent chemistry review of the
   coordinate convention, units, PDB record-preservation requirements, rounding
   and tolerance. Freeze positive/negative controls before any evaluator run.
6. Separately authorize the trusted reference/evaluator controls and verify
   image isolation, logs and verdict parsing. A solver/model run requires a
   later, separate approval and a fresh gold-free environment; never launch it
   from this gold-exposed curator session.

The current-source PDB and transform examples have verified local hashes, but
are not verified image inputs and have UNKNOWN redistribution rights. The
metadata evaluator's 0.1-Angstrom RMSD threshold is not scientific approval.
No retrieval, image inspection, task execution or evaluator control is
authorized by this checklist update.
