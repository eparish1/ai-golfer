#!/usr/bin/env bash
# Exercise real Pebble launcher arguments and map-save confirmation without Unreal.
set -euo pipefail
cd "$(dirname "$0")/.."
t="$(mktemp -d)"
trap 'rm -rf "$t"' EXIT
mkdir -p "$t/scripts" "$t/course-tools" "$t/unreal/Content/Maps"
cp scripts/play-pebble-beach.sh "$t/scripts/"
echo 'echo "visual bake fixture $1"' > "$t/scripts/prepare-pebble-visuals.sh"
cp course-tools/validate_full_round_inputs.py "$t/course-tools/"
py="${PYTHON_BIN:-python3}"
export PYTHON_BIN="$(command -v "$py")"
# Keep the launcher tests independent of raster libraries and data downloads.
export REAL_TEST_PY="$PYTHON_BIN"
cat > "$t/scripts/mock-python" <<'PY'
#!/usr/bin/env bash
set -euo pipefail
if [[ "$1" == -c ]]; then exit 0; fi
exec "$REAL_TEST_PY" "$@"
PY
chmod +x "$t/scripts/mock-python"
export PYTHON_BIN="$t/scripts/mock-python"
cat > "$t/course-tools/build_pebble.py" <<'PY'
import json,struct,sys
from pathlib import Path
side=sys.argv[sys.argv.index("--nine")+1]
first=1 if side=="front" else 10
out=Path(f"data/unreal/pebble-{side}-nine")
out.mkdir(parents=True)
(out/"landscape.json").write_text(json.dumps({
    "course_id":f"pebble-{side}-nine","schema_version":1,
    "holes":[{"number":i} for i in range(first,first+9)],"surface_extent_cm":[100.,100.]}))
(out/"play_surface.bin").write_bytes(struct.pack("<4sIIddB",b"GLF1",1,1,100.,100.,1))
(out/"water-smooth-install.json").write_text("{}")
print("baked",side)
PY
printf 'print("validated Unreal export fixture")\n' > "$t/course-tools/validate_unreal_export.py"
cat > "$t/scripts/run-unreal-hole12.sh" <<'UNREAL'
#!/usr/bin/env bash
set -euo pipefail
mode="$1"
shift
echo "$mode $AIGOLFER_MAP_TARGET ${AIGOLFER_PLAYER_NAME:-}"
printf '%s\n' "$@"
if [[ "$mode" == editor ]]; then
  touch "unreal/Content/${AIGOLFER_MAP_TARGET#/Game/}.umap"
  if [[ "${FAIL_SAVE:-0}" == 0 ]]; then printf '%s\n' "$AIGOLFER_MAP_TARGET" > "$AIGOLFER_SETUP_MARKER"; fi
fi
UNREAL
cd "$t"
touch unreal/Content/Maps/AugustaFrontNine.umap
if bash scripts/play-pebble-beach.sh --hole 7 --no-build-missing; then exit 1; fi
if bash scripts/play-pebble-beach.sh --hole 19; then exit 1; fi
front="$(bash scripts/play-pebble-beach.sh --hole 7 --prepare-only)"
grep -Fxq 'baked front' <<<"$front"
[[ ! -e data/unreal/pebble-back-nine && ! -e unreal/Content/Maps/PebbleBeachFrontNine.umap ]]
practice="$(bash scripts/play-pebble-beach.sh --hole 7 --player 'Pebble Test')"
grep -Fxq 'editor /Game/Maps/PebbleBeachFrontNine Pebble Test' <<<"$practice"
grep -Fxq 'play /Game/Maps/PebbleBeachFrontNine Pebble Test' <<<"$practice"
grep -Fxq -- '-Hole=7' <<<"$practice"
grep -Fq 'visual bake fixture' <<<"$practice"
! grep -Fxq -- '-GolfFullRound' <<<"$practice"
if FAIL_SAVE=1 bash scripts/play-pebble-beach.sh --hole 18; then exit 1; fi
rm unreal/Content/Maps/PebbleBeachBackNine.umap
full="$(bash scripts/play-pebble-beach.sh)"
grep -Fq 'editor /Game/Maps/PebbleBeachBackNine' <<<"$full"
grep -Fq 'play /Game/Maps/PebbleBeachFrontNine' <<<"$full"
grep -Fxq -- '-GolfFullRound' <<<"$full"
grep -Fxq -- '--commentary=off' <<<"$full"
[[ -e unreal/Content/Maps/AugustaFrontNine.umap ]]
installed="$(bash scripts/play-pebble-beach.sh --install-only)"
grep -Fxq 'Pebble Beach is ready in the clubhouse.' <<<"$installed"
! grep -Eq '^(play|editor) ' <<<"$installed"
if bash scripts/play-pebble-beach.sh --install-only --hole 7; then exit 1; fi
echo 'Pebble practice and full launcher checks passed'
