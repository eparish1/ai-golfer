#!/usr/bin/env bash
set -euo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$root"
# Existing setup entry point can also dispatch the full nine-hole course.
if [[ "${1:-}" == --back-nine ]]; then
  shift
  exec bash scripts/setup-back-nine.sh "$@"
fi
if [[ "${1:-}" == --help || "${1:-}" == -h ]]; then
  cat <<'EOF'
Usage: bash scripts/setup-hole12.sh [--upgrade | --play | --native-trees | --lidar] [--prepare-only]
                                   [--profile realistic|preview]
                                   [--quality high|low] [--daylight]
Fresh setup is the default. Existing maps are never overwritten.
--upgrade preserves the existing terrain and installs missing visual upgrades.
--back-nine first selects the full course; e.g. --back-nine --smooth --upgrade.
--prepare-only downloads/prepares local assets without running Unreal.
--play launches the saved map without installing dependencies.
--native-trees replaces generated trees with locally installed Fab assets only.
--lidar creates a separate original 1 m DEM benchmark, with improved turf.
--lidar --prepare-only downloads and validates DEM data without launching Unreal.
--play --lidar launches the benchmark instead of the original map.
--lidar --polygon-trees creates a separate solid polygon tree comparison map.
--play --polygon-trees launches the polygon tree comparison map.
--lidar --textured-turf creates a separate textured grass comparison map.
--play --textured-turf launches the textured turf comparison map.
--lidar --flowers creates an azalea comparison map with textured turf.
--play --flowers launches the flowering map.
--profile preview uses simple proxy trees; realistic uses textured foliage cards.
--daylight opts into experimental physical exposure (otherwise preserve working lighting).
Set PYTHON_BIN to choose Python for venv creation,
UE_ROOT to locate UE 5.7, UNREAL_SKIP_BUILD=1 to reuse a current native build.
EOF
  exit 0
fi
if [[ "${1:-}" == --native-trees ]]; then
  shift
  if [[ $# -ne 0 ]]; then echo "--native-trees accepts no additional arguments; use AIGOLFER_NATIVE_TREE_ROOT if needed." >&2; exit 2; fi
  exec bash scripts/upgrade-native-trees.sh
fi
if [[ "${1:-}" == --play ]]; then
  shift
  quality=high
  export AIGOLFER_MAP_TARGET=/Game/Maps/Hole12
  while [[ $# -gt 0 ]]; do
    case "$1" in
      --lidar) export AIGOLFER_MAP_TARGET=/Game/Maps/Hole12_Lidar; shift ;;
      --polygon-trees) export AIGOLFER_MAP_TARGET=/Game/Maps/Hole12_Lidar_Polygon; shift ;;
      --textured-turf) export AIGOLFER_MAP_TARGET=/Game/Maps/Hole12_Lidar_Turf; shift ;;
      --flowers) export AIGOLFER_MAP_TARGET=/Game/Maps/Hole12_Lidar_Flowers_V2; shift ;;
      --quality) quality="${2:?Missing quality}"; shift 2 ;;
      *) break ;;
    esac
  done
  case "$quality" in
    high) res=(-ResX=1920 -ResY=1080); cmds="t.MaxFPS 60,sg.GlobalIlluminationQuality 2,sg.ReflectionQuality 3,sg.ShadowQuality 3,sg.TextureQuality 3,sg.AntiAliasingQuality 3,sg.EffectsQuality 3,sg.PostProcessQuality 3,sg.ViewDistanceQuality 3,sg.FoliageQuality 3,sg.ShadingQuality 3,r.AntiAliasingMethod 2,r.ScreenPercentage 100,r.MaxAnisotropy 16" ;;
    low) res=(-ResX=960 -ResY=540); cmds="t.MaxFPS 30,sg.GlobalIlluminationQuality 0,sg.ReflectionQuality 0,sg.ShadowQuality 1,sg.TextureQuality 1,sg.PostProcessQuality 1,r.AntiAliasingMethod 2,r.ScreenPercentage 60" ;;
    *) echo "Unknown quality: $quality" >&2; exit 2 ;;
  esac
  UNREAL_SKIP_BUILD=1 exec bash scripts/run-unreal-hole12.sh play "${res[@]}" "-ExecCmds=$cmds" "$@"
fi
if [[ ! -x .venv/bin/python ]]; then
  python_bin="${PYTHON_BIN:-python3}"
  "$python_bin" -m venv .venv
fi
if [[ "${1:-}" == --lidar ]]; then
  shift
  exec .venv/bin/python -u course-tools/setup_lidar_benchmark.py "$@"
fi
exec .venv/bin/python -u course-tools/setup_hole12.py "$@"
