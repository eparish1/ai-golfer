#!/usr/bin/env bash
set -euo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
if [[ -z "${GODOT_BIN:-}" ]]; then
  if [[ -x /Applications/Godot.app/Contents/MacOS/Godot ]]; then
    GODOT_BIN=/Applications/Godot.app/Contents/MacOS/Godot
  else
    GODOT_BIN="$(command -v godot || command -v godot4 || true)"
  fi
fi
if [[ -z "$GODOT_BIN" ]]; then
  echo "Install Godot 4.5.1 or set GODOT_BIN." >&2
  exit 1
fi
exec "$GODOT_BIN" --path "$root/game" "$@"
