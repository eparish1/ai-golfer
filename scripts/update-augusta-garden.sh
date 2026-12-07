#!/usr/bin/env bash
# Update saved artwork without baking the course or changing plant placement.
set -euo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$root"
case "${1:-}" in
  "") choices=(AugustaFrontNine AugustaBackNineSmooth AugustaBackNine);;
  --front) choices=(AugustaFrontNine);;
  --back) choices=(AugustaBackNine AugustaBackNineSmooth);;
  --smooth) choices=(AugustaBackNineSmooth);;
  --help) echo 'Usage: bash scripts/update-augusta-garden.sh [--front|--back|--smooth]'; exit 0;;
  *) echo "Unknown garden update option: $1" >&2; exit 2;;
esac
[[ $# -le 1 ]] || { echo "Select one option." >&2; exit 2; }
maps=()
for name in "${choices[@]}"; do
  if [[ -f "unreal/Content/Maps/$name.umap" ]]; then maps+=("$name"); fi
done
[[ "${maps[0]+set}" == set ]] || { echo 'No selected Augusta maps are installed.' >&2; exit 1; }
source "$root/scripts/turf-python.sh"
assets="$root/data/vegetation/augusta_garden_v1"
"$py" -I - "$root/course-tools" "$assets" <<'PY'
import sys
sys.path.insert(0,sys.argv[1])
from build_augusta_garden import build, OLD
for a in build(sys.argv[2]):
    print(f"{a['role']}: {a['triangle_count']} triangles (was {OLD[a['role']][3]})")
PY
mkdir -p failed_maps
backup="$(mktemp -d "$root/failed_maps/AugustaGarden.XXXXXX")"
setup="$(mktemp -d "${TMPDIR:-/tmp}/aigolfer-garden.XXXXXX")"
trap 'rm -f "$setup/saved"; rmdir "$setup"' EXIT
for name in "${maps[@]}"; do cp -p "unreal/Content/Maps/$name.umap" "$backup/$name.umap"; done
echo "Map backups: $backup"
export AIGOLFER_SETUP_MARKER="$setup/saved" AIGOLFER_GARDEN_ASSETS="$assets/assets.json"
need_build="${UNREAL_SKIP_BUILD:-0}"
for name in "${maps[@]}"; do
  export AIGOLFER_MAP_TARGET="/Game/Maps/$name"
  rm -f "$AIGOLFER_SETUP_MARKER"
  log="$backup/$name.editor.log"
  if ! UNREAL_SKIP_BUILD="$need_build" bash scripts/run-unreal-hole12.sh editor -unattended -nosound \
      "-ExecutePythonScript=$root/unreal/Content/Python/install_augusta_garden.py" >"$log" 2>&1 ||
      [[ ! -f "$AIGOLFER_SETUP_MARKER" || "$(cat "$AIGOLFER_SETUP_MARKER")" != "$AIGOLFER_MAP_TARGET" ]]; then
    grep -Ei 'LogPython: Error|Traceback|RuntimeError:|Fatal error:| error:' "$log" | tail -n 20 >&2 || true
    echo "Editor did not confirm $name. Log: $log" >&2
    exit 1
  fi
  grep -F 'Augusta garden:' "$log" | tail -n1 || true
  echo "Ready: $AIGOLFER_MAP_TARGET"
  need_build=1
done
