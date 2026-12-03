#!/usr/bin/env bash
set -euo pipefail

project_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)"
upstream_commit="5c981359b0e1cde597e7f1142bb8ddc7ea0c3cdb"
source_repo="https://github.com/OSU-NLP-Group/D3-Gym.git"
destination="$project_root/external/D3-Gym"
patch_file="$project_root/patches/d3_gym/open_model_workflow.patch"

usage() {
  echo "Usage: $0 [--source REPOSITORY] [--destination DIRECTORY]" >&2
}

while (($#)); do
  case "$1" in
    --source|--destination)
      if (($# < 2)); then usage; exit 2; fi
      if [[ "$1" == --source ]]; then source_repo="$2"; else destination="$2"; fi
      shift 2
      ;;
    *) usage; exit 2 ;;
  esac
done

if [[ -e "$destination" || -L "$destination" ]]; then
  echo "Destination already exists: $destination" >&2
  exit 1
fi

git clone --no-checkout -- "$source_repo" "$destination"
git -C "$destination" checkout --detach "$upstream_commit"
if [[ "$(git -C "$destination" rev-parse HEAD)" != "$upstream_commit" ]]; then
  echo "Upstream commit mismatch" >&2
  exit 1
fi
git -C "$destination" apply --check "$patch_file"
git -C "$destination" apply "$patch_file"
echo "D3-Gym integration ready at $destination"
