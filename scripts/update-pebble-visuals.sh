#!/usr/bin/env bash
# Update the saved Pebble maps in place after backing them up. No terrain bake.
set -euo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$root"
[[ $# -le 1 ]] || { echo 'Choose --front or --back, or omit for all existing maps.' >&2; exit 2; }
case "${1:-}" in
    --help) echo 'Usage: bash scripts/update-pebble-visuals.sh [--front|--back]'; exit 0;;
    --front) sides=(front);;
    --back) sides=(back);;
    '') sides=(front back);;
    *) echo "Unknown Pebble visual update option: $1" >&2; exit 2;;
esac
maps=()
present=()
for side in "${sides[@]}"; do
    part=Front; [[ "$side" != back ]] || part=Back
    name="PebbleBeach${part}Nine"
    if [[ -f "unreal/Content/Maps/$name.umap" ]]; then
        maps+=("$name")
        present+=("$side")
    elif [[ $# == 1 ]]; then
        echo "Missing $name; install its map first." >&2; exit 1
    fi
done
[[ "${maps[0]+set}" == set ]] || { echo 'No installed Pebble maps found.' >&2; exit 1; }
for side in "${present[@]}"; do
    bash scripts/prepare-pebble-visuals.sh "$root/data/unreal/pebble-$side-nine/landscape.json"
done
mkdir -p failed_maps
backup="$(mktemp -d "$root/failed_maps/PebbleVisuals.XXXXXX")"
setup="$(mktemp -d "${TMPDIR:-/tmp}/aigolfer-pebble-visuals.XXXXXX")"
trap 'rm -f "$setup/saved"; rmdir "$setup"' EXIT
for name in "${maps[@]}"; do cp -p "unreal/Content/Maps/$name.umap" "$backup/$name.umap"; done
echo "Map backups: $backup"
export AIGOLFER_SETUP_MARKER="$setup/saved"
need_build="${UNREAL_SKIP_BUILD:-0}"
for index in "${!maps[@]}"; do
    name="${maps[index]}"
    export AIGOLFER_MAP_TARGET="/Game/Maps/$name"
    export AIGOLFER_LANDSCAPE_MANIFEST="$root/data/unreal/pebble-${present[index]}-nine/landscape.json"
    rm -f "$AIGOLFER_SETUP_MARKER"
    log="$backup/$name.editor.log"
    if ! UNREAL_SKIP_BUILD="$need_build" bash scripts/run-unreal-hole12.sh editor -unattended -nosound \
        "-ExecutePythonScript=$root/unreal/Content/Python/install_pebble_visuals.py" >"$log" 2>&1 ||
        [[ ! -f "$AIGOLFER_SETUP_MARKER" ||
           "$(cat "$AIGOLFER_SETUP_MARKER")" != "$AIGOLFER_MAP_TARGET" ]]; then
        grep -Ei 'LogPython: Error|Traceback|RuntimeError:|Fatal error:| error:' "$log" | tail -n 20 >&2 || true
        echo "Editor did not confirm $name. Log: $log" >&2
        exit 1
    fi
    grep -F 'Pebble coastal trees' "$log" || true
    echo "Ready: $AIGOLFER_MAP_TARGET"
    need_build=1
done
