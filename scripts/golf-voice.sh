#!/usr/bin/env bash
# Build a tiny local AVFoundation helper for the opt-in commentary voice.
set -euo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
if [[ "$(uname -s)" != Darwin ]]; then
  echo "Golf announcer voice requires macOS; captions remain available." >&2
  exit 1
fi
src="$root/game-tools/golf_narrator.swift"
cache="$root/unreal/Saved/GolfNarrator"
target="$(uname -m)-apple-macos13.0"
bin="$cache/narrator-$target"
if [[ ! -x "$bin" || "$src" -nt "$bin" ]]; then
  mkdir -p "$cache"
  stage="$(mktemp "$cache/narrator.XXXXXXXX")"
  trap 'rm -f -- "$stage"' EXIT
  xcrun swiftc -O -target "$target" "$src" -o "$stage"
  mv -f -- "$stage" "$bin"
fi

case "${1:-status}" in
  binary) printf '%s\n' "$bin";;
  status) "$bin" select;;
  demo)
    AIGOLFER_NARRATOR_VOICE="$("$bin" select)" || exit 1
    export AIGOLFER_NARRATOR_VOICE
    exec "$bin" speak "A delicate putt down the slope. It takes one last turn, and drops.";;
  *) echo "Usage: bash scripts/golf-voice.sh [status|demo]" >&2; exit 2;;
esac
