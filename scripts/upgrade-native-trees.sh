#!/usr/bin/env bash
set -euo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$root"
map="unreal/Content/Maps/Hole12.umap"
[[ -f "$map" && -f data/unreal/hole12/landscape.json ]] || {
  echo "Existing Hole12 map and original landscape export required." >&2
  exit 1
}
mkdir -p failed_maps data/setup
lock="data/setup/lock"
if ! mkdir "$lock"; then
  echo "Another setup may be running; confirm before removing $lock." >&2
  exit 1
fi
trap 'rmdir "$lock"' EXIT
stamp="$(date +%Y%m%d-%H%M%S)-$$"
backup="failed_maps/Hole12-before-native-trees-$stamp.umap"
cp -p "$map" "$backup"
echo "Map backup: $backup"
export AIGOLFER_NATIVE_TREE_MARKER="$root/data/setup/native-trees-$stamp.complete"
export AIGOLFER_LANDSCAPE_MANIFEST="$root/data/unreal/hole12/landscape.json"
log="data/setup/native-trees-$stamp.log"
echo "Setup log: $log"
UNREAL_SKIP_BUILD="${UNREAL_SKIP_BUILD:-1}" bash scripts/run-unreal-hole12.sh editor -unattended -nosound \
  "-ExecutePythonScript=$root/unreal/Content/Python/install_native_trees.py" \
  "-abslog=$root/$log"
if [[ ! -f "$AIGOLFER_NATIVE_TREE_MARKER" ]]; then
  echo "Native tree upgrade did not complete. See $log; previous map backup: $backup" >&2
  exit 1
fi
echo "Native tree upgrade complete. Run bash scripts/setup-hole12.sh --play"
