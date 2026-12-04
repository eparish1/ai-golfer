#!/usr/bin/env bash
set -euo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$root"
python_bin="${PYTHON_BIN:-python3}"
detail="${HOLE12_DATA_DIR:-$root/data/hole12}"
out="${UNREAL_HOLE12_DATA_DIR:-$root/data/unreal/hole12}"
for file in course.json surface.png scenery.json viewpoint.json; do
  if [[ ! -f "$detail/$file" ]]; then
    echo "Missing $detail/$file; generate Hole 12 course/scenery first (see docs/UNREAL.md)." >&2
    exit 1
  fi
done
exec "$python_bin" course-tools/export_unreal.py --course "$detail/course.json" --surface "$detail/surface.png" --scenery "$detail/scenery.json" --viewpoint "$detail/viewpoint.json" --size "${UNREAL_LANDSCAPE_SIZE:-505}" --output-dir "$out"
