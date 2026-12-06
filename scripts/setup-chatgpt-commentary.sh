#!/usr/bin/env bash
# Optional personal-use integration. Install only the pinned official local SDK.
set -euo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$root"
runtime="$root/data/commentary-runtime"
pinned=0a36fefeb913055c8c7a1a29b63d82b96b2e841a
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
if ! command -v node >/dev/null || ! node -e 'const [a,b]=process.versions.node.split(".").map(Number); if(a<22||(a===22&&b<12)) process.exit(1)'; then
  echo "Install Node.js 22.12 or newer for optional ChatGPT sign-in." >&2; exit 1
fi
if [[ "$action" == install ]]; then
  command -v npm >/dev/null && xcrun --find swiftc >/dev/null || { echo "npm and Xcode’s Swift compiler are required." >&2; exit 1; }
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
