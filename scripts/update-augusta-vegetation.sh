#!/usr/bin/env bash
# One update for pines, shrubs and ornamentals on the installed Augusta maps.
set -euo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$root"
if [[ "${1:-}" == --help ]]; then
  echo 'Usage: bash scripts/update-augusta-vegetation.sh (all installed Augusta maps)'
  exit 0
fi
[[ $# == 0 ]] || { echo 'For one map, use the pine or garden updater directly.' >&2; exit 2; }
source "$root/scripts/turf-python.sh"
export PYTHON_BIN="$py"
bash scripts/update-augusta-pines.sh
UNREAL_SKIP_BUILD=1 bash scripts/update-augusta-garden.sh
