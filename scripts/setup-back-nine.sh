#!/usr/bin/env bash
# Prepare and optionally build a separate AugustaBackNine map.
set -euo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$root"
py="${PYTHON_BIN:-$root/.venv/bin/python}"
target=/Game/Maps/AugustaBackNine
map="$root/unreal/Content/Maps/AugustaBackNine.umap"
prepare_only=0
prepared=0
args=()
while [[ $# -gt 0 ]]; do
  case "$1" in
    --play)
      shift
      export AIGOLFER_MAP_TARGET="$target"
      exec bash scripts/run-unreal-hole12.sh play "$@";;
    --prepare-only) prepare_only=1; shift;;
    --from-prepared) prepared=1; shift;;
    --reuse-dem) args+=("$1"); shift;;
    --spacing|--landscape-size|--osm-json)
      [[ $# -ge 2 ]] || { echo "Missing value for $1" >&2; exit 2; }
      args+=("$1" "$2"); shift 2;;
    --help)
      echo "Usage: bash scripts/setup-back-nine.sh [--prepare-only | --from-prepared | --play] [--reuse-dem] [--osm-json PATH] [--spacing 1|2] [--landscape-size 1009|2017]"
      exit 0;;
    *) echo "Unknown option: $1" >&2; exit 2;;
  esac
done
if [[ "$prepare_only" == 0 && -e "$map" ]]; then
  echo "AugustaBackNine.umap already exists; it will not be overwritten." >&2
  exit 1
fi
if [[ "$prepared" == 1 && ( "$prepare_only" == 1 || "${#args[@]}" != 0 ) ]]; then
  echo "--from-prepared cannot be combined with preparation options." >&2
  exit 2
fi
if ! "$py" -c 'import rasterio, shapely; assert hasattr(shapely, "constrained_delaunay_triangles")'; then
  echo 'Use the project Python with course-tools/requirements.txt and shapely==2.1.2 installed.' >&2
  exit 1
fi
export AIGOLFER_LANDSCAPE_MANIFEST="$root/data/unreal/back-nine/landscape.json"
if [[ "$prepared" == 0 ]]; then
  # Bash 3.2 with nounset needs the extra guard for empty arrays.
  "$py" course-tools/build_back_nine.py ${args[@]+"${args[@]}"}
fi
"$py" course-tools/validate_unreal_export.py "$AIGOLFER_LANDSCAPE_MANIFEST"
if [[ "$prepare_only" == 1 ]]; then exit 0; fi
export AIGOLFER_MAP_TARGET="$target"
export AIGOLFER_VEGETATION_MANIFEST="$root/data/unreal/back-nine/vegetation/assets.json"
export AIGOLFER_POLYGON_WATER=1 AIGOLFER_SAFE_LIGHTING=1
# New maps get original ambience. Existing maps are never changed by setup.
export AIGOLFER_SKIP_AMBIENCE="${AIGOLFER_SKIP_AMBIENCE:-0}"
if [[ "$AIGOLFER_SKIP_AMBIENCE" != 1 ]]; then
  "$py" course-tools/build_ambience.py
fi
export AIGOLFER_BENCHMARK_TURF=1 AIGOLFER_TEXTURED_TURF=1 AIGOLFER_SKIP_GENERATED_TURF=1
unset AIGOLFER_BENCHMARK_TREE_PATHS AIGOLFER_REQUIRE_FLOWERS AIGOLFER_SKIP_WATER AIGOLFER_PLANTING_OVERRIDE
"$py" - "$AIGOLFER_VEGETATION_MANIFEST" <<'PY2'
import json,sys
entries=json.load(open(sys.argv[1]))["assets"]
if {a["role"] for a in entries if a.get("asset_revision")=="bloom_v2"} != {"azalea_pink","azalea_magenta","azalea_white"}:
    raise SystemExit("Prepared back-nine uses the old flowers. Run setup with --prepare-only --reuse-dem first.")
PY2
setup="$(mktemp -d "${TMPDIR:-/tmp}/aigolfer-back-nine.XXXXXX")"
trap 'rm -f "$setup/saved"; rmdir "$setup"' EXIT
export AIGOLFER_SETUP_MARKER="$setup/saved"
bash scripts/run-unreal-hole12.sh editor -unattended -nosound \
  "-ExecutePythonScript=$root/unreal/Content/Python/generate_hole12_map.py"
if [[ ! -f "$map" || ! -f "$AIGOLFER_SETUP_MARKER" || "$(cat "$AIGOLFER_SETUP_MARKER")" != "$target" ]]; then
  echo "Editor did not confirm a saved back-nine map. An incomplete map, if any, was not removed." >&2
  exit 1
fi
echo "Ready: bash scripts/setup-back-nine.sh --play"
