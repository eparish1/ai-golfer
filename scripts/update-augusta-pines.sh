#!/usr/bin/env bash
# Upgrade project-managed pine and woodland groups on already generated nine-hole maps.
set -euo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$root"
dirs=()
case "${1:-}" in
  --help) echo 'Usage: bash scripts/update-augusta-pines.sh [--front | --back | --smooth]'; exit 0;;
  --front) dirs=(front-nine);;
  --back) dirs=(back-nine);;
  --smooth) dirs=(back-nine-smooth);;
  "") dirs=(front-nine back-nine back-nine-smooth);;
  *) echo "Unknown option: $1" >&2; exit 2;;
esac
if [[ $# -gt 1 ]]; then echo 'Select one map or omit flags for all existing maps.' >&2; exit 2; fi
py="${PYTHON_BIN:-$root/.venv/bin/python}"
maps=()
folders=()
for dir in "${dirs[@]}"; do
  case "$dir" in
    front-nine) name=AugustaFrontNine;;
    back-nine) name=AugustaBackNine;;
    back-nine-smooth) name=AugustaBackNineSmooth;;
  esac
  if [[ -f "$root/unreal/Content/Maps/$name.umap" ]]; then
    maps+=("$name")
    folders+=("$dir")
  elif [[ $# -eq 1 ]]; then
    echo "No existing $name map. Run its regular setup first." >&2; exit 1
  fi
done
if [[ "${maps[0]+set}" != set ]]; then
  echo 'No existing Augusta nine-hole maps to upgrade.' >&2; exit 1
fi
# Validate all requested data before touching even the first map.
for dir in "${folders[@]}"; do
  "$py" - "$dir" <<'PY'
import json,sys
from pathlib import Path
d=sys.argv[1]
f=Path("data/unreal")/d/"landscape.json"
m=json.loads(f.read_text())
side="front" if d=="front-nine" else "back"
first=1 if side=="front" else 10
interpolation="bilinear" if d=="back-nine" else "monotone-cubic"
if (m.get("course_id")!=f"augusta-{side}-nine" or
    [h["number"] for h in m.get("holes",[])]!=list(range(first,first+9)) or
    m.get("terrain_interpolation","bilinear")!=interpolation or
    not m.get("trees") or not (f.parent/m["trees"]).is_file()):
    raise SystemExit(f"Prepared tree data does not match {d}.")
PY
done
"$py" course-tools/build_augusta_textured_pines.py
mkdir -p "$root/failed_maps"
backup="$(mktemp -d "$root/failed_maps/AugustaPines-backup.XXXXXX")"
setup="$(mktemp -d "${TMPDIR:-/tmp}/aigolfer-pines.XXXXXX")"
trap 'rm -f "$setup/saved" "$setup/stage"; rmdir "$setup"' EXIT
for name in "${maps[@]}"; do cp -p "unreal/Content/Maps/$name.umap" "$backup/$name.umap"; done
echo "Map backups: $backup"
need_build="${UNREAL_SKIP_BUILD:-0}"
for index in "${!maps[@]}"; do
  export AIGOLFER_MAP_TARGET="/Game/Maps/${maps[index]}"
  export AIGOLFER_LANDSCAPE_MANIFEST="$root/data/unreal/${folders[index]}/landscape.json"
  export AIGOLFER_SETUP_MARKER="$setup/saved"
  export AIGOLFER_PINE_UPDATE_STAGE="$setup/stage"
  printf '%s\n' "Start Unreal Editor" > "$AIGOLFER_PINE_UPDATE_STAGE"
  rm -f "$AIGOLFER_SETUP_MARKER"
  editor_log="$backup/${maps[index]}.editor.log"
  if ! UNREAL_SKIP_BUILD="$need_build" bash scripts/run-unreal-hole12.sh editor -unattended -nosound \
      "-ExecutePythonScript=$root/unreal/Content/Python/install_augusta_pines.py" 2>&1 | tee "$editor_log" ||
      [[ ! -f "$AIGOLFER_SETUP_MARKER" || "$(cat "$AIGOLFER_SETUP_MARKER")" != "$AIGOLFER_MAP_TARGET" ]]; then
    grep -Ei 'LogPython: Error|Traceback|NameError:|RuntimeError:|TypeError:|Fatal error:' "$editor_log" | tail -n 16 >&2 || true
    echo "Last pine update stage: $(cat "$AIGOLFER_PINE_UPDATE_STAGE")" >&2
    echo "Editor did not confirm pine update for $AIGOLFER_MAP_TARGET. Map backups: $backup" >&2
    echo "Editor log: $editor_log" >&2
    exit 1
  fi
  need_build=1
  echo "Ready: $AIGOLFER_MAP_TARGET"
done
