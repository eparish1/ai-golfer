#!/usr/bin/env bash
set -euo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$root"
[[ $# == 1 && -f "$1" ]] || { echo 'Usage: prepare-pebble-visuals.sh /path/to/landscape.json' >&2; exit 2; }
ready() { "$1" -I -c 'import numpy; from PIL import Image; assert hasattr(Image,"Resampling")' >/dev/null 2>&1; }
py=""
for candidate in "${PYTHON_BIN:-$root/.venv/bin/python}" "$root/data/turf-runtime/venv/bin/python" python3; do
  if command -v "$candidate" >/dev/null 2>&1 && ready "$candidate"; then py="$candidate"; break; fi
done
if [[ -z "$py" ]]; then
  venv="$root/data/turf-runtime/venv"
  command -v python3 >/dev/null || { echo 'Install Python 3 for the Pebble scenery baker.' >&2; exit 1; }
  py="$venv/bin/python"
  if [[ ! -x "$py" ]]; then python3 -I -m venv "$venv"; fi
  echo 'Installing Pillow and NumPy into the project-local turf environment.'
  "$py" -I -m pip install --requirement "$root/course-tools/requirements-turf.txt"
  ready "$py" || { echo 'Pebble scenery needs Pillow and NumPy.' >&2; exit 1; }
fi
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
