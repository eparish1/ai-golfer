#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
mkdir -p "$tmp/scripts" "$tmp/unreal/Content/Maps" "$tmp/data/unreal/"{pebble-front-nine,pebble-back-nine}
cp scripts/update-pebble-visuals.sh "$tmp/scripts/"
cd "$tmp"
cat >scripts/prepare-pebble-visuals.sh <<'STUB'
#!/usr/bin/env bash
set -e
[[ -f "$1" ]]
printf 'Bake %s\n' "$1"
STUB
cat >scripts/run-unreal-hole12.sh <<'STUB'
#!/usr/bin/env bash
set -eu
echo "Pebble coastal trees: $AIGOLFER_MAP_TARGET build=$UNREAL_SKIP_BUILD"
if [[ "${FAIL_TARGET:-}" == "$AIGOLFER_MAP_TARGET" ]]; then
    echo 'LogPython: Error: fixture'; exit 0
fi
echo "$AIGOLFER_MAP_TARGET" >"$AIGOLFER_SETUP_MARKER"
STUB
if bash scripts/update-pebble-visuals.sh --front; then exit 1; fi
for name in PebbleBeachFrontNine PebbleBeachBackNine AugustaFrontNine; do
    echo "$name" >"unreal/Content/Maps/$name.umap"
done
touch data/unreal/pebble-{front,back}-nine/landscape.json
both="$(UNREAL_SKIP_BUILD=0 bash scripts/update-pebble-visuals.sh)"
grep -Fq '/Game/Maps/PebbleBeachFrontNine build=0' <<<"$both"
grep -Fq '/Game/Maps/PebbleBeachBackNine build=1' <<<"$both"
! grep -Fq 'Augusta' <<<"$both"
backup="$(sed -n 's/^Map backups: //p' <<<"$both")"
cmp "$backup/PebbleBeachFrontNine.umap" unreal/Content/Maps/PebbleBeachFrontNine.umap
cmp "$backup/PebbleBeachBackNine.umap" unreal/Content/Maps/PebbleBeachBackNine.umap
if FAIL_TARGET=/Game/Maps/PebbleBeachBackNine bash scripts/update-pebble-visuals.sh --back >failed.log 2>&1; then exit 1; fi
grep -q 'LogPython: Error: fixture' failed.log
! grep -q '^Ready:' failed.log
echo 'Pebble visuals updater targets, backups and marker guard passed'
