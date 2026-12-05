#!/usr/bin/env bash
set -euo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$root"
project="$root/unreal/AIGolfer.uproject"
map="${AIGOLFER_MAP_TARGET:-/Game/Maps/Hole12}"
case "$map" in /Game/Maps/Hole12|/Game/Maps/Hole12_Lidar|/Game/Maps/Hole12_Lidar_Polygon|/Game/Maps/Hole12_Lidar_Turf|/Game/Maps/Hole12_Lidar_Flowers|/Game/Maps/Hole12_Lidar_Flowers_V2|/Game/Maps/AugustaBackNine|/Game/Maps/AugustaBackNineSmooth) ;; *) echo "Unsupported map target" >&2; exit 2;; esac
map_file="$root/unreal/Content/${map#/Game/}.umap"
mode="${1:-editor}"
if [[ $# -gt 0 ]]; then shift; fi
case "$mode" in
  editor|generate|play|build) ;;
  *) echo "Usage: bash scripts/run-unreal-hole12.sh [editor|generate|play|build] [Unreal arguments...]" >&2; exit 2 ;;
esac
profile="${AIGOLFER_QUALITY_PROFILE:-standard}"
case "$profile" in air|standard) ;; *) echo "Unknown quality profile: $profile" >&2; exit 2;; esac
if [[ "$mode" == play && "$profile" == air ]]; then
  for arg in "$@"; do
    case "$arg" in -ExecCmds=*|-execcmds=*|-ExecCmds|-execcmds)
      echo "The air profile supplies -ExecCmds; use --profile standard for custom console commands." >&2
      exit 2;;
    esac
  done
fi
engine="${UE_ROOT:-/Users/Shared/Epic Games/UE_5.7}"
editor="$engine/Engine/Binaries/Mac/UnrealEditor.app/Contents/MacOS/UnrealEditor"
build="$engine/Engine/Build/BatchFiles/Mac/Build.sh"
if [[ ! -x "$editor" || ! -f "$build" ]]; then
  echo "Unreal Engine not found at $engine. Set UE_ROOT to the installed UE_5.7 directory." >&2
  exit 1
fi
if ! xcodebuild -version >/dev/null 2>&1 || ! xcrun --find clang >/dev/null 2>&1; then
  echo "Full Xcode must be installed and selected: sudo xcode-select -s /Applications/Xcode.app/Contents/Developer" >&2
  exit 1
fi
if [[ "$mode" == generate ]]; then
  if [[ "$map" == /Game/Maps/AugustaBackNine* ]]; then
    echo "Use bash scripts/setup-back-nine.sh to generate AugustaBackNine." >&2; exit 2
  fi
  bash scripts/prepare-unreal-hole12.sh
  if [[ "${AIGOLFER_SKIP_GENERATED_TURF:-0}" != 1 ]]; then
    "${PYTHON_BIN:-python3}" course-tools/build_turf_meshes.py
  fi
  if [[ "${AIGOLFER_SKIP_AMBIENCE:-0}" != 1 ]]; then
    "${PYTHON_BIN:-python3}" course-tools/build_ambience.py
  fi
  export AIGOLFER_LANDSCAPE_MANIFEST="${AIGOLFER_LANDSCAPE_MANIFEST:-${UNREAL_HOLE12_DATA_DIR:-$root/data/unreal/hole12}/landscape.json}"
  "${PYTHON_BIN:-python3}" course-tools/validate_unreal_export.py "$AIGOLFER_LANDSCAPE_MANIFEST"
  if [[ -f "$map_file" ]]; then
    echo "Hole12 already exists; use editor or play mode. No overwrite." >&2
    exit 1
  fi
fi
if [[ "${UNREAL_SKIP_BUILD:-0}" != 1 || "$mode" == build ]]; then
  bash "$build" AIGolferEditor Mac Development "-Project=$project" -WaitMutex
fi
if [[ "$mode" == build ]]; then exit 0; fi
if [[ "$mode" == generate ]]; then
  # A new map is explicitly requested. The Python script refuses to overwrite it.
  exec "$editor" "$project" "-ExecutePythonScript=$root/unreal/Content/Python/generate_hole12_map.py" -log "$@"
elif [[ "$mode" == play ]]; then
  if [[ ! -f "$map_file" ]]; then
    echo "No generated map at $map. Run its setup first." >&2
    exit 1
  fi
  surface_dir=hole12
  if [[ "$map" == /Game/Maps/Hole12_Lidar* ]]; then surface_dir=hole12-lidar; fi
  if [[ "$map" == /Game/Maps/AugustaBackNine ]]; then surface_dir=back-nine; fi
  if [[ "$map" == /Game/Maps/AugustaBackNineSmooth ]]; then surface_dir=back-nine-smooth; fi
  manifest="$root/data/unreal/$surface_dir/landscape.json"
  py="${PYTHON_BIN:-$root/.venv/bin/python}"
  if [[ -f "$manifest" && -x "$py" ]]; then
    "$py" course-tools/export_play_surface.py "$manifest"
  else
    echo "Warning: local surface export missing; golf physics will use fairway defaults if no cache exists." >&2
  fi
  if [[ "$profile" == air ]]; then
    # Set scalability first, then explicit overrides. No changes to assets,
    # the project's renderer defaults or the saved map.
    cmds="sg.GlobalIlluminationQuality 0,sg.ReflectionQuality 0,sg.ShadowQuality 1,sg.PostProcessQuality 1,sg.EffectsQuality 1"
    cmds="$cmds,r.Lumen.DiffuseIndirect.Allow 0,r.Lumen.Reflections.Allow 0,r.SSR.Quality 1,r.Shadow.DistanceScale 0.6,r.Shadow.MaxResolution 1024"
    cmds="$cmds,grass.Enable 0,grass.FlushCache,foliage.LODDistanceScale 0.65"
    cmds="$cmds,r.ScreenPercentage 75,r.AntiAliasingMethod 2,t.MaxFPS 30,stat fps,stat unit"
    echo "Air graphics: no landscape grass, no Lumen, reduced shadows/LOD, 75% screen percentage, 30 FPS cap."
    exec "$editor" "$project" "$map" -game -log -windowed -ResX=1280 -ResY=720 "-ExecCmds=$cmds" "$@"
  fi
  exec "$editor" "$project" "$map" -game -log -windowed -ResX=1600 -ResY=900 "$@"
else
  exec "$editor" "$project" -log "$@"
fi
