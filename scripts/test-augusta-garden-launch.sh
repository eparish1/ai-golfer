#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
mkdir -p "$tmp/scripts" "$tmp/unreal/Content/Maps"
cp scripts/update-augusta-garden.sh "$tmp/scripts/"
cd "$tmp"
cat >scripts/turf-python.sh <<'STUB'
py=true
STUB
cat >scripts/run-unreal-hole12.sh <<'STUB'
#!/usr/bin/env bash
set -eu
test -n "$AIGOLFER_GARDEN_ASSETS"
echo "Augusta garden: $AIGOLFER_MAP_TARGET build=$UNREAL_SKIP_BUILD"
if [[ "${FAIL_TARGET:-}" == "$AIGOLFER_MAP_TARGET" ]]; then
    echo "LogPython: Error: fixture"; exit 0
fi
echo "$AIGOLFER_MAP_TARGET" >"$AIGOLFER_SETUP_MARKER"
STUB
if bash scripts/update-augusta-garden.sh --front; then exit 1; fi
for name in AugustaFrontNine AugustaBackNineSmooth PebbleBeachBackNine; do
    echo "$name" >"unreal/Content/Maps/$name.umap"
done
both="$(UNREAL_SKIP_BUILD=0 bash scripts/update-augusta-garden.sh)"
grep -Fq '/Game/Maps/AugustaFrontNine build=0' <<<"$both"
grep -Fq '/Game/Maps/AugustaBackNineSmooth build=1' <<<"$both"
! grep -Fq 'Pebble' <<<"$both"
backup="$(sed -n 's/^Map backups: //p' <<<"$both")"
cmp "$backup/AugustaFrontNine.umap" unreal/Content/Maps/AugustaFrontNine.umap
if FAIL_TARGET=/Game/Maps/AugustaBackNineSmooth bash scripts/update-augusta-garden.sh --back >failed.log 2>&1; then exit 1; fi
grep -q 'LogPython: Error: fixture' failed.log
! grep -q '^Ready:' failed.log
echo 'Garden updater map selection, backups and marker guard passed'
