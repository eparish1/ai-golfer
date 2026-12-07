#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
mkdir -p "$tmp"/{scripts,unreal/Content/Maps}
cp scripts/update-augusta-lighting.sh "$tmp/scripts/"
cd "$tmp"
cat >scripts/run-unreal-hole12.sh <<'STUB'
#!/usr/bin/env bash
set -eu
echo "Augusta light: test editor $AIGOLFER_MAP_TARGET build=$UNREAL_SKIP_BUILD look=$AIGOLFER_AUGUSTA_LIGHT_LOOK"
if [[ "${FAIL_MAP:-}" == "$AIGOLFER_MAP_TARGET" ]]; then
    echo "LogPython: Error: fixture"
else
    echo "$AIGOLFER_MAP_TARGET" >"$AIGOLFER_SETUP_MARKER"
fi
STUB
if bash scripts/update-augusta-lighting.sh --front; then exit 1; fi
printf 'original' > unreal/Content/Maps/AugustaFrontNine.umap
printf 'smooth' > unreal/Content/Maps/AugustaBackNineSmooth.umap
printf 'pebble' > unreal/Content/Maps/PebbleBeachFrontNine.umap
result="$(UNREAL_SKIP_BUILD=0 bash scripts/update-augusta-lighting.sh)"
grep -Fq 'AugustaFrontNine build=0 look=afternoon' <<<"$result"
grep -Fq 'AugustaBackNineSmooth build=1' <<<"$result"
! grep -Fq 'PebbleBeach' <<<"$result"
backup="$(sed -n 's/^Map backups: //p' <<<"$result")"
cmp "$backup/AugustaFrontNine.umap" unreal/Content/Maps/AugustaFrontNine.umap
cmp "$backup/AugustaBackNineSmooth.umap" unreal/Content/Maps/AugustaBackNineSmooth.umap
raking="$(bash scripts/update-augusta-lighting.sh --front --raking)"
grep -Fq 'AugustaFrontNine build=0 look=raking' <<<"$raking"
! grep -Fq 'AugustaBackNine' <<<"$raking"
if bash scripts/update-augusta-lighting.sh --front --raking --afternoon; then exit 1; fi
if FAIL_MAP=/Game/Maps/AugustaFrontNine bash scripts/update-augusta-lighting.sh --front >failed.log 2>&1; then exit 1; fi
grep -q 'LogPython: Error: fixture' failed.log
! grep -q '^Ready:' failed.log
echo 'Lighting updater backups and save confirmation passed'
