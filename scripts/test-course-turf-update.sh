#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
mkdir -p "$tmp/scripts" "$tmp/unreal/Content/Maps" "$tmp/data/unreal/"{front-nine,back-nine-smooth}
cp scripts/update-course-turf.sh "$tmp/scripts/"
cd "$tmp"
cat >scripts/turf-python.sh <<'STUB'
py=true
STUB
cat >scripts/run-unreal-hole12.sh <<'STUB'
#!/usr/bin/env bash
set -eu
printf '%s build=%s\n' "$AIGOLFER_MAP_TARGET" "$UNREAL_SKIP_BUILD" >> calls.log
[[ -z "${BAD_SAVE:-}" ]] || exit 0
test -f "$AIGOLFER_LANDSCAPE_MANIFEST"
echo "$AIGOLFER_MAP_TARGET" >"$AIGOLFER_SETUP_MARKER"
STUB
cat >scripts/update-pebble-visuals.sh <<'STUB'
echo "Pebble build=$UNREAL_SKIP_BUILD" >> calls.log
STUB
if bash scripts/update-course-turf.sh; then exit 1; fi
for name in AugustaFrontNine AugustaBackNineSmooth PebbleBeachFrontNine; do
    echo "$name" >"unreal/Content/Maps/$name.umap"
done
touch data/unreal/{front-nine,back-nine-smooth}/landscape.json
output="$(bash scripts/update-course-turf.sh)"
grep -Fq '/Game/Maps/AugustaFrontNine build=0' calls.log
grep -Fq '/Game/Maps/AugustaBackNineSmooth build=1' calls.log
grep -Fq 'Pebble build=1' calls.log
backup="$(sed -n 's/^Augusta map backups: //p' <<<"$output")"
cmp "$backup/AugustaFrontNine.umap" unreal/Content/Maps/AugustaFrontNine.umap
if BAD_SAVE=1 bash scripts/update-course-turf.sh --augusta > failed.log 2>&1; then exit 1; fi
grep -q 'Editor did not confirm' failed.log
! grep -q '^Ready:' failed.log
echo 'Course turf updater targets, backups and save marker passed'
