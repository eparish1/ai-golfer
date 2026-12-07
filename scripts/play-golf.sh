#!/usr/bin/env bash
# Launch the clubhouse without loading any course. Install courses separately.
set -euo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$root"
profile=balanced
trees=auto
render_scale=""
while [[ $# -gt 0 ]]; do
  case "$1" in
    --help)
      echo 'Usage: bash scripts/play-golf.sh [--profile balanced|lumen-lite|air|air-lite|standard] [--trees light|thinned|full] [--render-scale 50..100] [--player "Name"] [--stats] [-- commentary flags]'
      echo 'Balanced graphics and full trees by default; air-lite defaults to light trees.'
      echo 'One-time course setup: bash scripts/play-golf.sh --install augusta|pebble|all'
      exit 0;;
    --install)
      if [[ $# != 2 ]]; then echo 'Choose augusta, pebble, or all after --install.' >&2; exit 2; fi
      case "$2" in
        augusta) exec bash scripts/play-full-course.sh --install-only;;
        pebble) exec bash scripts/play-pebble-beach.sh --install-only;;
        all) bash scripts/play-full-course.sh --install-only
             exec bash scripts/play-pebble-beach.sh --install-only;;
        *) echo 'Choose augusta, pebble, or all after --install.' >&2; exit 2;;
      esac;;
    --profile|--trees|--player|--render-scale)
      [[ $# -ge 2 && -n "${2//[[:space:]]/}" && "$2" != --* ]] || { echo "Missing $1 value." >&2; exit 2; }
      case "$1:$2" in
        --profile:balanced|--profile:lumen-lite|--profile:air|--profile:air-lite|--profile:standard) profile="$2";;
        --trees:light|--trees:thinned|--trees:full) trees="$2";;
        --player:*) export AIGOLFER_PLAYER_NAME="$2";;
        --render-scale:*) render_scale="$2";;
        *) echo "Invalid $1 value: $2" >&2; exit 2;;
      esac
      shift 2;;
    --stats) export AIGOLFER_SHOW_FRAME_STATS=1; shift;;
    --) shift; break;;
    *) echo "Unknown clubhouse option: $1" >&2; exit 2;;
  esac
done
default=(--commentary=chatgpt --commentary-every-line)
for flag in "$@"; do case "$flag" in --commentary=*) default=();; esac; done
if [[ "$trees" == auto ]]; then
  trees=full
  if [[ "$profile" == air-lite ]]; then trees=light; fi
fi
forest=()
export AIGOLFER_AUTHORED_TREE_LODS=0
case "$trees" in
  light) forest=(-GolfLightTrees -GolfTreeRenderBudget);;
  thinned) forest=(-GolfLightTrees);;
  full) export AIGOLFER_AUTHORED_TREE_LODS=1;;
esac
export AIGOLFER_MAP_TARGET=/Engine/Maps/Entry AIGOLFER_QUALITY_PROFILE="$profile" AIGOLFER_RENDER_SCALE="$render_scale"
exec bash scripts/run-unreal-hole12.sh play ${forest[@]+"${forest[@]}"} ${default[@]+"${default[@]}"} "$@"
