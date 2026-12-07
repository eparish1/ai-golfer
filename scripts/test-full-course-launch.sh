#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
t="$(mktemp -d)"
trap 'rm -rf "$t"' EXIT
mkdir -p "$t/scripts" "$t/game-tools" "$t/course-tools" "$t/unreal/Content/Maps"
cp scripts/play-full-course.sh "$t/scripts/"
cp course-tools/validate_full_round_inputs.py "$t/course-tools/"
cat > "$t/scripts/make-fixture.py" <<'PY'
import json
from pathlib import Path
import struct,sys
first=int(sys.argv[1])
tag=sys.argv[2]
path=Path("data/unreal")/tag
path.mkdir(parents=True,exist_ok=True)
side="front" if first==1 else "back"
(path/"landscape.json").write_text(json.dumps({
    "course_id":f"augusta-{side}-nine","schema_version":1,
    "holes":[{"number":x} for x in range(first,first+9)],
    "surface_extent_cm":[100.,100.]
}))
(path/"play_surface.bin").write_bytes(struct.pack("<4sIIdd",b"GLF1",1,1,100.,100.)+b"\x01")
PY
cat > "$t/scripts/setup-front-nine.sh" <<'FRONT'
#!/usr/bin/env bash
set -eu
if [[ "${1:-}" == --play ]]; then
  printf '%s\n' PLAY "$@"
  printf 'player=%s\n' "${AIGOLFER_PLAYER_NAME:-}"
else
  printf '%s\n' FRONT_SETUP "$@"
  python3 scripts/make-fixture.py 1 front-nine
  touch unreal/Content/Maps/AugustaFrontNine.umap
fi
FRONT
cat > "$t/scripts/setup-back-nine.sh" <<'BACK'
#!/usr/bin/env bash
set -eu
printf '%s\n' BACK_SETUP "$@"
if [[ "${1:-}" == --smooth ]]; then
  python3 scripts/make-fixture.py 10 back-nine-smooth
  touch unreal/Content/Maps/AugustaBackNineSmooth.umap
else
  python3 scripts/make-fixture.py 10 back-nine
  touch unreal/Content/Maps/AugustaBackNine.umap
fi
BACK
cd "$t"
if bash scripts/play-full-course.sh --no-build-missing; then exit 1; fi
python3 scripts/make-fixture.py 10 back-nine
touch unreal/Content/Maps/AugustaBackNine.umap
built="$(bash scripts/play-full-course.sh --profile air-lite -- --commentary=chatgpt)"
grep -Fxq FRONT_SETUP <<<"$built"
grep -Fxq PLAY <<<"$built"
! grep -Fxq BACK_SETUP <<<"$built"
grep -Fxq -- -GolfFullRound <<<"$built"
grep -Fxq -- -GolfLightTrees <<<"$built"
grep -Fxq -- -GolfBackOriginal <<<"$built"
grep -Fq "Course maps: AugustaFrontNine.umap and AugustaBackNine.umap" <<<"$built"
grep -Fxq -- air-lite <<<"$built"
grep -Fxq -- --commentary=chatgpt <<<"$built"
! grep -Fxq -- --commentary-every-line <<<"$built"
built="$(bash scripts/play-full-course.sh --back smooth)"
grep -Fq "Course maps: AugustaFrontNine.umap and AugustaBackNineSmooth.umap" <<<"$built"
grep -Fxq BACK_SETUP <<<"$built"
! grep -Fxq FRONT_SETUP <<<"$built"
! grep -Fxq -- -GolfBackOriginal <<<"$built"
again="$(bash scripts/play-full-course.sh --no-build-missing)"
grep -Fxq PLAY <<<"$again"
! grep -Fq _SETUP <<<"$again"
grep -Fxq -- -GolfLightTrees <<<"$again"
grep -Fxq -- -GolfTreeRenderBudget <<<"$again"
thin="$(bash scripts/play-full-course.sh --no-build-missing --trees thinned --stats -- --commentary=local)"
grep -Fxq -- -GolfLightTrees <<<"$thin"
grep -Fxq -- --stats <<<"$thin"
grep -Fxq -- --commentary=local <<<"$thin"
! grep -Fxq -- -GolfTreeRenderBudget <<<"$thin"
grep -Fxq -- --commentary=chatgpt <<<"$again"
grep -Fxq -- --commentary-every-line <<<"$again"
for mode in local off ai; do
  override="$(bash scripts/play-full-course.sh --no-build-missing -- "--commentary=$mode")"
  grep -Fxq -- "--commentary=$mode" <<<"$override"
  ! grep -Fxq -- --commentary=chatgpt <<<"$override"
  ! grep -Fxq -- --commentary-every-line <<<"$override"
done
captions="$(bash scripts/play-full-course.sh --no-build-missing -- --commentary-captions-only)"
grep -Fxq -- --commentary-captions-only <<<"$captions"
grep -Fxq -- --commentary-every-line <<<"$captions"
if bash scripts/play-full-course.sh --player --stats; then exit 1; fi
if bash scripts/play-full-course.sh --player '   '; then exit 1; fi
full="$(bash scripts/play-full-course.sh --no-build-missing --trees full --player 'Eric Parish')"
grep -Fxq 'player=Eric Parish' <<<"$full"
grep -Fxq -- -GolfFullRound <<<"$full"
! grep -Fxq -- -GolfLightTrees <<<"$full"
! grep -Fxq -- -GolfTreeRenderBudget <<<"$full"
if bash scripts/play-full-course.sh --trees invalid; then exit 1; fi
if bash scripts/play-full-course.sh --trees; then exit 1; fi
installed="$(bash scripts/play-full-course.sh --install-only --no-build-missing)"
grep -Fxq 'Augusta is ready in the clubhouse.' <<<"$installed"
! grep -Fxq PLAY <<<"$installed"
printf bad > data/unreal/back-nine-smooth/play_surface.bin
if bash scripts/play-full-course.sh --back smooth; then exit 1; fi
if bash scripts/play-full-course.sh -- -Hole=6; then exit 1; fi
echo "One-launch full-course setup, map matching, missing-data guard and play flags passed"
