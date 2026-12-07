# Shared Pillow/NumPy bootstrap. Source from a script that sets root.
ready() { "$1" -I -c 'import numpy; from PIL import Image; assert hasattr(Image,"Resampling")' >/dev/null 2>&1; }
py=""
for candidate in "${PYTHON_BIN:-$root/.venv/bin/python}" "$root/data/turf-runtime/venv/bin/python" python3; do
  if command -v "$candidate" >/dev/null 2>&1 && ready "$candidate"; then py="$candidate"; break; fi
done
if [[ -z "$py" ]]; then
  venv="$root/data/turf-runtime/venv"
  command -v python3 >/dev/null || { echo 'Install Python 3 for the scenery baker.' >&2; exit 1; }
  py="$venv/bin/python"
  if [[ ! -x "$py" ]]; then python3 -I -m venv "$venv"; fi
  echo 'Installing Pillow and NumPy into the project-local turf environment.'
  "$py" -I -m pip install --requirement "$root/course-tools/requirements-turf.txt"
  ready "$py" || { echo 'Scenery baking needs Pillow and NumPy.' >&2; exit 1; }
fi
