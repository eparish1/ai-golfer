#!/usr/bin/env bash
set -euo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
"$root/scripts/run-game.sh" --headless --import
log="$(mktemp)"
trap 'rm -f "$log"' EXIT
"$root/scripts/run-game.sh" --headless --script res://tests/smoke.gd "$@" 2>&1 | tee "$log"
if grep -Eq 'SCRIPT ERROR|^ERROR:' "$log"; then
  echo "Godot reported errors" >&2
  exit 1
fi
grep -q 'Smoke tests: 0 failure(s)' "$log"
