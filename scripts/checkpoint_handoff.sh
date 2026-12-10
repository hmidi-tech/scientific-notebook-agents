#!/usr/bin/env bash
# Re-execute new waves, check the caps, build a handoff for the latest union.
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONDONTWRITEBYTECODE=1
PY="${SNA_PYTHON:-$HOME/miniforge3/envs/ml26/bin/python}"
read -r total union < <("$PY" -c 'import json,pathlib
s=json.load(open("deliverables/diversified-production/state.json"))
r=pathlib.Path(s["latest_report"]); a=json.load(open(r))["archive"]
print(s["total_after_union"], r.parent / a["union_zip"])')
"$PY" scripts/verify_union_caps.py "$union" > ".local/caps-$total.json"
ledgers=(--ledger .local/reexecution-759)
for dir in deliverables/diversified-production/0*; do
  wave="$(basename "$dir")"
  (( 10#${wave%%-*} > 6 )) || continue
  delta="$(find "$dir" -name '*-new-validated-tasks.zip' ! -name '0-*')"
  [[ -n "$delta" ]] || continue
  out=".local/reexecution-${wave}"
  [[ "$wave" =~ ^0(07|08|09|10)- ]] && out=".local/reexecution-${wave%-methods}"
  if [[ ! -f "$out/reexecution-ledger.json" ]]; then
    "$PY" scripts/reexecute_references.py --union "$delta" --output "$out" --workers 8 >/dev/null
  fi
  ledgers+=(--ledger "$out")
done
target="deliverables/handoff-antonio-20261210-$total"
if [[ ! -f "$target/SHA256SUMS" ]]; then
  "$PY" scripts/build_antonio_handoff.py --output "$target" "${ledgers[@]}" > ".local/build-$total.log"
fi
cp ".local/caps-$total.json" "$target/caps-check.json"
(cd "$target" && { grep -q ' caps-check.json$' SHA256SUMS || sha256sum caps-check.json >> SHA256SUMS; })
(cd "$target" && sha256sum --quiet -c SHA256SUMS)
echo "$target" > deliverables/HANDOFF_LATEST.txt
echo "CHECKPOINT $target caps_ok; $(tail -1 ".local/build-$total.log" 2>/dev/null)"
