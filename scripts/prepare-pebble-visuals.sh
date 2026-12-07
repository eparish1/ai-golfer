#!/usr/bin/env bash
set -euo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$root"
[[ $# == 1 && -f "$1" ]] || { echo 'Usage: prepare-pebble-visuals.sh /path/to/landscape.json' >&2; exit 2; }
source "$root/scripts/turf-python.sh"
"$py" -I - "$root/course-tools" "$1" <<'BAKE'
import sys
from pathlib import Path
sys.path.insert(0,sys.argv[1])
from pebble_coastal_trees import build_meshes,build_placements
from pebble_visual_ground import build
m=Path(sys.argv[2])
build(m)
models=build_meshes()
trees=build_placements(m)
print(f"Pebble visual bake: {len(trees)} tree placements, {len(models)} shared meshes")
BAKE
