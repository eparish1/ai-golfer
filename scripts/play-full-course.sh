#!/usr/bin/env bash
# One session and one scorecard, with a map transition at the turn.
set -euo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$root"
back=auto
build_missing=1
install_only=0
trees=light
play=()
while [[ $# -gt 0 ]]; do
  case "$1" in
    --help)
      echo "Usage: bash scripts/play-full-course.sh [--back auto|smooth|original] [--profile air|air-lite|standard] [--trees light|thinned|full] [--stats] [--player "Name"] [--no-build-missing] [--install-only] [-- play flags]"
      echo "Defaults to ChatGPT commentary throughout the round; use -- --commentary=local to play offline."
      exit 0;;
    --back)
      [[ $# -ge 2 ]] || { echo "Missing --back value." >&2; exit 2; }
      case "$2" in auto|smooth|original) back="$2";; *) echo "Unknown back-nine map: $2" >&2; exit 2;; esac
      shift 2;;
    --profile)
      [[ $# -ge 2 ]] || { echo "Missing --profile value." >&2; exit 2; }
      case "$2" in air|air-lite|standard) play+=("$1" "$2");; *) echo "Unknown profile: $2" >&2; exit 2;; esac
      shift 2;;
    --trees)
      [[ $# -ge 2 ]] || { echo "Missing --trees value." >&2; exit 2; }
      case "$2" in light|thinned|full) trees="$2";; *) echo "Unknown tree density: $2" >&2; exit 2;; esac
      shift 2;;
    --player)
      [[ $# -ge 2 && -n "${2//[[:space:]]/}" && "$2" != --* ]] || { echo "Missing --player name." >&2; exit 2; }
      export AIGOLFER_PLAYER_NAME="$2"
      shift 2;;
    --stats) play+=("$1"); shift;;
    --install-only) install_only=1; shift;;
    --no-build-missing) build_missing=0; shift;;
    --) shift; break;;
    *) echo "Unknown full-round option: $1" >&2; exit 2;;
  esac
done
# Default only the full-course entry point. An explicit mode retains its
# normal settings, including highlights-only if ChatGPT is explicitly selected.
commentary_default=(--commentary=chatgpt --commentary-every-line)
for option in "$@"; do
  case "$option" in
    --commentary=*) commentary_default=();;
    -[Hh][Oo][Ll][Ee]=*|-[Ss][Ee][Aa][Ss][Oo][Nn]*|-[Gg][Oo][Ll][Ff][Bb][Aa][Cc][Kk]*|-[Gg][Oo][Ll][Ff][Ff][Uu][Ll][Ll]*)
      echo "Full rounds start at No. 1. Use the standalone maps for hole selection or season mode." >&2; exit 2;;
  esac
done

maps="$root/unreal/Content/Maps"
if [[ "$back" == auto ]]; then
  if [[ -f "$maps/AugustaBackNineSmooth.umap" && -s data/unreal/back-nine-smooth/landscape.json ]]; then
    back=smooth
  elif [[ -f "$maps/AugustaBackNine.umap" && -s data/unreal/back-nine/landscape.json ]]; then
    back=original
  else
    back=smooth
  fi
fi

front_map="$maps/AugustaFrontNine.umap"
build_back=()
game_flags=(-GolfFullRound)
case "$trees" in
  light) game_flags+=(-GolfLightTrees -GolfTreeRenderBudget);;
  thinned) game_flags+=(-GolfLightTrees);;
esac
if [[ "$back" == smooth ]]; then
  back_map="$maps/AugustaBackNineSmooth.umap"
  back_dir=back-nine-smooth
  build_back+=(--smooth)
else
  back_map="$maps/AugustaBackNine.umap"
  back_dir=back-nine
  game_flags+=(-GolfBackOriginal)
fi
if [[ "$build_missing" == 0 && ( ! -f "$front_map" || ! -f "$back_map" ) ]]; then
  echo "Both maps must exist. Run without --no-build-missing to build only what's missing." >&2; exit 1
fi

if [[ ! -f "$front_map" ]]; then
  echo "Front map missing. Building holes 1–9 once."
  front_flags=()
  if [[ -s data/unreal/front-nine/front-nine-detail.json && -s data/unreal/front-nine/grandstands-detail.json ]]; then
    front_flags+=(--from-prepared)
  elif [[ -s data/back-nine/osm-raw.json ]]; then
    front_flags+=(--osm-json data/back-nine/osm-raw.json)
  fi
  bash scripts/setup-front-nine.sh ${front_flags[@]+"${front_flags[@]}"}
fi
if [[ ! -f "$back_map" ]]; then
  echo "Back map missing. Building holes 10–18 once."
  if [[ -s "data/unreal/$back_dir/landscape.json" ]]; then
    build_back+=(--from-prepared)
  fi
  bash scripts/setup-back-nine.sh ${build_back[@]+"${build_back[@]}"}
fi
[[ -f "$front_map" && -f "$back_map" ]] || { echo "Map setup did not produce both maps." >&2; exit 1; }

surface_python="${PYTHON_BIN:-$root/.venv/bin/python}"
if ! command -v "$surface_python" >/dev/null 2>&1; then surface_python=python3; fi
for dir in front-nine "$back_dir"; do
  manifest="data/unreal/$dir/landscape.json"
  cache="data/unreal/$dir/play_surface.bin"
  if [[ ! -s "$manifest" ]]; then
    echo "Missing play data for $dir. Restore its prepared export; no maps were overwritten." >&2; exit 1
  fi
  if [[ ! -s "$cache" ]]; then
    "$surface_python" course-tools/export_play_surface.py "$manifest"
  fi
done
"$surface_python" course-tools/validate_full_round_inputs.py data/unreal/front-nine "data/unreal/$back_dir"
if [[ "$install_only" == 1 ]]; then
  echo "Augusta is ready in the clubhouse."
  exit 0
fi
echo "Augusta: 18 holes, starting on No. 1. The turn goes directly to No. 10."
echo "Course maps: $(basename "$front_map") and $(basename "$back_map")"
exec bash scripts/setup-front-nine.sh --play ${play[@]+"${play[@]}"} -- "${game_flags[@]}" ${commentary_default[@]+"${commentary_default[@]}"} "$@"
