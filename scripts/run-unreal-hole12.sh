#!/usr/bin/env bash
set -euo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$root"
project="$root/unreal/AIGolfer.uproject"
map="${AIGOLFER_MAP_TARGET:-/Game/Maps/Hole12}"
case "$map" in /Engine/Maps/Entry|/Game/Maps/Hole12|/Game/Maps/Hole12_Lidar|/Game/Maps/Hole12_Lidar_Polygon|/Game/Maps/Hole12_Lidar_Turf|/Game/Maps/Hole12_Lidar_Flowers|/Game/Maps/Hole12_Lidar_Flowers_V2|/Game/Maps/AugustaBackNine|/Game/Maps/AugustaBackNineSmooth|/Game/Maps/AugustaFrontNine|/Game/Maps/PebbleBeachFrontNine|/Game/Maps/PebbleBeachBackNine) ;; *) echo "Unsupported map target" >&2; exit 2;; esac
map_file="$root/unreal/Content/${map#/Game/}.umap"
mode="${1:-editor}"
if [[ $# -gt 0 ]]; then shift; fi
case "$mode" in
  editor|generate|play|build) ;;
  *) echo "Usage: bash scripts/run-unreal-hole12.sh [editor|generate|play|build] [Unreal arguments...]" >&2; exit 2 ;;
esac
profile="${AIGOLFER_QUALITY_PROFILE:-standard}"
case "$profile" in balanced|lumen-lite|air|air-lite|standard) ;; *) echo "Unknown quality profile: $profile" >&2; exit 2;; esac
stats="${AIGOLFER_SHOW_FRAME_STATS:-0}"
render_scale="${AIGOLFER_RENDER_SCALE:-}"
if [[ -n "$render_scale" ]]; then
  case "$render_scale" in
    [5-9][0-9]|100) ;;
    *) echo "Render scale must be a whole number from 50 to 100." >&2; exit 2;;
  esac
fi
commentary=local
commentary_density=highlights
commentary_voice=0
commentary_system_voice=0
commentary_captions_only=0
commentary_args=()
if [[ "$mode" == play ]]; then
  for arg in "$@"; do
    case "$arg" in
      --commentary=off|--commentary=local|--commentary=ai|--commentary=chatgpt) commentary="${arg#*=}";;
      --commentary=*) echo "Unknown commentary mode: $arg" >&2; exit 2;;
      --commentary-every-line) commentary_density=all;;
      --commentary-voice) commentary_voice=1;;
      --commentary-system-voice) commentary_system_voice=1;;
      --commentary-captions-only) commentary_captions_only=1;;
      *) commentary_args+=("$arg");;
    esac
  done
  set -- ${commentary_args[@]+"${commentary_args[@]}"}
fi
if [[ "$mode" == play ]]; then
  if [[ "$map" != /Engine/Maps/Entry && ! -f "$map_file" ]]; then
    echo "No generated map at $map. Run its setup first." >&2
    exit 1
  fi
  if [[ "$profile" != standard || "$stats" == 1 || -n "$render_scale" ]]; then
    for arg in "$@"; do
      case "$arg" in -[Ee][Xx][Ee][Cc][Cc][Mm][Dd][Ss]=*|-[Ee][Xx][Ee][Cc][Cc][Mm][Dd][Ss])
        echo "This launch supplies -ExecCmds; use --profile standard without --stats or --render-scale for custom console commands." >&2
        exit 2;;
      esac
    done
  fi
fi
engine="${UE_ROOT:-/Users/Shared/Epic Games/UE_5.7}"
editor="$engine/Engine/Binaries/Mac/UnrealEditor.app/Contents/MacOS/UnrealEditor"
build="$engine/Engine/Build/BatchFiles/Mac/Build.sh"
if [[ ! -x "$editor" || ! -f "$build" ]]; then
  echo "Unreal Engine not found at $engine. Set UE_ROOT to the installed UE_5.7 directory." >&2
  exit 1
fi
if [[ "${UNREAL_SKIP_BUILD:-0}" != 1 || "$mode" == build ]]; then
  if ! xcodebuild -version >/dev/null 2>&1 || ! xcrun --find clang >/dev/null 2>&1; then
    echo "Full Xcode must be installed and selected: sudo xcode-select -s /Applications/Xcode.app/Contents/Developer" >&2
    exit 1
  fi
fi
if [[ "$mode" == generate ]]; then
  if [[ "$map" == /Engine/Maps/Entry ]]; then
    echo "The clubhouse uses the built-in Entry map and does not need generation." >&2; exit 2
  fi
  if [[ "$map" == /Game/Maps/PebbleBeach* ]]; then
    echo "Use bash scripts/play-pebble-beach.sh to generate Pebble Beach." >&2; exit 2
  fi
  if [[ "$map" == /Game/Maps/AugustaFrontNine ]]; then
    echo "Use bash scripts/setup-front-nine.sh to generate AugustaFrontNine." >&2; exit 2
  fi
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
  env -u AIGOLFER_OPENAI_API_KEY bash "$build" AIGolferEditor Mac Development "-Project=$project" -WaitMutex
fi
if [[ "$mode" == build ]]; then exit 0; fi
if [[ "$mode" == generate ]]; then
  # A new map is explicitly requested. The Python script refuses to overwrite it.
  exec "$editor" "$project" "-ExecutePythonScript=$root/unreal/Content/Python/generate_hole12_map.py" -log "$@"
elif [[ "$mode" == play ]]; then
  py="${PYTHON_BIN:-$root/.venv/bin/python}"
  if [[ "$map" != /Engine/Maps/Entry ]]; then
    surface_dir=hole12
    if [[ "$map" == /Game/Maps/AugustaFrontNine ]]; then surface_dir=front-nine; fi
    if [[ "$map" == /Game/Maps/Hole12_Lidar* ]]; then surface_dir=hole12-lidar; fi
    if [[ "$map" == /Game/Maps/AugustaBackNine ]]; then surface_dir=back-nine; fi
    if [[ "$map" == /Game/Maps/AugustaBackNineSmooth ]]; then surface_dir=back-nine-smooth; fi
    if [[ "$map" == /Game/Maps/PebbleBeachFrontNine ]]; then surface_dir=pebble-front-nine; fi
    if [[ "$map" == /Game/Maps/PebbleBeachBackNine ]]; then surface_dir=pebble-back-nine; fi
    manifest="$root/data/unreal/$surface_dir/landscape.json"
    if [[ -f "$manifest" && -x "$py" ]]; then
      "$py" course-tools/export_play_surface.py "$manifest"
    else
      echo "Warning: local surface export missing; golf physics will use fairway defaults if no cache exists." >&2
    fi
  fi
  resolution=(-ResX=1600 -ResY=900)
  cmds=""
  if [[ "$profile" == balanced ]]; then
    # Keep the Standard window size and authored trees. This is the approved
    # baseline; do not mix in the Air overrides (AA, grass, or foliage LOD).
    cmds="sg.ShadowQuality 2,r.Shadow.MaxCSMResolution 1536,r.Lumen.DiffuseIndirect.Allow 0,r.Lumen.Reflections.Allow 0,r.ReflectionMethod 2,r.SSR.Quality 2,r.ScreenPercentage ${render_scale:-85},t.MaxFPS 30"
    echo "Graphics: balanced (1600x900, ${render_scale:-85}% render scale, screen-space reflections, Lumen off, 30 FPS cap)."
  elif [[ "$profile" == lumen-lite ]]; then
    # Change bounce lighting only for an A/B against Balanced.
    cmds="sg.GlobalIlluminationQuality 2,sg.ShadowQuality 2,r.Shadow.MaxCSMResolution 1536,r.DynamicGlobalIlluminationMethod 1,r.Lumen.HardwareRayTracing 0,r.Lumen.DiffuseIndirect.Allow 1,r.Lumen.ScreenProbeGather.DownsampleFactor 32,r.Lumen.Reflections.Allow 0,r.ReflectionMethod 2,r.SSR.Quality 2,r.ScreenPercentage ${render_scale:-85},t.MaxFPS 30"
    echo "Graphics: lumen-lite (software Lumen bounce light only, fewer lighting probes, 30 FPS cap)."
  elif [[ "$profile" != standard ]]; then
    # Apply scalability groups first, then session-only overrides.
    resolution=(-ResX=1280 -ResY=720)
    percent=75
    shadow=1
    effects=1
    lod=0.65
    if [[ "$profile" == air-lite ]]; then
      resolution=(-ResX=960 -ResY=540)
      percent=70
      shadow=0
      effects=0
      lod=0.50
    fi
    percent="${render_scale:-$percent}"
    # Full tree mode retains normal LOD transitions, but doesn't pull them toward the camera.
    if [[ "${AIGOLFER_AUTHORED_TREE_LODS:-0}" == 1 ]]; then lod=1.0; fi
    cmds="sg.GlobalIlluminationQuality 0,sg.ReflectionQuality 0,sg.ShadowQuality $shadow,sg.PostProcessQuality 1,sg.EffectsQuality $effects"
    cmds="$cmds,r.Lumen.DiffuseIndirect.Allow 0,r.Lumen.Reflections.Allow 0,r.SSR.Quality $effects,r.Shadow.DistanceScale 0.6,r.Shadow.MaxResolution 1024"
    cmds="$cmds,grass.Enable 0,grass.FlushCache,foliage.LODDistanceScale $lod"
    cmds="$cmds,r.ScreenPercentage $percent,r.AntiAliasingMethod 2,t.MaxFPS 30"
    echo "Graphics: $profile (no landscape grass or Lumen, $percent% render scale, 30 FPS cap)."
  elif [[ -n "$render_scale" ]]; then
    cmds="r.ScreenPercentage $render_scale"
  fi
  if [[ "$stats" == 1 ]]; then cmds="${cmds:+$cmds,}stat fps,stat unit"; fi
  if [[ -n "$cmds" ]]; then set -- "-ExecCmds=$cmds" "$@"; fi
  if [[ "$commentary" == off ]]; then set -- -NoGolfCommentary "$@"; fi
  if [[ "$commentary_captions_only" == 1 ]]; then set -- -NoGolfCommentaryAudio "$@"; fi
  unset AIGOLFER_NARRATOR_PATH AIGOLFER_NARRATOR_VOICE AIGOLFER_NARRATOR_DEFER
  audio=1
  for arg in "$@"; do
    case "$arg" in -[Nn][Oo][Ss][Oo][Uu][Nn][Dd]|-NoGolfCommentaryAudio) audio=0;; esac
  done
  if [[ "$commentary_voice" == 1 && "$commentary" != off ]]; then set -- -GolfCommentaryVoice "$@"; fi
  command=("$editor" "$project" "$map" -game -log -windowed "${resolution[@]}" "$@")
  if [[ "$commentary" == ai || "$commentary" == chatgpt ]]; then
    source=api
    default_calls=6
    if [[ "$commentary_density" == all ]]; then default_calls=180; fi
    calls="${AIGOLFER_COMMENTARY_CALLS:-$default_calls}"
    if [[ "$commentary" == chatgpt ]]; then source=chatgpt; fi
    broker_python="$py"
    if ! command -v "$broker_python" >/dev/null 2>&1; then broker_python=python3; fi
    voice_options=()
    if [[ "$audio" == 1 && "$calls" != 0 ]]; then
      if [[ "$commentary_system_voice" == 0 ]]; then
        cache="$root/unreal/Saved/GolfLiveVoice"
        if [[ -x "$cache/venv/bin/python" && -s "$cache/kokoro-v1.0.int8.onnx" && -s "$cache/voices-v1.0.bin" ]]; then
          broker_python="$cache/venv/bin/python"
          voice_options=(--voice-assets "$cache")
          export AIGOLFER_NARRATOR_DEFER=1
        fi
      fi
      if narrator="$(bash scripts/golf-voice.sh binary)" &&
         voice="$("$narrator" select)" && [[ -n "$voice" ]]; then
        export AIGOLFER_NARRATOR_PATH="$narrator" AIGOLFER_NARRATOR_VOICE="$voice"
        if [[ "${AIGOLFER_NARRATOR_DEFER:-0}" == 1 ]]; then
          echo "Fresh commentary speech: Kokoro with macOS fallback."
        else
          echo "Fresh commentary speech: macOS."
        fi
      elif [[ "${AIGOLFER_NARRATOR_DEFER:-0}" != 1 ]]; then
        echo "macOS speech unavailable; fresh lines will be captions. Run bash scripts/golf-voice.sh demo to check speech." >&2
      fi
    fi
    if command -v "$broker_python" >/dev/null 2>&1; then
      exec "$broker_python" game-tools/golf_commentary.py --source "$source" --calls "$calls" --density "$commentary_density" ${voice_options[@]+"${voice_options[@]}"} -- "${command[@]}" -GolfCommentaryAI
    fi
    echo "AI commentary requires Python 3; playing with local commentary." >&2
  fi
  exec env -u AIGOLFER_OPENAI_API_KEY -u AIGOLFER_COMMENTARY_PORT -u AIGOLFER_COMMENTARY_TOKEN -u AIGOLFER_COMMENTARY_SOURCE -u AIGOLFER_COMMENTARY_DENSITY "${command[@]}"
else
  exec "$editor" "$project" -log "$@"
fi
