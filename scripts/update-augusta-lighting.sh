#!/usr/bin/env bash
# Update only the generated lighting of existing Augusta nine-hole maps.
set -euo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$root"
if [[ $# -gt 1 ]]; then echo "Pick one Augusta map, or omit the option for all." >&2; exit 2; fi
case "${1:-}" in
  --help) echo "Usage: bash scripts/update-augusta-lighting.sh [--front|--back|--smooth]"; exit 0;;
  --front) maps=(AugustaFrontNine);;
  --back) maps=(AugustaBackNine);;
  --smooth) maps=(AugustaBackNineSmooth);;
  "") maps=(AugustaFrontNine AugustaBackNineSmooth AugustaBackNine);;
  *) echo "Unknown map selection: $1" >&2; exit 2;;
esac

present=()
for name in "${maps[@]}"; do
  if [[ -f "unreal/Content/Maps/$name.umap" ]]; then
    present+=("$name")
  elif [[ $# == 1 ]]; then
    echo "No existing $name map; no changes made." >&2; exit 1
  fi
done
if [[ "${present[0]+set}" != set ]]; then echo "No Augusta maps installed." >&2; exit 1; fi

mkdir -p failed_maps
backup="$(mktemp -d "$root/failed_maps/AugustaLighting-backup.XXXXXX")"
setup="$(mktemp -d "${TMPDIR:-/tmp}/aigolfer-lighting.XXXXXX")"
trap 'rm -f "$setup/saved"; rmdir "$setup"' EXIT
for name in "${present[@]}"; do cp -p "unreal/Content/Maps/$name.umap" "$backup/$name.umap"; done
echo "Map backups: $backup"
need_build="${UNREAL_SKIP_BUILD:-0}"
for name in "${present[@]}"; do
  export AIGOLFER_MAP_TARGET="/Game/Maps/$name"
  export AIGOLFER_SETUP_MARKER="$setup/saved"
  rm -f "$AIGOLFER_SETUP_MARKER"
  editor_log="$backup/$name.editor.log"
  if ! UNREAL_SKIP_BUILD="$need_build" bash scripts/run-unreal-hole12.sh editor -unattended -nosound \
       "-ExecutePythonScript=$root/unreal/Content/Python/back_nine_afternoon.py" >"$editor_log" 2>&1 ||
       [[ ! -f "$AIGOLFER_SETUP_MARKER" || "$(cat "$AIGOLFER_SETUP_MARKER")" != "$AIGOLFER_MAP_TARGET" ]]; then
    grep -Ei 'LogPython: Error|Traceback|RuntimeError:|Fatal error:' "$editor_log" | tail -n 16 >&2 || true
    echo "Unreal did not confirm the lighting update for $name. Log: $editor_log" >&2
    exit 1
  fi
  grep -F 'Augusta daylight:' "$editor_log" | tail -n 1 || true
  need_build=1
  echo "Ready: $AIGOLFER_MAP_TARGET"
done
