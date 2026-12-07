#!/usr/bin/env bash
# Separate Pebble course; never rebuild or overwrite an existing map.
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
cd "$root"
py="${PYTHON_BIN:-$root/.venv/bin/python}"
prepare=0
install=0
missing=1
hole=""
profile=air
osm_args=()
while [[ $# -gt 0 ]]; do
  case "$1" in
    --help)
      echo 'Usage: bash scripts/play-pebble-beach.sh [--hole 1..18] [--profile air|air-lite|standard] [--stats] [--player "Name"] [--install-only | --prepare-only | --no-build-missing] [--osm-json FILE]'; exit 0;;
    --install-only) install=1; shift;;
    --prepare-only) prepare=1; shift;;
    --no-build-missing) missing=0; shift;;
    --stats) export AIGOLFER_SHOW_FRAME_STATS=1; shift;;
    --player|--hole|--profile|--osm-json)
      [[ $# -ge 2 && -n "$2" && "$2" != --* ]] || { echo "Missing $1 value." >&2; exit 2; }
      case "$1" in
        --player) export AIGOLFER_PLAYER_NAME="$2";;
        --hole)
          [[ "$2" =~ ^([1-9]|1[0-8])$ ]] || { echo "Choose a hole from 1 through 18." >&2; exit 2; }
          hole="$2";;
        --profile)
          case "$2" in air|air-lite|standard) profile="$2";; *) echo 'Unknown quality profile.' >&2; exit 2;; esac;;
        --osm-json) osm_args=(--osm-json "$2");;
      esac
      shift 2;;
    *) echo "Unknown Pebble Beach option: $1" >&2; exit 2;;
  esac
done
if [[ "$prepare" == 1 && "$missing" == 0 ]]; then
  echo 'Choose --prepare-only or --no-build-missing, not both.' >&2; exit 2
fi
if [[ "$install" == 1 && ( "$prepare" == 1 || -n "$hole" ) ]]; then
  echo 'Use --install-only without --prepare-only or --hole to install both nines.' >&2; exit 2
fi
if ! "$py" -c 'import rasterio, shapely; assert hasattr(shapely,"constrained_delaunay_triangles")'; then
  echo 'Use project Python with course-tools/requirements.txt and shapely>=2.1 installed.' >&2; exit 1
fi
export AIGOLFER_QUALITY_PROFILE="$profile"
export AIGOLFER_POLYGON_WATER=1 AIGOLFER_SAFE_LIGHTING=1
export AIGOLFER_SKIP_GENERATED_TURF=1 AIGOLFER_SKIP_AMBIENCE=1
unset AIGOLFER_BENCHMARK_TREE_PATHS AIGOLFER_PLANTING_OVERRIDE AIGOLFER_REQUIRE_FLOWERS AIGOLFER_SKIP_WATER
unset AIGOLFER_TREE_MESH AIGOLFER_BROADLEAF_MESH AIGOLFER_VEGETATION_MANIFEST
sides=(front back)
if [[ -n "$hole" ]]; then
  if [[ "$hole" -le 9 ]]; then sides=(front); else sides=(back); fi
fi
scratch="$(mktemp -d "${TMPDIR:-/tmp}/aigolfer-pebble.XXXXXX")"
trap 'rm -f "$scratch/saved"; rmdir "$scratch"' EXIT
export AIGOLFER_SETUP_MARKER="$scratch/saved"
need_build="${UNREAL_SKIP_BUILD:-0}"
for side in "${sides[@]}"; do
  if [[ "$side" == front ]]; then code=Front; first=1; else code=Back; first=10; fi
  target="/Game/Maps/PebbleBeach${code}Nine"
  map="$root/unreal/Content/Maps/PebbleBeach${code}Nine.umap"
  out="$root/data/unreal/pebble-$side-nine"
  export AIGOLFER_MAP_TARGET="$target" AIGOLFER_LANDSCAPE_MANIFEST="$out/landscape.json"
  if [[ ! -e "$map" && "$prepare" == 0 && "$missing" == 0 ]]; then
    echo "Missing $target. Run again without --no-build-missing." >&2; exit 1
  fi
  if [[ ! -f "$out/landscape.json" || ! -f "$out/play_surface.bin" || ! -f "$out/water-smooth-install.json" ]]; then
    if [[ -e "$map" || "$missing" == 0 ]]; then
      echo "Missing prepared data for $target. Restore its original export; the saved map has not been touched." >&2; exit 1
    fi
    echo "Preparing Pebble Beach's $side nine from elevation and course data."
    "$py" course-tools/build_pebble.py --nine "$side" ${osm_args[@]+"${osm_args[@]}"}
  fi
  "$py" - "$out" "$first" <<'CHECK'
import sys
sys.path.insert(0,"course-tools")
from validate_full_round_inputs import validate
validate(sys.argv[1],int(sys.argv[2]),"pebble")
CHECK
  if [[ "$prepare" == 1 || -e "$map" ]]; then continue; fi
  "$py" course-tools/validate_unreal_export.py "$out/landscape.json"
  bash scripts/prepare-pebble-visuals.sh "$out/landscape.json"
  rm -f "$AIGOLFER_SETUP_MARKER"
  UNREAL_SKIP_BUILD="$need_build" bash scripts/run-unreal-hole12.sh editor -unattended -nosound \
    "-ExecutePythonScript=$root/unreal/Content/Python/generate_hole12_map.py"
  if [[ ! -f "$map" || ! -f "$AIGOLFER_SETUP_MARKER" || "$(cat "$AIGOLFER_SETUP_MARKER")" != "$target" ]]; then
    echo "Editor did not confirm $target; no existing map was overwritten." >&2; exit 1
  fi
  need_build=1
done
if [[ "$prepare" == 1 ]]; then exit 0; fi
if [[ "$install" == 1 ]]; then
  echo 'Pebble Beach is ready in the clubhouse.'
  exit 0
fi
game=(-GolfFullRound)
if [[ -z "$hole" ]]; then
  export AIGOLFER_MAP_TARGET=/Game/Maps/PebbleBeachFrontNine
  echo 'Pebble Beach: 18 holes, starting on No. 1.'
else
  game=("-Hole=$hole")
  echo "Pebble Beach: practice on No. $hole."
fi
UNREAL_SKIP_BUILD="$need_build" bash scripts/run-unreal-hole12.sh play "${game[@]}" --commentary=off
