#!/usr/bin/env bash
set -euo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$root"
python_bin="${PYTHON_BIN:-python3}"
full="${AUGUSTA_DATA_DIR:-$root/data/augusta}"
detail="${HOLE12_DATA_DIR:-$root/data/hole12}"
materials="${MATERIALS_DIR:-$root/data/materials}"
mkdir -p "$full" "$detail" "$materials"
full="$(cd "$full" && pwd)"
detail="$(cd "$detail" && pwd)"
materials="$(cd "$materials" && pwd)"
if [[ ! -f "$full/course.json" ]]; then
  "$python_bin" course-tools/build_augusta.py --output-dir "$full"
fi
if [[ ! -f "$detail/course.json" || ! -f "$detail/viewpoint.json" ]]; then
  hole_args=()
  if [[ -n "${HOLE12_OSM_WAY_ID:-}" ]]; then
    hole_args+=(--osm-way-id "$HOLE12_OSM_WAY_ID")
  fi
  "$python_bin" course-tools/build_hole12.py --full-course "$full/course.json" --output-dir "$detail" "${hole_args[@]}"
fi
if [[ ! -f "$detail/surface.png" || ! -f "$detail/scenery.json" ]]; then
  if [[ ! -f "$full/osm-source.json" ]]; then
    "$python_bin" course-tools/build_osm_scenery.py --course "$full/course.json" --output-dir "$full"
  fi
  "$python_bin" course-tools/build_osm_scenery.py --course "$detail/course.json" --output-dir "$detail" --osm-json "$full/osm-source.json"
fi
if [[ ! -f "$materials/manifest.json" ]]; then
  "$python_bin" course-tools/fetch_materials.py --output-dir "$materials"
fi
asset_args=()
if [[ -n "${TREE_MODEL:-}" ]]; then
  asset_args+=(--tree-model "$TREE_MODEL")
fi
exec "$root/scripts/run-game.sh" "$@" -- --course "$detail/course.json" --surface-map "$detail/surface.png" --scenery "$detail/scenery.json" --viewpoint "$detail/viewpoint.json" --materials "$materials" --grass "${asset_args[@]}"
