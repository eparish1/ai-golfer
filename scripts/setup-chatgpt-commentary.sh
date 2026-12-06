#!/usr/bin/env bash
# Optional personal-use integration; the SDK and any needed Node are repo-local.
set -euo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$root"
runtime="$root/data/commentary-runtime"
pinned=0a36fefeb913055c8c7a1a29b63d82b96b2e841a
node_version=v24.23.0
node_home="$runtime/node"
action="${1:-status}"
case "$action" in
  install|login|status|disconnect|usage) ;;
  *) echo "Usage: bash scripts/setup-chatgpt-commentary.sh install|login|status|disconnect|usage" >&2; exit 2;;
esac
if [[ "$(uname -s)" != Darwin ]]; then
  echo "ChatGPT account commentary uses the macOS Keychain." >&2; exit 1
fi
if [[ "$action" == usage ]]; then
  exec /usr/bin/open https://chatgpt.com/settings/usage
fi
node_supported() {
  "$1" -e 'const [a,b]=process.versions.node.split(".").map(Number); if(a<22||(a===22&&b<12)) process.exit(1)' >/dev/null 2>&1
}
install_node() (
  # Only "install" may fetch Node. Use an isolated directory and publish
  # after verification so login cannot see a partially extracted runtime.
  umask 077
  mkdir -p "$runtime"
  lock="$runtime/node-install.lock"
  if ! mkdir "$lock" 2>/dev/null; then
    echo "Node setup appears to be in progress. Run install again when it finishes." >&2
    exit 1
  fi
  trap 'rm -rf -- "$lock"' EXIT
  if [[ -x "$node_home/bin/node" && -x "$node_home/bin/npm" ]] &&
     node_supported "$node_home/bin/node"; then exit 0; fi
  case "$(uname -m)" in
    arm64) arch=arm64; digest=fceeebf57c1f4f18aa6aa92114e60e3a55fa8a31210fffac52a2886b24a957c6;;
    x86_64) arch=x64; digest=fea7684ed898b204119a840a8283e7062eb61c5a185c1965996d2ebfc36ef666;;
    *) echo "Unsupported Mac architecture for automatic Node setup." >&2; exit 1;;
  esac
  archive="$lock/node.tar.gz"
  url="https://nodejs.org/dist/$node_version/node-$node_version-darwin-$arch.tar.gz"
  echo "Downloading project-local Node $node_version ($arch) from nodejs.org."
  curl --proto '=https' --proto-redir '=https' --fail --silent --show-error --location \
    --max-time 180 "$url" -o "$archive"
  got="$(shasum -a 256 "$archive")"
  if [[ "${got%% *}" != "$digest" ]]; then
    echo "Node download checksum did not match. Nothing was installed." >&2
    exit 1
  fi
  mkdir "$lock/unpacked"
  tar -xzf "$archive" -C "$lock/unpacked" --strip-components 1
  if ! node_supported "$lock/unpacked/bin/node" || [[ ! -x "$lock/unpacked/bin/npm" ]]; then
    echo "The downloaded Node could not run on this Mac." >&2
    exit 1
  fi
  if [[ -e "$node_home" || -L "$node_home" ]]; then
    backup="$(mktemp -d "$runtime/node-backup.XXXXXX")"
    mv "$node_home" "$backup/node"
  fi
  mv "$lock/unpacked" "$node_home"
)
if [[ "$action" == install ]]; then
  xcrun --find swiftc >/dev/null || { echo "Xcode’s Swift compiler is required." >&2; exit 1; }
fi
if [[ -x "$node_home/bin/node" ]] && node_supported "$node_home/bin/node" &&
   [[ "$action" != install || -x "$node_home/bin/npm" ]]; then
  export PATH="$node_home/bin:$PATH"
elif command -v node >/dev/null && node_supported node &&
     [[ "$action" != install ]] ; then
  : # An existing supported Node is enough for login/status.
elif [[ "$action" == install ]]; then
  if ! command -v node >/dev/null || ! node_supported node || ! command -v npm >/dev/null; then
    install_node
    export PATH="$node_home/bin:$PATH"
  fi
else
  echo "Node 22.12+ was not found. Run: bash scripts/setup-chatgpt-commentary.sh install" >&2
  exit 1
fi
if [[ "$action" == install ]]; then
  umask 077
  mkdir -p "$runtime"
  if [[ ! -f "$runtime/sign-in-devkit/packages/local/dist/index.js" ]]; then
    temp="$(mktemp -d "$runtime/install.XXXXXX")"
    trap 'rm -rf "$temp"' EXIT
    git clone --quiet https://github.com/openai/sign-in-with-chatgpt-devkit.git "$temp/sdk"
    git -C "$temp/sdk" checkout --quiet --detach "$pinned"
    (
      cd "$temp/sdk"
      npm ci --ignore-scripts --workspace @siwc/local --include-workspace-root --no-audit --no-fund
      npm run build --workspace @siwc/local
    )
    if [[ -e "$runtime/sign-in-devkit" ]]; then
      echo "The existing SDK folder is incomplete. Move it aside and reinstall." >&2; exit 1
    fi
    mv "$temp/sdk" "$runtime/sign-in-devkit"
  fi
  if [[ ! -x "$runtime/golf-chatgpt-keychain" ]]; then
    xcrun swiftc -O "$root/game-tools/golf_chatgpt_keychain.swift" -o "$runtime/golf-chatgpt-keychain"
  fi
  echo "ChatGPT commentary runtime installed. Next: bash scripts/setup-chatgpt-commentary.sh login"
  exit 0
fi
exec env -u NODE_OPTIONS -u OPENAI_API_KEY -u AIGOLFER_OPENAI_API_KEY -u OPENAI_CUSTOM_HEADERS \
  node game-tools/golf_chatgpt.mjs "$action"
