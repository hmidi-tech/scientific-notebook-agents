#!/usr/bin/env bash
# Offline production profile: deterministic, source-grounded extraction and
# eligible local validation with provably NO external inference and NO Codex.
#
#   CAMPAIGN=experiments/runs/campaign_x bash scripts/operator/run_offline.sh \
#       [--target N] [--hours H] [--id "11264 18923"]
#
# Resumable: re-run the identical command against the same CAMPAIGN.
#
# This launcher is hardened so it cannot accidentally reach an external model or
# Codex, even if the operator's shell has credentials loaded:
#   * it unsets the Swiss AI / OpenAI / Codex credentials in the child env, so
#     no provider can be contacted and the capability probe sees no key;
#   * it forces --provider cli and --no-codex-probe, so no Codex login is probed
#     and no Swiss AI transport is selected;
#   * it pins --synthesis-route source-grounded, the fully offline POSEIDON-style
#     route (source-derived reference programs + independent oracle), which never
#     sends source material anywhere;
#   * it never passes --confirm-external, the attestation required for any
#     external inference.
# Docker-based reference/evaluator and independent solving stay local.
set -euo pipefail
cd "$(dirname "$0")/../.."

CAMPAIGN="${CAMPAIGN:-experiments/runs/campaign_offline_01}"
STATE="${STATE:-data/raw/zenodo-task-factory-phase2}"
TARGET=1000
HOURS=12
IDS=""
while [ $# -gt 0 ]; do
  case "$1" in
    --target) TARGET="$2"; shift 2;;
    --hours) HOURS="$2"; shift 2;;
    --id) IDS="$2"; shift 2;;
    *) echo "unknown arg: $1" >&2; exit 2;;
  esac
done
SECONDS_LIMIT=$(( HOURS * 3600 ))
mkdir -p "$CAMPAIGN"

ID_ARGS=()
if [ -n "$IDS" ]; then
  # shellcheck disable=SC2206
  ID_ARGS=(--source-grounded-id $IDS)
fi

# Scrub every external-inference and Codex credential from the child process so
# an accidental provider call is impossible, then launch the offline route.
# These unsets apply only to this subshell/exec, not the operator's session.
exec env -u SWISSAI_RESEARCH_API_KEY -u SWISSAI_BASE_URL \
     -u OPENAI_API_KEY -u CODEX_API_KEY -u CODEX_HOME -u ANTHROPIC_API_KEY \
  python scripts/zenodo_autoproduction.py run \
    --campaign-dir "$CAMPAIGN" \
    --state "$STATE" \
    --target "$TARGET" \
    --wall-clock-seconds "$SECONDS_LIMIT" \
    --synthesis-route source-grounded \
    --provider cli \
    --no-codex-probe \
    --offline-ok \
    "${ID_ARGS[@]}"
