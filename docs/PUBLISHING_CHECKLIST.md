# Manual initial-commit and private-publishing checklist

Prepared on 17 November 2026. **None of the mutations below has been executed by
the coding agent.** Run steps individually after review and explicit user
authorization. Stop on an unexpected result. Do not run this page as one script.
This repository already exists; do not run git init, clone over it, or add a
second repository. Read CONTRIBUTING.md for the continuing team workflow.

## 1. Inspect the existing local repository

```bash
cd /home/amine/Projects_WSL/project2ML
pwd -P
git rev-parse --show-toplevel
git status --short --branch
git symbolic-ref --short HEAD
git remote
git diff --cached --name-only
```

Expected preparation state: main, no commit/remote and an empty index. A blank
git diff does not mean a clean tree when files are untracked. Avoid printing
credential-bearing remote URLs; remote names are sufficient at this stage.

## 2. Set only the local author identity

Preflight currently detects an author identity. Review it locally before deciding
to change it; the coding agent has not changed it. If configuration is needed,
replace both values with the author's chosen identity before running:

```bash
git config --local user.name "YOUR CHOSEN AUTHOR NAME"
git config --local user.email "YOUR CHOSEN COMMIT EMAIL"
```

Use a verified GitHub no-reply email if preferred. Do not alter global Git
settings or choose an identity for another contributor.

## 3. Review candidates without staging

```bash
cat docs/INITIAL_COMMIT_FILES.txt
python scripts/review_initial_commit.py
git ls-files --others --exclude-standard
git status --short --ignored
bash scripts/reproduce_local.sh
```

The list is explicit, not permission to run git add. Read the listed files,
including source metadata, synthetic receipts and local operator briefs.
The audit checks path safety, ignored paths, size and common credential patterns;
it does not prove the absence of every possible secret or confidential content.
Zone.Identifier metadata, IDE settings, raw data and host-specific diagnostics
must stay excluded. Do not add ignored files with --force.

## 4. Stage the reviewed list and create the first local commit

**User execution only, after steps 1–3 pass and the complete list is approved:**

```bash
git add --pathspec-from-file=docs/INITIAL_COMMIT_FILES.txt
git diff --cached --check
git diff --cached --stat
git diff --cached --name-only
git diff --cached
```

Review that staged content again before continuing. Regenerated files can differ
from an earlier audit. Then, and only then:

```bash
git commit -m "Initialize reproducible Scientific Notebook Agents research repository"
git show --stat --oneline HEAD
git status --short --branch
```

Do not use git add . or git add -A as a substitute for the explicit list.

## 5. Create a private remote with GitHub CLI

This is a separate publication decision involving authentication and an external
write. Confirm ownership, private visibility and intended collaborators first.
GitHub CLI 2.45.0 is installed; create/api/view help was inspected locally.
Authentication, account plan and organization permissions have not been checked.

Replace the account/organization placeholder; do not enter tokens in commands:

```bash
repo_owner='YOUR_APPROVED_GITHUB_ACCOUNT_OR_ORGANIZATION'
repo_name='scientific-notebook-agents'
gh auth status
git remote
gh repo create "$repo_owner/$repo_name" --private --source=. --remote=origin --description "EPFL CS-433 ML4Science: Scientific Notebook Agents"
gh api "repos/$repo_owner/$repo_name" --jq '{full_name, private, default_branch}'
```

Stop if a remote/repository already exists or private is not true. Review which
account gh uses. Do not use --push, --public, --clone, --add-readme or an automatic
license template: repository creation and pushing are intentionally separate.
If authentication is missing, complete it manually; never display or paste tokens.
See the [official gh repo create manual](https://cli.github.com/manual/gh_repo_create).

## 6. Push main, then protect the integration branch

After verifying the approved remote and its private visibility:

```bash
git push --set-upstream origin main
```

This initial bootstrap precedes branch protection because main must exist.
For an account supporting protection of private repositories, an authorized
administrator can review the supplied policy and apply it:

```bash
cat docs/configs/main_branch_protection.json
gh api --method PUT -H "Accept: application/vnd.github+json" "repos/$repo_owner/$repo_name/branches/main/protection" --input docs/configs/main_branch_protection.json
gh api "repos/$repo_owner/$repo_name/branches/main/protection" --jq '{enforce_admins, required_pull_request_reviews, allow_force_pushes, allow_deletions}'
```

The policy requires one peer approval, dismisses stale reviews, applies to admins,
and disables force pushes/deletion. No required CI contexts are configured because
this project has no hosted CI workflow. Protection is not active until the API
operation succeeds and its returned settings are reviewed.

Private-repository branch protection depends on the hosting plan. If unsupported,
keep the repository private and document that protection is currently a team
policy. Agree on suitable hosting before claiming enforcement; do not make it
public or purchase a plan automatically.
[GitHub protected-branch documentation](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches),
[branch-protection REST contract](https://docs.github.com/en/rest/branches/branch-protection#update-branch-protection).

## 7. Invite the two teammates and the supervisor

First confirm actual GitHub usernames and the desired access with each person.
The placeholders below are not inferred account names:

```bash
teammate_one='YEBARI_CONFIRMED_GITHUB_USERNAME'
teammate_two='BENSAID_CONFIRMED_GITHUB_USERNAME'
supervisor='LOPARDO_CONFIRMED_GITHUB_USERNAME'
```

**Organization-owned repository:** after approval, grant student write access
and supervisor read access unless another role was explicitly agreed:

```bash
gh api --method PUT -H "Accept: application/vnd.github+json" "repos/$repo_owner/$repo_name/collaborators/$teammate_one" -f permission=push --silent
gh api --method PUT -H "Accept: application/vnd.github+json" "repos/$repo_owner/$repo_name/collaborators/$teammate_two" -f permission=push --silent
gh api --method PUT -H "Accept: application/vnd.github+json" "repos/$repo_owner/$repo_name/collaborators/$supervisor" -f permission=pull --silent
```

**Personal-account repository:** the permission parameter is organization-only.
Only use the following alternative if collaborator access, including the
supervisor's write-capable access, has been agreed. If read-only access is needed,
use an approved organization-owned repository instead; do not silently broaden access.

```bash
gh api --method PUT -H "Accept: application/vnd.github+json" -H "Content-Length: 0" "repos/$repo_owner/$repo_name/collaborators/$teammate_one" --silent
gh api --method PUT -H "Accept: application/vnd.github+json" -H "Content-Length: 0" "repos/$repo_owner/$repo_name/collaborators/$teammate_two" --silent
gh api --method PUT -H "Accept: application/vnd.github+json" -H "Content-Length: 0" "repos/$repo_owner/$repo_name/collaborators/$supervisor" --silent
```

Run one ownership variant only. Invitations notify people and generally require
acceptance; an invitation is not confirmed access. Verify accepted collaborators
and pending invitations separately:

```bash
gh api "repos/$repo_owner/$repo_name/collaborators" --jq '.[].login'
gh api "repos/$repo_owner/$repo_name/invitations" --jq '.[].invitee.login'
```

[GitHub collaborator API](https://docs.github.com/en/rest/collaborators/collaborators#add-a-repository-collaborator).
No invitation, remote creation, push or permission change is part of the current
local preparation. Keep data/license and research-isolation approvals separate.
