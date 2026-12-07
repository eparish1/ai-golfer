#!/usr/bin/env bash
# Opt-in material experiment for the existing front-nine map. No terrain rebake.
set -euo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$root"
if [[ $# -gt 1 ]]; then echo 'Choose --preview or --baseline.' >&2; exit 2; fi
case "${1:---preview}" in
  --preview) mode=preview;;
  --baseline) mode=baseline;;
  --help) echo 'Usage: bash scripts/update-tea-olive-turf.sh [--preview|--baseline]'; exit 0;;
  *) echo 'Choose --preview or --baseline.' >&2; exit 2;;
esac
map=unreal/Content/Maps/AugustaFrontNine.umap
[[ -f "$map" ]] || { echo 'Install the Augusta front nine first.' >&2; exit 1; }
export AIGOLFER_MAP_TARGET=/Game/Maps/AugustaFrontNine
export AIGOLFER_LANDSCAPE_MANIFEST="$root/data/unreal/front-nine/landscape.json"
export AIGOLFER_TEA_OLIVE_MODE="$mode"
if [[ "$mode" == preview ]]; then
  ready() {
    "$1" -I -c 'import numpy; from PIL import Image; assert hasattr(Image, "Resampling")' >/dev/null 2>&1
  }
  py="${PYTHON_BIN:-$root/.venv/bin/python}"
  if ! command -v "$py" >/dev/null 2>&1; then
    if [[ -n "${PYTHON_BIN:-}" ]]; then
      echo "Python not found at PYTHON_BIN=$PYTHON_BIN." >&2; exit 1
    fi
    py="$(command -v python3)" || { echo 'Install Python 3 to prepare the turf preview.' >&2; exit 1; }
  fi
  if ! ready "$py"; then
    # Never pip-install into the caller's Python (including Conda base).
    # A private reusable venv also avoids touching an existing project venv.
    venv="$root/data/turf-runtime/venv"
    bootstrap="$py"
    py="$venv/bin/python"
    if [[ ! -x "$py" ]] || ! "$py" -I -c 'import sys' >/dev/null 2>&1; then
      echo 'Creating the project-local turf Python environment.'
      "$bootstrap" -I -m venv "$venv"
    fi
    if ! ready "$py"; then
      echo 'Installing Pillow and NumPy for the turf bake (first run only).'
      "$py" -I -m pip install --requirement "$root/course-tools/requirements-turf.txt"
      ready "$py" || { echo 'Turf Python setup finished without usable Pillow and NumPy.' >&2; exit 1; }
    fi
  fi
  "$py" -I course-tools/build_tea_olive_turf.py "$AIGOLFER_LANDSCAPE_MANIFEST"
fi
mkdir -p failed_maps
backup="$(mktemp -d "$root/failed_maps/TeaOliveTurf.XXXXXX")"
cp -p "$map" "$backup/AugustaFrontNine.umap"
echo "Map backup: $backup/AugustaFrontNine.umap"
setup="$(mktemp -d "${TMPDIR:-/tmp}/aigolfer-tea-olive.XXXXXX")"
trap 'rm -f "$setup/saved"; rmdir "$setup"' EXIT
export AIGOLFER_SETUP_MARKER="$setup/saved"
log="$backup/editor.log"
if ! bash scripts/run-unreal-hole12.sh editor -unattended -nosound \
      "-ExecutePythonScript=$root/unreal/Content/Python/install_tea_olive_turf.py" >"$log" 2>&1 ||
      [[ ! -f "$AIGOLFER_SETUP_MARKER" ||
         "$(cat "$AIGOLFER_SETUP_MARKER")" != "$AIGOLFER_MAP_TARGET $mode" ]]; then
  grep -Ei 'LogPython: Error|Traceback|RuntimeError:|Fatal error:| error:' "$log" | tail -n 20 >&2 || true
  echo "Editor did not confirm the turf switch. Log: $log" >&2
  exit 1
fi
echo "Ready: Tea Olive turf $mode"
