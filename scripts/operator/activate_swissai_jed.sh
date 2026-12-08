#!/usr/bin/env bash
# Activate the approved intake-09 tranche from an authenticated Jed terminal.
set +x
set -euo pipefail
umask 077

case "${1:-start}" in
    start|--resume|--check) mode="${1:-start}" ;;
    *) printf '%s\n' 'Usage: activate_swissai_jed.sh [--check|--resume]' >&2; exit 2 ;;
esac

release=/home/hmidi/scientific-factory/releases/intake-09
campaign=synthesis-swissai-01
scope_sha=01c6e34e4fa01ba05c2668e6aed811b1c813dfa91d1690e351b0cfef7877f1a0
policy_sha=c5eb2bb4837f7a51d9d893c8bb2ce18e67f60acf7e590986a11081b94b9d66c4
export PRODUCTION_PYTHON=/home/hmidi/scientific-factory/.runtime/jed/bin/python
cd "$release"
export PYTHONPATH="$PWD/src"
unset SWISSAI_RESEARCH_API_KEY
trap 'unset SWISSAI_RESEARCH_API_KEY' EXIT

if [[ $mode != --check ]]; then
    [[ -t 0 ]] || { printf '%s\n' 'Use an interactive Jed terminal.' >&2; exit 2; }
    printf '%s\n' 'Confirm your account can cover up to 24 requests, each with a 16 KiB input limit'
    printf '%s\n' 'and 2,048 output tokens, under the current Swiss AI quota, rate and billing terms.'
    read -r -p 'Type CONFIRMED to continue: ' confirmation
    [[ $confirmation == CONFIRMED ]] || exit 2
fi

action=$("$PRODUCTION_PYTHON" - "$mode" "$campaign" "$scope_sha" "$policy_sha" <<'PY'
from pathlib import Path
import sys

from scripts import zenodo_scitas as coordinator
from scripts.hpc.scitas_pair import production_scope
from scripts.zenodo_task_factory import atomic_json, read, recipe_key

mode, campaign, scope_sha, policy_sha = sys.argv[1:]
if not coordinator.on_jed():
    raise SystemExit("Activate this tranche on the Jed frontend.")
root = Path.cwd()
scope_path = root / "source-scope.json"
if coordinator.sha(scope_path.read_bytes()) != scope_sha:
    raise SystemExit("Release scope differs from the approved source manifest.")
coordinator.verify_manifest(root, read(root / "transfer-manifest.json"))
deployment = read(coordinator.RUNS / "deployment-scitas.json")
production_scope(deployment, policy_sha)
ids = [
    21, 2826, 2827, 4253, 4256, 4678, 5859, 5861, 5862, 6270, 6990,
    18910, 18912, 18913, 18914, 19416, 19519, 19661, 19673, 20779, 20784, 22662,
]
model_scope_sha = "872fb31ffbcd18f9aa408163c7761abec8a6b33045b71201d1dc3bd3a980332d"
state = Path(deployment["state"])
_, eligible = coordinator.inventory(
    state, coordinator.load_rights(state, deployment.get("rights", []))
)
scope = [
    {"notebook_id": nid, "notebook_sha256": eligible[nid][0]["sha256"]}
    for nid in ids
]
if recipe_key(scope) != model_scope_sha:
    raise SystemExit("Eligible notebooks differ from the approved Swiss AI scope.")
if mode == "--check":
    print("Verified intake-09, paired Stage G evidence and 22-source Swiss AI scope.")
    raise SystemExit

policy = read(root / ".runtime/mass-policy.json")
policy["model_synthesis"] = {
    "notebook_ids": ids,
    "source_scope_sha256": model_scope_sha,
    "max_requests": 24,
    "max_tokens": 2048,
    "timeout_seconds": 120,
    "external_inference_approval_reference": (
        "Operator authorization on 7 December 2026 for the initial intake-09 "
        "tranche over the pinned 22-source inference scope"
    ),
    "api_budget_approval_reference": (
        "Operator confirmed account quota, rate and billing terms in the Jed "
        "activation prompt for the approved 24-request tranche"
    ),
}
model = coordinator.approved_model_synthesis(policy, eligible)
active_policy = root / ".runtime/swissai-tranche-01-policy.json"
existing_config = coordinator.RUNS / campaign / "config.json"
if mode == "--resume" and not existing_config.is_file():
    raise SystemExit("This campaign has no configuration to resume. Use the initial command.")
if existing_config.is_file():
    existing = read(existing_config)
    if (
        existing.get("deployment", {}).get("model_synthesis") != model
        or existing.get("paired_advisor", {}).get("approval_sha256") != policy_sha
        or existing.get("hours") != 2
    ):
        raise SystemExit("Existing campaign differs from the approved tranche.")

configured = deployment.get("model_synthesis")
if configured is not None and configured != model:
    raise SystemExit("A different Swiss AI policy is already configured. Preserve the existing one.")
if configured is None:
    if existing_config.is_file():
        raise SystemExit("The campaign exists but its deployment policy is unavailable.")
    if active_policy.exists() and read(active_policy) != policy:
        raise SystemExit("The private policy already exists with different terms.")
    if not active_policy.exists():
        atomic_json(active_policy, policy)
    print("SETUP")
else:
    print("READY")
PY
)

if [[ $mode == --check ]]; then
    printf '%s\n' "$action"
    exit
fi
if [[ $action == SETUP ]]; then
    ./production.sh pair _setup --manifest-sha "$scope_sha" +        --policy .runtime/swissai-tranche-01-policy.json
fi

read -rs -p 'Existing Swiss AI Research API key: ' SWISSAI_RESEARCH_API_KEY
printf '\n'
if [[ -z $SWISSAI_RESEARCH_API_KEY || $SWISSAI_RESEARCH_API_KEY == *[[:space:]]* ]]; then
    printf '%s\n' 'Enter the existing API key as a single value.' >&2
    exit 2
fi
export SWISSAI_RESEARCH_API_KEY
if [[ $mode == --resume ]]; then
    ./production.sh resume --campaign "$campaign"
else
    ./production.sh pair _jed --campaign "$campaign" --minutes 120 +        --target 1000 --production --approval-sha "$policy_sha"
fi
