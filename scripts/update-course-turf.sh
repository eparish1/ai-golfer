#!/usr/bin/env bash
# Refresh Augusta (albedo only) and Pebble (same turf-weight budget).
set -euo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$root"
if [[ $# -gt 1 ]]; then echo 'Select one course.' >&2; exit 2; fi
case "${1:---all}" in
  --help) echo 'Usage: bash scripts/update-course-turf.sh [--all|--augusta|--pebble]'; exit 0;;
  --all|--augusta|--pebble) mode="${1:---all}";;
  *) echo 'Select --all, --augusta or --pebble.' >&2; exit 2;;
esac
maps=(AugustaFrontNine AugustaBackNine AugustaBackNineSmooth)
exports=(front-nine back-nine back-nine-smooth)
installed=()
if [[ "$mode" != --pebble ]]; then
  for i in "${!maps[@]}"; do
    if [[ -f "unreal/Content/Maps/${maps[i]}.umap" ]]; then
      manifest="$root/data/unreal/${exports[i]}/landscape.json"
      [[ -f "$manifest" ]] || { echo "Missing prepared export: $manifest" >&2; exit 1; }
      installed+=("$i")
    fi
  done
fi
need_build="${UNREAL_SKIP_BUILD:-0}"
if [[ "${installed[0]+set}" == set ]]; then
  source "$root/scripts/turf-python.sh"
  for i in "${installed[@]}"; do
    "$py" -I - "$root/course-tools" "$root/data/unreal/${exports[i]}/landscape.json" <<'PY'
import sys
sys.path.insert(0,sys.argv[1])
from course_turf_polish import build_augusta
info=build_augusta(sys.argv[2])
print(f"Augusta turf bake: {info['changed']:,} changed texels at original resolution")
PY
  done
  mkdir -p failed_maps
  backup="$(mktemp -d "$root/failed_maps/CourseTurf.XXXXXX")"
  setup="$(mktemp -d "${TMPDIR:-/tmp}/aigolfer-turf.XXXXXX")"
  trap 'rm -f "$setup/saved"; rmdir "$setup"' EXIT
  for i in "${installed[@]}"; do cp -p "unreal/Content/Maps/${maps[i]}.umap" "$backup/"; done
  echo "Augusta map backups: $backup"
  export AIGOLFER_SETUP_MARKER="$setup/saved"
  for i in "${installed[@]}"; do
    name="${maps[i]}"
    export AIGOLFER_MAP_TARGET="/Game/Maps/$name"
    export AIGOLFER_LANDSCAPE_MANIFEST="$root/data/unreal/${exports[i]}/landscape.json"
    rm -f "$AIGOLFER_SETUP_MARKER"
    log="$backup/$name.editor.log"
    if ! UNREAL_SKIP_BUILD="$need_build" bash scripts/run-unreal-hole12.sh editor -unattended -nosound \
        "-ExecutePythonScript=$root/unreal/Content/Python/install_augusta_turf.py" >"$log" 2>&1 ||
        [[ ! -f "$AIGOLFER_SETUP_MARKER" || "$(cat "$AIGOLFER_SETUP_MARKER")" != "$AIGOLFER_MAP_TARGET" ]]; then
      grep -Ei 'LogPython: Error|Traceback|RuntimeError:|Fatal error:| error:' "$log" | tail -n 20 >&2 || true
      echo "Editor did not confirm $name. Log: $log" >&2
      exit 1
    fi
    echo "Ready: $AIGOLFER_MAP_TARGET"
    need_build=1
  done
elif [[ "$mode" == --augusta ]]; then
  echo 'No installed Augusta maps found.' >&2; exit 1
fi
if [[ "$mode" == --pebble ]] || { [[ "$mode" == --all ]] &&
    [[ -f unreal/Content/Maps/PebbleBeachFrontNine.umap || -f unreal/Content/Maps/PebbleBeachBackNine.umap ]]; }; then
  UNREAL_SKIP_BUILD="$need_build" bash scripts/update-pebble-visuals.sh
elif [[ "${installed[0]+set}" != set ]]; then
  echo 'No installed course maps found.' >&2; exit 1
fi
