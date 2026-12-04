#!/usr/bin/env bash
set -euo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$root"
data_dir="${AUGUSTA_DATA_DIR:-$root/data/augusta}"
mkdir -p "$data_dir"
data_dir="$(cd "$data_dir" && pwd)"
python_bin="${PYTHON_BIN:-python3}"
if [[ ! -f "$data_dir/course.json" ]]; then
  "$python_bin" course-tools/build_augusta.py --spacing "${AUGUSTA_SPACING:-5}" --output-dir "$data_dir"
fi
if [[ ! -f "$data_dir/surface.png" || ! -f "$data_dir/scenery.json" ]]; then
  if [[ -f "$data_dir/osm-source.json" ]]; then
    "$python_bin" course-tools/build_osm_scenery.py --course "$data_dir/course.json" --output-dir "$data_dir" --osm-json "$data_dir/osm-source.json"
  else
    "$python_bin" course-tools/build_osm_scenery.py --course "$data_dir/course.json" --output-dir "$data_dir"
  fi
fi
exec "$root/scripts/run-game.sh" "$@" -- --course "$data_dir/course.json" --surface-map "$data_dir/surface.png" --scenery "$data_dir/scenery.json"
