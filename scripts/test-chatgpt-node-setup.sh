#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
temp="$(mktemp -d)"
trap 'rm -rf -- "$temp"' EXIT
project="$temp/Golf project"
fixture="$temp/shims"
mkdir -p "$fixture" "$project/scripts" "$project/game-tools"
cp scripts/setup-chatgpt-commentary.sh "$project/scripts/"
export PATH="$fixture:$PATH" TEST_TRACE="$temp/trace"
cat > "$fixture/uname" <<'TEST'
#!/usr/bin/env bash
case "$1" in -s) echo Darwin;; -m) echo arm64;; *) exit 1;; esac
TEST
cat > "$fixture/xcrun" <<'TEST'
#!/usr/bin/env bash
[[ "$*" == '--find swiftc' ]]
TEST
cat > "$fixture/node" <<'TEST'
#!/usr/bin/env bash
[[ "${TEST_SYSTEM_NODE_OK:-0}" == 1 ]] || exit 1
if [[ "$1" != -e ]]; then printf 'system:%s\n' "$*" >> "$TEST_TRACE"; fi
TEST
cat > "$fixture/npm" <<'TEST'
#!/usr/bin/env bash
exit 0
TEST
cat > "$fixture/curl" <<'TEST'
#!/usr/bin/env bash
while [[ $# -gt 0 ]]; do
  case "$1" in
    https://*) printf 'download:%s\n' "$1" >> "$TEST_TRACE";;
    -o) printf 'archive' > "$2"; shift;;
  esac
  shift
done
TEST
cat > "$fixture/shasum" <<'TEST'
#!/usr/bin/env bash
if [[ "${TEST_BAD_CHECKSUM:-0}" == 1 ]]; then
  echo 'badhash  file'
else
  echo 'fceeebf57c1f4f18aa6aa92114e60e3a55fa8a31210fffac52a2886b24a957c6  file'
fi
TEST
cat > "$fixture/tar" <<'TEST'
#!/usr/bin/env bash
while [[ $# -gt 0 ]]; do
  if [[ "$1" == -C ]]; then
    dir="$2"
    mkdir -p "$dir/bin"
    cat > "$dir/bin/node" <<'NODE'
#!/usr/bin/env bash
if [[ "$1" != -e ]]; then printf 'local:%s\n' "$*" >> "$TEST_TRACE"; fi
NODE
    cp "$dir/bin/node" "$dir/bin/npm"
    chmod +x "$dir/bin/"*
    exit 0
  fi
  shift
done
exit 1
TEST
chmod +x "$fixture/"*
runtime="$project/data/commentary-runtime"
mkdir -p "$runtime/sign-in-devkit/packages/local/dist"
touch "$runtime/sign-in-devkit/packages/local/dist/index.js" "$runtime/golf-chatgpt-keychain"
chmod +x "$runtime/golf-chatgpt-keychain"
cd "$project"
if bash scripts/setup-chatgpt-commentary.sh login 2>"$temp/missing"; then exit 1; fi
grep -q 'setup-chatgpt-commentary.sh install' "$temp/missing"
[[ ! -e "$TEST_TRACE" ]]
if TEST_BAD_CHECKSUM=1 bash scripts/setup-chatgpt-commentary.sh install 2>"$temp/bad"; then exit 1; fi
grep -q 'checksum did not match' "$temp/bad"
[[ ! -e "$runtime/node" && ! -e "$runtime/node-install.lock" ]]
: > "$TEST_TRACE"
bash scripts/setup-chatgpt-commentary.sh install
test -x "$runtime/node/bin/node"
bash scripts/setup-chatgpt-commentary.sh install
bash scripts/setup-chatgpt-commentary.sh login
bash scripts/setup-chatgpt-commentary.sh status
[[ "$(grep -c '^download:' "$TEST_TRACE")" == 1 ]]
grep -qx 'download:https://nodejs.org/dist/v24.23.0/node-v24.23.0-darwin-arm64.tar.gz' "$TEST_TRACE"
grep -qx 'local:game-tools/golf_chatgpt.mjs login' "$TEST_TRACE"
grep -qx 'local:game-tools/golf_chatgpt.mjs status' "$TEST_TRACE"
mv "$runtime/node" "$temp/old-node"
TEST_SYSTEM_NODE_OK=1 bash scripts/setup-chatgpt-commentary.sh install
TEST_SYSTEM_NODE_OK=1 bash scripts/setup-chatgpt-commentary.sh login
[[ ! -e "$runtime/node" && "$(grep -c '^download:' "$TEST_TRACE")" == 1 ]]
grep -qx 'system:game-tools/golf_chatgpt.mjs login' "$TEST_TRACE"
echo 'Node bootstrap, checksum rejection, cache reuse, and compatible system Node passed'
