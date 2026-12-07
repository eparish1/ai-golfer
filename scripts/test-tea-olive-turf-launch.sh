#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
mkdir -p "$tmp"/{scripts,unreal/Content/Maps,course-tools}
cp scripts/update-tea-olive-turf.sh "$tmp/scripts/"
cp course-tools/requirements-turf.txt "$tmp/course-tools/"
cd "$tmp"
export TEST_ROOT="$tmp"
printf 'original map' >unreal/Content/Maps/AugustaFrontNine.umap
touch course-tools/build_tea_olive_turf.py
cat >scripts/python-ready <<'STUB'
#!/usr/bin/env bash
set -eu
[[ "$1" == -I ]]
if [[ "$2" == -c ]]; then exit 0; fi
[[ "$2" == course-tools/build_tea_olive_turf.py ]]
echo "Bake fixture"
STUB
cat >scripts/python-base <<'STUB'
#!/usr/bin/env bash
set -eu
[[ "$1" == -I ]]
if [[ "$2" == -c ]]; then exit 1; fi
[[ "$2" == -m && "$3" == venv ]]
echo 'venv' >> "$TEST_ROOT/install.log"
mkdir -p "$4/bin"
cp "$TEST_ROOT/scripts/python-local" "$4/bin/python"
STUB
cat >scripts/python-local <<'STUB'
#!/usr/bin/env bash
set -eu
[[ "$1" == -I ]]
if [[ "$2" == -c ]]; then
  [[ "$3" == 'import sys' || -f "$TEST_ROOT/installed" ]]
elif [[ "$2" == -m ]]; then
  [[ "$3" == pip && "$4" == install && "$5" == --requirement && "$6" == */requirements-turf.txt ]]
  echo 'pip' >> "$TEST_ROOT/install.log"
  [[ "${FAIL_PIP:-0}" == 0 ]]
  touch "$TEST_ROOT/installed"
else
  [[ "$2" == course-tools/build_tea_olive_turf.py && -f "$TEST_ROOT/installed" ]]
  echo "Bake fixture"
fi
STUB
chmod +x scripts/python-*
cat >scripts/run-unreal-hole12.sh <<'STUB'
#!/usr/bin/env bash
set -eu
echo launched >> "$TEST_ROOT/editor-runs"
if [[ "${NO_SAVE:-0}" == 1 ]]; then exit 0; fi
printf '%s %s\n' "$AIGOLFER_MAP_TARGET" "$AIGOLFER_TEA_OLIVE_MODE" >"$AIGOLFER_SETUP_MARKER"
STUB
preview="$(PYTHON_BIN="$tmp/scripts/python-ready" bash scripts/update-tea-olive-turf.sh --preview)"
grep -q 'Bake fixture' <<<"$preview"
grep -q 'Ready: Tea Olive turf preview' <<<"$preview"
backup="$(sed -n 's/^Map backup: //p' <<<"$preview")"
cmp "$backup" unreal/Content/Maps/AugustaFrontNine.umap
[[ ! -f install.log ]]
if FAIL_PIP=1 PYTHON_BIN="$tmp/scripts/python-base" bash scripts/update-tea-olive-turf.sh --preview; then exit 1; fi
[[ "$(wc -l < editor-runs | tr -d ' ')" == 1 ]]
auto="$(PYTHON_BIN="$tmp/scripts/python-base" bash scripts/update-tea-olive-turf.sh --preview)"
grep -q 'Installing Pillow and NumPy' <<<"$auto"
grep -q 'Ready: Tea Olive turf preview' <<<"$auto"
[[ "$(cat install.log)" == $'venv\npip\npip' ]]
again="$(PYTHON_BIN="$tmp/scripts/python-base" bash scripts/update-tea-olive-turf.sh --preview)"
grep -q 'Ready: Tea Olive turf preview' <<<"$again"
[[ "$(cat install.log)" == $'venv\npip\npip' ]]
baseline="$(PYTHON_BIN="$tmp/no-python" bash scripts/update-tea-olive-turf.sh --baseline)"
grep -q 'Ready: Tea Olive turf baseline' <<<"$baseline"
if NO_SAVE=1 bash scripts/update-tea-olive-turf.sh --baseline >failed.log 2>&1; then exit 1; fi
grep -q 'Editor did not confirm' failed.log
echo 'Turf bootstrap, no-install reuse, backups and save confirmation passed'
