# Scientific Notebook Agents — start from the existing checkout

> **Graders and new readers: start with [README.md](README.md).** This file is
> an internal handoff note for the team's coding agents and refers to paths on
> the authors' machine.

The original setup brief preceded the local implementation. The repository now
has code, tests and synthetic evidence; do not recreate it or initialize another
Git repository. Current measurements and blockers are in docs/STATUS.md.

1. From the existing WSL checkout:

   ```bash
   conda activate ml26
   cd ~/Projects_WSL/project2ML
   pwd -P
   python --version
   git status --short --branch
   python scripts/preflight.py
   bash scripts/reproduce_local.sh
   ```

2. Read README.md for research context and CONTRIBUTING.md for collaboration.
   All repository artifacts use English; conversation with the project owner may
   remain French. The CODEX_MASTER_PROMPT.md brief records initial requirements;
   its initial-state statements must not override the current repository state.
3. For a later coding session, read CODEX_CONTINUATION_PROMPT.md, AGENTS.md,
   docs/STATUS.md and the actual working tree before changing anything. Preserve
   teammate work and keep synthetic and real evidence separate.
4. Before any first commit or sharing, review docs/INITIAL_COMMIT_FILES.txt and
   docs/PUBLISHING_CHECKLIST.md. They contain manual commands, not permission for
   an agent to stage, commit, create a remote, push or invite collaborators.

Do not bypass approvals/sandboxing. Do not download the full Zenodo archive,
pull images, use model credentials or call paid APIs without explicit approval.
No unknown scientific notebook or downloaded research program may execute in ml26.
Existing test/demo results are recorded locally; no real scientific experiment
has been completed.
