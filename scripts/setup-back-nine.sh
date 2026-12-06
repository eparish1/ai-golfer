#!/usr/bin/env bash
# Prepare and optionally build a separate AugustaBackNine map.
set -euo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$root"
py="${PYTHON_BIN:-$root/.venv/bin/python}"
target=/Game/Maps/AugustaBackNine
out="$root/data/unreal/back-nine"
interpolation=bilinear
play=0
profile=""
stats=0
season=0
detail_mode=""
prepare_only=0
prepared=0
args=()
while [[ $# -gt 0 ]]; do
  case "$1" in
    --play) play=1; shift;;
    --profile)
      [[ $# -ge 2 ]] || { echo "Missing value for --profile (air, air-lite, or standard)" >&2; exit 2; }
      case "$2" in air|air-lite|standard) profile="$2";; *) echo "Unknown profile: $2" >&2; exit 2;; esac
      shift 2;;
    --stats) stats=1; shift;;
    --season) season=1; shift;;
    --upgrade|--update|--add-camellia|--add-details|--add-grandstands|--afternoon|--trees|--graphics|--grass-lite)
      if [[ -n "$detail_mode" ]]; then echo "Select one detail install mode." >&2; exit 2; fi
      detail_mode="$1"; [[ "$detail_mode" != --update ]] || detail_mode=--upgrade; shift;;
    --smooth)
      target=/Game/Maps/AugustaBackNineSmooth
      out="$root/data/unreal/back-nine-smooth"
      interpolation=monotone-cubic
      shift;;
    --)
      shift; break;;
    --prepare-only) prepare_only=1; shift;;
    --from-prepared) prepared=1; shift;;
    --reuse-dem) args+=("$1"); shift;;
    --spacing|--landscape-size|--osm-json)
      [[ $# -ge 2 ]] || { echo "Missing value for $1" >&2; exit 2; }
      args+=("$1" "$2"); shift 2;;
    --help)
      echo "Usage: bash scripts/setup-back-nine.sh [--upgrade | --play | --prepare-only | --from-prepared] [--smooth]"
      echo "  --upgrade (also --update): install scenery and afternoon lighting in an existing map."
      echo "  --trees: replace project-managed pines with the new Augusta pines."
      echo "  --graphics: install V9 photographic ground and vector-derived edge masks in an existing map."
      echo "  --grass-lite: update existing V9 ground with foreground-only grass, reusing downloaded textures and masks."
      echo "  --play defaults to Air graphics; --profile air-lite lowers the load further."
      echo "  --profile standard restores full graphics; --stats shows frame timings."
      echo "  --season: play or resume the offline three-event Augusta Series."
      echo "  --afternoon: update only lighting; no terrain data or rebake needed."
      echo "  --add-camellia | --add-details | --add-grandstands: install only that pass."
      echo "  Fresh bake options: --reuse-dem --osm-json PATH --spacing 1|2 --landscape-size 1009|2017."
      exit 0;;
    *) if [[ "$play" == 1 ]]; then break; fi; echo "Unknown option: $1" >&2; exit 2;;
  esac
done
if [[ "$play" == 1 ]]; then
  export AIGOLFER_QUALITY_PROFILE="${profile:-${AIGOLFER_QUALITY_PROFILE:-air}}"
  if [[ "$stats" == 1 ]]; then export AIGOLFER_SHOW_FRAME_STATS=1; fi
  if [[ "$season" == 1 ]]; then set -- -Season "$@"; fi
elif [[ -n "$profile" || "$stats" == 1 || "$season" == 1 ]]; then
  echo "--profile, --stats, and --season require --play." >&2; exit 2
fi
export AIGOLFER_MAP_TARGET="$target"
map="$root/unreal/Content/${target#/Game/}.umap"
if [[ "$play" == 1 ]]; then
  if [[ "$prepared" == 1 || "$prepare_only" == 1 || -n "$detail_mode" || "${#args[@]}" != 0 ]]; then
    echo "--play cannot be combined with terrain preparation options." >&2
    exit 2
  fi
  exec bash scripts/run-unreal-hole12.sh play "$@"
fi
if [[ "$#" != 0 ]]; then echo "Unreal arguments after -- require --play." >&2; exit 2; fi
if [[ -n "$detail_mode" ]]; then
  if [[ "$prepared" == 1 || "$prepare_only" == 1 || "${#args[@]}" != 0 ]]; then
    echo "$detail_mode installs into an existing map and doesn't take preparation options." >&2
    exit 2
  fi
  if [[ ! -f "$map" ]]; then
    echo "No existing map at $target. Run the regular setup first." >&2
    exit 1
  fi
  if [[ "$detail_mode" == --trees ]]; then
    selection=--back
    if [[ "$interpolation" == monotone-cubic ]]; then selection=--smooth; fi
    exec bash scripts/update-augusta-pines.sh "$selection"
  fi
  if [[ "$detail_mode" == --afternoon ]]; then
    installer=back_nine_afternoon.py
  else
    export AIGOLFER_LANDSCAPE_MANIFEST="$out/landscape.json"
    if [[ ! -f "$AIGOLFER_LANDSCAPE_MANIFEST" ]]; then
      echo "Missing prepared data for $target. Restore its matching landscape export before updating." >&2
      exit 1
    fi
    "$py" - "$AIGOLFER_LANDSCAPE_MANIFEST" "$interpolation" <<'MANIFEST'
import json,sys
manifest=json.load(open(sys.argv[1]))
if manifest.get("course_id")!="augusta-back-nine" or manifest.get("terrain_interpolation","bilinear")!=sys.argv[2]:
    raise SystemExit("Prepared terrain does not match the selected back-nine map.")
MANIFEST
    if [[ "$detail_mode" == --graphics || "$detail_mode" == --grass-lite ]]; then
      if [[ "$detail_mode" == --graphics ]]; then
        "$py" course-tools/fetch_materials.py --visual --output-dir data/materials-visual-v1
        "$py" course-tools/build_visual_masks.py "$AIGOLFER_LANDSCAPE_MANIFEST" data/back-nine/features.geojson
      else
        if [[ ! -f "$out/visual_v1/manifest.json" || ! -f "$root/data/materials-visual-v1/manifest.json" ]]; then
          echo "V9 visual cache missing. Run --graphics first." >&2
          exit 1
        fi
      fi
      export AIGOLFER_MATERIALS_DIR="$root/data/materials-visual-v1"
      installer=install_visual_ground.py
    elif [[ "$detail_mode" == --add-grandstands ]]; then
      "$py" course-tools/detail_grandstands.py "$AIGOLFER_LANDSCAPE_MANIFEST"
      installer=place_grandstands.py
    else
      "$py" course-tools/detail_camellia.py "$AIGOLFER_LANDSCAPE_MANIFEST" data/back-nine/features.geojson
      installer=place_camellia.py
      if [[ "$detail_mode" == --add-details || "$detail_mode" == --upgrade ]]; then
        "$py" course-tools/detail_back_nine.py "$AIGOLFER_LANDSCAPE_MANIFEST" data/back-nine/osm-raw.json
        installer=place_back_nine_details.py
      fi
      if [[ "$detail_mode" == --upgrade ]]; then
        # Fit the stands against the newly prepared scenery, not stale plant data.
        "$py" course-tools/detail_grandstands.py "$AIGOLFER_LANDSCAPE_MANIFEST"
        "$py" course-tools/export_play_surface.py "$AIGOLFER_LANDSCAPE_MANIFEST"
        export AIGOLFER_FULL_BACK_NINE_UPGRADE=1
        if [[ "${AIGOLFER_SKIP_AMBIENCE:-0}" != 1 ]]; then
          "$py" course-tools/build_ambience.py
        fi
      fi
    fi
  fi
  mkdir -p "$root/failed_maps"
  backup="$(mktemp -d "$root/failed_maps/BackNineDetails-backup.XXXXXX")"
  cp -p "$map" "$backup/${map##*/}"
  echo "Map backup: $backup/${map##*/}"
  setup="$(mktemp -d "${TMPDIR:-/tmp}/aigolfer-details.XXXXXX")"
  trap 'rm -f "$setup/saved"; rmdir "$setup"' EXIT
  export AIGOLFER_SETUP_MARKER="$setup/saved"
  bash scripts/run-unreal-hole12.sh editor -unattended -nosound \
    "-ExecutePythonScript=$root/unreal/Content/Python/$installer"
  if [[ ! -f "$AIGOLFER_SETUP_MARKER" || "$(cat "$AIGOLFER_SETUP_MARKER")" != "$target" ]]; then
    echo "Editor did not confirm the map update. Kept original map backup at $backup." >&2
    exit 1
  fi
  echo "Installed $detail_mode in $target"
  exit 0
fi
if [[ "$prepare_only" == 0 && -e "$map" ]]; then
  echo "${map##*/} already exists; it will not be overwritten." >&2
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
export AIGOLFER_LANDSCAPE_MANIFEST="$out/landscape.json"
if [[ "$prepared" == 0 ]]; then
  # Bash 3.2 with nounset needs the extra guard for empty arrays.
  "$py" course-tools/build_back_nine.py --output-dir "$out" --terrain-interpolation "$interpolation" ${args[@]+"${args[@]}"}
fi
"$py" course-tools/validate_unreal_export.py "$AIGOLFER_LANDSCAPE_MANIFEST"
if [[ "$prepare_only" == 1 ]]; then exit 0; fi
if [[ "$prepared" == 1 && ! -f "$out/back-nine-detail.json" ]]; then
  echo "Adding detail files to the existing prepared export."
  "$py" course-tools/detail_camellia.py "$AIGOLFER_LANDSCAPE_MANIFEST" data/back-nine/features.geojson
  "$py" course-tools/detail_back_nine.py "$AIGOLFER_LANDSCAPE_MANIFEST" data/back-nine/osm-raw.json
fi
if [[ "$prepared" == 1 && ! -f "$out/grandstands-detail.json" ]]; then
  "$py" course-tools/detail_grandstands.py "$AIGOLFER_LANDSCAPE_MANIFEST"
fi
"$py" course-tools/build_augusta_textured_pines.py
export AIGOLFER_VEGETATION_MANIFEST="$out/vegetation/assets.json"
export AIGOLFER_POLYGON_WATER=1 AIGOLFER_SAFE_LIGHTING=1
# New maps get original ambience. Existing maps are never changed by setup.
export AIGOLFER_SKIP_AMBIENCE="${AIGOLFER_SKIP_AMBIENCE:-0}"
if [[ "$AIGOLFER_SKIP_AMBIENCE" != 1 ]]; then
  "$py" course-tools/build_ambience.py
fi
export AIGOLFER_BENCHMARK_TURF=1 AIGOLFER_TEXTURED_TURF=1 AIGOLFER_SKIP_GENERATED_TURF=1
unset AIGOLFER_BENCHMARK_TREE_PATHS AIGOLFER_REQUIRE_FLOWERS AIGOLFER_SKIP_WATER AIGOLFER_PLANTING_OVERRIDE
"$py" - "$AIGOLFER_VEGETATION_MANIFEST" "$AIGOLFER_LANDSCAPE_MANIFEST" "$interpolation" <<'PY2'
import json,sys
entries=json.load(open(sys.argv[1]))["assets"]
manifest=json.load(open(sys.argv[2]))
if manifest.get("terrain_interpolation","bilinear") != sys.argv[3]:
    raise SystemExit("Prepared terrain does not match the selected map variant.")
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
flag=""
if [[ "$interpolation" == monotone-cubic ]]; then flag=" --smooth"; fi
echo "Ready: bash scripts/setup-back-nine.sh$flag --play"
