#!/usr/bin/env bash
# A separate map keeps the front and back nine out of memory at the same time.
set -euo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$root"
py="${PYTHON_BIN:-$root/.venv/bin/python}"
target=/Game/Maps/AugustaFrontNine
out="$root/data/unreal/front-nine"
map="$root/unreal/Content/Maps/AugustaFrontNine.umap"
prepare_only=0
prepared=0
play=0
stats=0
trees=0
profile=""
args=()
while [[ $# > 0 ]]; do
  case "$1" in
    --help)
      echo 'Usage: bash scripts/setup-front-nine.sh [--prepare-only | --from-prepared | --play] [--profile air|air-lite|standard] [--stats]'
      echo '  --trees: replace project-managed pines without rebuilding terrain.'
      echo '  Bake options: --reuse-dem --osm-json PATH. Play arguments follow --.'
      exit 0;;
    --prepare-only) prepare_only=1; shift;;
    --from-prepared) prepared=1; shift;;
    --play) play=1; shift;;
    --stats) stats=1; shift;;
    --trees) trees=1; shift;;
    --profile)
      [[ $# -ge 2 ]] || { echo 'Missing --profile value' >&2; exit 2; }
      case "$2" in air|air-lite|standard) profile="$2";; *) echo "Unknown profile: $2" >&2; exit 2;; esac
      shift 2;;
    --osm-json)
      [[ $# -ge 2 ]] || { echo 'Missing --osm-json path' >&2; exit 2; }
      args+=("$1" "$2"); shift 2;;
    --reuse-dem) args+=("$1"); shift;;
    --) shift; break;;
    *) echo "Unknown front-nine option: $1" >&2; exit 2;;
  esac
done
if [[ "$trees" == 1 ]]; then
  if [[ "$play" == 1 || "$prepare_only" == 1 || "$prepared" == 1 || "$stats" == 1 || -n "$profile" || "${#args[@]}" != 0 || "$#" != 0 ]]; then
    echo '--trees cannot be combined with other front-nine options.' >&2; exit 2
  fi
  exec bash scripts/update-augusta-pines.sh --front
fi
export AIGOLFER_MAP_TARGET="$target"
if [[ "$play" == 1 ]]; then
  if [[ "$prepare_only" == 1 || "$prepared" == 1 || "${#args[@]}" != 0 ]]; then
    echo 'Play cannot also bake terrain.' >&2; exit 2
  fi
  for arg in "$@"; do
    case "$arg" in -[Ss][Ee][Aa][Ss][Oo][Nn])
      echo 'The season currently uses the back-nine map.' >&2; exit 2;;
    esac
  done
  export AIGOLFER_QUALITY_PROFILE="${profile:-${AIGOLFER_QUALITY_PROFILE:-air}}"
  if [[ "$stats" == 1 ]]; then export AIGOLFER_SHOW_FRAME_STATS=1; fi
  exec bash scripts/run-unreal-hole12.sh play "$@"
fi
if [[ "$#" != 0 || -n "$profile" || "$stats" == 1 ]]; then echo 'Play flags require --play.' >&2; exit 2; fi
if [[ "$prepared" == 1 && ( "$prepare_only" == 1 || "${#args[@]}" != 0 ) ]]; then
  echo '--from-prepared cannot also bake terrain.' >&2; exit 2
fi
if [[ "$prepare_only" == 0 && -e "$map" ]]; then
  echo "Existing map will not be replaced: $map" >&2; exit 1
fi
if ! "$py" -c 'import rasterio, shapely; assert hasattr(shapely, "constrained_delaunay_triangles")'; then
  echo 'Use the project Python with course-tools/requirements.txt installed.' >&2; exit 1
fi
export AIGOLFER_LANDSCAPE_MANIFEST="$out/landscape.json"
if [[ "$prepared" == 0 ]]; then
  "$py" course-tools/build_back_nine.py --nine front --source-dir data/front-nine --output-dir "$out" \
    --terrain-interpolation monotone-cubic ${args[@]+"${args[@]}"}
fi
"$py" course-tools/validate_unreal_export.py "$AIGOLFER_LANDSCAPE_MANIFEST"
"$py" - "$out" <<'CHECK'
import json,sys
from pathlib import Path
d=Path(sys.argv[1])
m=json.loads((d/"landscape.json").read_text())
if (m.get("course_id")!="augusta-front-nine" or [h["number"] for h in m.get("holes",[])]!=list(range(1,10))
    or any(len(h.get("sunday_pin_delta_cm",[]))!=3 for h in m["holes"])):
    raise SystemExit("Expected a complete front-nine layout and Sunday pin settings.")
for f in ("front-nine-detail.json","front-hole-details/assets.json","grandstands-detail.json","vegetation/assets.json"):
    if not (d/f).is_file():raise SystemExit("Missing prepared front-nine asset: "+f)
CHECK
if [[ "$prepare_only" == 1 ]]; then exit 0; fi
"$py" course-tools/build_augusta_textured_pines.py
export AIGOLFER_VEGETATION_MANIFEST="$out/vegetation/assets.json"
export AIGOLFER_POLYGON_WATER=1 AIGOLFER_SAFE_LIGHTING=1
export AIGOLFER_BENCHMARK_TURF=1 AIGOLFER_TEXTURED_TURF=1 AIGOLFER_SKIP_GENERATED_TURF=1
unset AIGOLFER_BENCHMARK_TREE_PATHS AIGOLFER_REQUIRE_FLOWERS AIGOLFER_SKIP_WATER AIGOLFER_PLANTING_OVERRIDE
if [[ "${AIGOLFER_SKIP_AMBIENCE:-0}" != 1 ]]; then "$py" course-tools/build_ambience.py; fi
setup="$(mktemp -d "${TMPDIR:-/tmp}/aigolfer-front-nine.XXXXXX")"
trap 'rm -f "$setup/saved"; rmdir "$setup"' EXIT
export AIGOLFER_SETUP_MARKER="$setup/saved"
bash scripts/run-unreal-hole12.sh editor -unattended -nosound \
  "-ExecutePythonScript=$root/unreal/Content/Python/generate_hole12_map.py"
if [[ ! -f "$map" || ! -f "$AIGOLFER_SETUP_MARKER" || "$(cat "$AIGOLFER_SETUP_MARKER")" != "$target" ]]; then
  echo 'Editor did not confirm the saved map. An incomplete map, if any, was kept.' >&2
  exit 1
fi
echo 'Ready: bash scripts/setup-front-nine.sh --play'
