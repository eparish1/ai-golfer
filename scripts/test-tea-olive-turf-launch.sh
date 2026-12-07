#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
mkdir -p "$tmp"/{scripts,unreal/Content/Maps,course-tools}
cp scripts/update-tea-olive-turf.sh "$tmp/scripts/"
cd "$tmp"
printf 'original map' >unreal/Content/Maps/AugustaFrontNine.umap
echo 'print("Bake fixture")' >course-tools/build_tea_olive_turf.py
cat >scripts/run-unreal-hole12.sh <<'STUB'
#!/usr/bin/env bash
set -eu
if [[ "${NO_SAVE:-0}" == 1 ]]; then exit 0; fi
printf '%s %s\n' "$AIGOLFER_MAP_TARGET" "$AIGOLFER_TEA_OLIVE_MODE" >"$AIGOLFER_SETUP_MARKER"
STUB
preview="$(PYTHON_BIN=python3 bash scripts/update-tea-olive-turf.sh --preview)"
grep -q 'Bake fixture' <<<"$preview"
grep -q 'Ready: Tea Olive turf preview' <<<"$preview"
backup="$(sed -n 's/^Map backup: //p' <<<"$preview")"
cmp "$backup" unreal/Content/Maps/AugustaFrontNine.umap
rm course-tools/build_tea_olive_turf.py
baseline="$(bash scripts/update-tea-olive-turf.sh --baseline)"
grep -q 'Ready: Tea Olive turf baseline' <<<"$baseline"
if NO_SAVE=1 bash scripts/update-tea-olive-turf.sh --baseline >failed.log 2>&1; then exit 1; fi
grep -q 'Editor did not confirm' failed.log
echo 'Preview and baseline paths confirm save and preserve a map backup'
