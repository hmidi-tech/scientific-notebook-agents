# Integration and publication review

`integration/team-work-20261119` combines Mohamed Amine Hmidi's pilot branch
(`cb0257a`) and Mohamed Yebari's work on `main` (`cfbb313`), preserving both
parents and their common ancestor (`97ec586`). The integration is submitted for
team review against `main`.

For subsequent work, follow [CONTRIBUTING.md](../CONTRIBUTING.md). Review the
proposed files with `git diff --cached --name-status` and inspect the staged
diff before committing. Check credentials, raw and third-party data, gold and
reference material, generated files, and licensing. CI covers the package and
offline tests.

Yebari's raw inputs, previews and data-derived files remain available in the
existing restricted history and in the integration author's ignored working
copies. The integrated tip keeps the solver source and a receipt with original
paths and SHA-256 hashes. Existing Git objects remain reachable by users with
repository access. Keep repository visibility and collaborator scope unchanged
pending a review of the historical artifacts and their rights. See the
[artifact receipt](../reports/d3-team-integration-20261119.json) and
[data provenance](DATA_PROVENANCE.md).

The [publishing checklist](PUBLISHING_CHECKLIST.md) is a manual runbook.
The earlier grouped staging proposal is retained in commit `cb0257a`.
