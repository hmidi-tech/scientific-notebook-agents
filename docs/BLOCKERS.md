# Concrete blockers and minimum next actions

| Blocker | Evidence | Minimum action / required approval |
|---|---|---|
| Docker unavailable in the observed WSL session | `docker --version` and `docker info`: command not found | Make Docker Desktop/WSL integration available; no automatic installation |
| D3 images not available or inspected | Docker absent; no pull performed | Check size and approve one named image; no unbounded pull |
| Agent experiment not authorized | Only `codex --version` and `codex exec --help` executed | Agree task, model, runtime, calls and spending; authentication/access UNKNOWN |
| Isolated solver launcher incomplete | Public-input OCI plan tested; no agent/model session launched | Supply an audited gold-free image and model transport outside the tool sandbox; validate the OS read boundary |
| Real evaluator compatibility untested | create/start/wait/logs/rm lifecycle tested through simulation only | Verify Docker, local digest/task tag, nonroot permissions and verdict contract; separate eval differs from run_and_eval |
| Claude absent / substitution unresolved | `command -v claude` returned nothing | Ask Antonio about lab access or explicit Codex substitution; no subscription purchase |
| Real matched_tasks absent | Driver requires prepared directories; only a local fixture exists | Obtain 1–2 examples with provenance/licenses; do not pass raw repository URLs to the driver |
| Full ZIP and database not retrieved | Metadata: 415,649,384 bytes; extracted db.sqlite: 1,492,819,968 bytes | Approve the >200 MB download and review rights; see DATA_ACCESS |
| Real schema and SQL unavailable | BLOCKED/MISSING_DATABASE receipt; REAL engine requires database/schema/version binding | Supply the approved database, inspect it, then write SQL; ask Antonio for definitions without fitting target counts |
| First commit not created | Author identity is now detected; the index remains empty | Author verifies the chosen identity and approves the explicit file list before committing |
| Official template needs confirmation | EPFL-linked Project 2 PDF returned 404 | Obtain the current template and verify page/reference limits |

Resolved engineering incidents: protected `.git` initialized through an authorized
execution; missing pytest temporary-directory parent fixed; Ruff formatting fixed.
The sandbox shell initially failed DNS resolution (`BLOCKED_NETWORK_SANDBOX`);
small authorized Zenodo API/Range requests subsequently succeeded. This does not
establish a general network outage. PMC presented a browser challenge, so the
article was read on the publisher's site.

Independent work continued. No package installation, payment, publication or
system-wide environment modification was performed. Publishing is a separate
manual procedure in `PUBLISHING_CHECKLIST.md`; account/permission requirements
must be confirmed before claiming that server-side branch protection is active.
