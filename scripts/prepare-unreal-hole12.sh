#!/usr/bin/env bash
set -euo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$root"
python_bin="${PYTHON_BIN:-python3}"
detail="${HOLE12_DATA_DIR:-$root/data/hole12}"
out="${UNREAL_HOLE12_DATA_DIR:-$root/data/unreal/hole12}"
if [[ "${UNREAL_REBUILD_SURFACES:-0}" == "1" ]]; then
  full="${AUGUSTA_DATA_DIR:-$root/data/augusta}"
  "$python_bin" course-tools/build_osm_scenery.py --course "$detail/course.json" --output-dir "$detail" --osm-json "$full/osm-source.json" --surface-spacing "${UNREAL_SURFACE_SPACING:-0.5}"
fi
for file in course.json surface.png scenery.json viewpoint.json; do
  if [[ ! -f "$detail/$file" ]]; then
    echo "Missing $detail/$file; generate Hole 12 course/scenery first (see docs/UNREAL.md)." >&2
    exit 1
  fi
done
args=(--course "$detail/course.json" --surface "$detail/surface.png" --scenery "$detail/scenery.json" --viewpoint "$detail/viewpoint.json" --size "${UNREAL_LANDSCAPE_SIZE:-1009}" --output-dir "$out")
if [[ -n "${UNREAL_WATER_LEVELS:-}" ]]; then
  args+=(--water-levels "$UNREAL_WATER_LEVELS")
fi
if [[ "${UNREAL_ART_DIRECTION:-1}" == "1" ]]; then
  args+=(--art-direction)
fi
if [[ -n "${UNREAL_BUNKER_DEPTH:-}" ]]; then
  args+=(--bunker-depth "$UNREAL_BUNKER_DEPTH")
fi
bridge="${UNREAL_BRIDGE_CONFIG:-$detail/bridge-config.json}"
if [[ -f "$bridge" ]]; then
  args+=(--bridge-config "$bridge")
elif [[ -n "${UNREAL_BRIDGE_CONFIG:-}" ]]; then
  echo "Missing requested bridge config: $bridge" >&2
  exit 1
fi
args+=(--solar-time "${UNREAL_SOLAR_TIME:-2026-04-10T14:30:00-04:00}")
exec "$python_bin" course-tools/export_unreal.py "${args[@]}"
