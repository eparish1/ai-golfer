#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
t="$(mktemp -d)"
trap 'rm -rf "$t"' EXIT
mkdir -p "$t"/{scripts,unreal} "$t/engine/Engine/Build/BatchFiles/Mac"
editor="$t/engine/Engine/Binaries/Mac/UnrealEditor.app/Contents/MacOS/UnrealEditor"
mkdir -p "$(dirname "$editor")"
touch "$t/engine/Engine/Build/BatchFiles/Mac/Build.sh"
cp scripts/{play-golf.sh,run-unreal-hole12.sh} "$t/scripts/"
cat > "$editor" <<'EDITOR'
#!/usr/bin/env bash
printf '%s\n' "$@" "PLAYER=${AIGOLFER_PLAYER_NAME:-}" "PROFILE=${AIGOLFER_QUALITY_PROFILE:-}"
EDITOR
chmod +x "$editor"
for script in play-full-course play-pebble-beach; do
  echo 'printf "%s\n" "${0##*/}" "$@"' > "$t/scripts/$script.sh"
done
cd "$t"
export UE_ROOT="$t/engine" UNREAL_SKIP_BUILD=1
launch="$(bash scripts/play-golf.sh --player 'Match Test' -- --commentary=off 2>&1)"
grep -Fxq -- /Engine/Maps/Entry <<<"$launch"
grep -Fxq -- -game <<<"$launch"
! grep -Fq -- -GolfLightTrees <<<"$launch"
! grep -Fq -- -GolfTreeRenderBudget <<<"$launch"
grep -Fxq -- '-ResX=1600' <<<"$launch"
grep -Fxq -- '-ResY=900' <<<"$launch"
recipe='-ExecCmds=sg.ShadowQuality 2,r.Shadow.MaxCSMResolution 1536,r.Lumen.DiffuseIndirect.Allow 0,r.Lumen.Reflections.Allow 0,r.ReflectionMethod 2,r.SSR.Quality 2,r.ScreenPercentage 85,t.MaxFPS 30'
grep -Fxq -- "$recipe" <<<"$launch"
lumen="$(bash scripts/play-golf.sh --profile lumen-lite --stats -- --commentary=off)"
grep -Fxq 'PROFILE=lumen-lite' <<<"$lumen"
grep -Fxq -- '-ResX=1600' <<<"$lumen"
grep -Fxq -- '-ResY=900' <<<"$lumen"
grep -Fxq -- '-ExecCmds=sg.GlobalIlluminationQuality 2,sg.ShadowQuality 2,r.Shadow.MaxCSMResolution 1536,r.DynamicGlobalIlluminationMethod 1,r.Lumen.HardwareRayTracing 0,r.Lumen.DiffuseIndirect.Allow 1,r.Lumen.ScreenProbeGather.DownsampleFactor 32,r.Lumen.Reflections.Allow 0,r.ReflectionMethod 2,r.SSR.Quality 2,r.ScreenPercentage 85,t.MaxFPS 30,stat fps,stat unit' <<<"$lumen"
! grep -Fq -- -GolfLightTrees <<<"$lumen"
scaled="$(bash scripts/play-golf.sh --render-scale 75 -- --commentary=off)"
grep -Fxq -- "${recipe/Percentage 85/Percentage 75}" <<<"$scaled"
! grep -Fq -- -GolfLightTrees <<<"$scaled"
if bash scripts/play-golf.sh --render-scale 101 -- --commentary=off; then exit 1; fi
stats="$(bash scripts/play-golf.sh --stats -- --commentary=off)"
grep -Fxq -- "$recipe,stat fps,stat unit" <<<"$stats"
if bash scripts/play-golf.sh -- '-ExecCmds=stat fps' --commentary=off; then exit 1; fi
light="$(bash scripts/play-golf.sh --trees light -- --commentary=off)"
grep -Fxq -- -GolfLightTrees <<<"$light"
grep -Fxq -- -GolfTreeRenderBudget <<<"$light"
grep -Fxq -- "$recipe" <<<"$light"
air="$(bash scripts/play-golf.sh --profile air --trees light -- --commentary=off)"
grep -Fq 'foliage.LODDistanceScale 0.65' <<<"$air"
grep -Fq 'r.ScreenPercentage 75' <<<"$air"
lite="$(bash scripts/play-golf.sh --profile air-lite -- --commentary=off)"
grep -Fxq -- -GolfTreeRenderBudget <<<"$lite"
grep -Fq 'foliage.LODDistanceScale 0.50' <<<"$lite"
lite_full="$(bash scripts/play-golf.sh --profile air-lite --trees full -- --commentary=off)"
! grep -Fq -- -GolfLightTrees <<<"$lite_full"
grep -Fq 'foliage.LODDistanceScale 1.0' <<<"$lite_full"
grep -Fxq -- -NoGolfCommentary <<<"$launch"
grep -Fxq 'PLAYER=Match Test' <<<"$launch"
grep -Fxq 'PROFILE=balanced' <<<"$launch"
! grep -Fq 'surface export missing' <<<"$launch"
full="$(bash scripts/play-golf.sh --trees full --profile standard -- --commentary=local)"
grep -Fxq 'PROFILE=standard' <<<"$full"
! grep -Fq -- '-ExecCmds=' <<<"$full"
! grep -Fq 'GolfLightTrees' <<<"$full"
[[ "$(bash scripts/play-golf.sh --install all)" == $'play-full-course.sh\n--install-only\nplay-pebble-beach.sh\n--install-only' ]]
if bash scripts/play-golf.sh --install ocean; then exit 1; fi
if AIGOLFER_MAP_TARGET=/Engine/Maps/Entry bash scripts/run-unreal-hole12.sh generate; then exit 1; fi
echo 'Clubhouse launcher passed without any generated course maps'
