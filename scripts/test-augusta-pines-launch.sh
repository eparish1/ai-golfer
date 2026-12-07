#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
source="$PWD"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
cd "$tmp"
mkdir -p scripts course-tools unreal/Content/Maps
cp "$source"/scripts/{update-augusta-pines,setup-front-nine,setup-back-nine}.sh scripts
printf 'print("prepared meshes")\n' > course-tools/build_augusta_textured_pines.py
cat > scripts/run-unreal-hole12.sh <<'STUB'
#!/usr/bin/env bash
set -eu
echo "stub update $AIGOLFER_MAP_TARGET build=${UNREAL_SKIP_BUILD:-?}"
if [[ "${FAIL_FOR:-}" == "$AIGOLFER_MAP_TARGET" ]]; then echo "LogPython: Error: simulated placement error"; exit 0; fi
printf '%s\n' "$AIGOLFER_MAP_TARGET" > "$AIGOLFER_SETUP_MARKER"
STUB
export PYTHON_BIN=python3
unset UNREAL_SKIP_BUILD
if bash scripts/update-augusta-pines.sh; then exit 1; fi
touch unreal/Content/Maps/AugustaFrontNine.umap unreal/Content/Maps/AugustaBackNineSmooth.umap
for dir in front-nine back-nine-smooth; do
  mkdir -p "data/unreal/$dir"
  printf '[]\n' > "data/unreal/$dir/trees.json"
done
python3 - <<'PY'
import json
from pathlib import Path
for d,side,first in [("front-nine","front",1),("back-nine-smooth","back",10)]:
    (Path("data/unreal")/d/"landscape.json").write_text(json.dumps(dict(
        course_id=f"augusta-{side}-nine",holes=[{"number":i} for i in range(first,first+9)],
        terrain_interpolation="monotone-cubic",trees="trees.json")))
PY
f="data/unreal/back-nine-smooth/landscape.json"
mv "$f" "$f.hidden"
if bash scripts/update-augusta-pines.sh >preflight.log 2>&1; then exit 1; fi
! grep -q "stub update" preflight.log
mv "$f.hidden" "$f"
result="$(bash scripts/update-augusta-pines.sh)"
grep -q "AugustaFrontNine build=0" <<<"$result"
grep -q "AugustaBackNineSmooth build=1" <<<"$result"
! grep -q "AugustaBackNine build" <<<"$result"
backup="$(sed -n 's/^Map backups: //p' <<<"$result")"
cmp "$backup/AugustaFrontNine.umap" unreal/Content/Maps/AugustaFrontNine.umap
cmp "$backup/AugustaBackNineSmooth.umap" unreal/Content/Maps/AugustaBackNineSmooth.umap
result="$(bash scripts/setup-front-nine.sh --trees)"
grep -q "AugustaFrontNine build=0" <<<"$result"
! grep -q "AugustaBackNine" <<<"$result"
result="$(bash scripts/setup-back-nine.sh --smooth --trees)"
grep -q "AugustaBackNineSmooth build=0" <<<"$result"
if FAIL_FOR=/Game/Maps/AugustaBackNineSmooth bash scripts/update-augusta-pines.sh >failed.log 2>&1; then exit 1; fi
grep -q "Last pine update stage: Start Unreal Editor" failed.log
grep -q "did not confirm pine update for /Game/Maps/AugustaBackNineSmooth" failed.log
grep -q 'LogPython: Error: simulated placement error' failed.log
editor_log="$(sed -n 's/^Editor log: //p' failed.log)"
grep -q 'LogPython: Error: simulated placement error' "$editor_log"
echo 'Pine upgrade backups, early manifest guards, target selection and editor confirmation passed.'
