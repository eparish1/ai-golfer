#!/usr/bin/env bash
set -euo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cache="$root/unreal/Saved/GolfLiveVoice"
python="${PYTHON_BIN:-$root/.venv/bin/python}"
if ! command -v "$python" >/dev/null 2>&1; then python=python3; fi
runner="$cache/venv/bin/python"

case "${1:-install}" in
  install)
    "$python" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 11) else "Use Python 3.11 or newer (set PYTHON_BIN).")'
    mkdir -p "$cache"
    if [[ ! -x "$runner" ]]; then "$python" -m venv "$cache/venv"; fi
    "$runner" -m pip install --disable-pip-version-check 'kokoro-onnx==0.5.0'
    base=https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0
    verify() {
      "$runner" -c 'import hashlib,sys; f=open(sys.argv[1],"rb"); sys.exit(hashlib.file_digest(f,"sha256").hexdigest()!=sys.argv[2])' "$1" "$2"
    }
    fetch() {
      if [[ -f "$cache/$1" ]] && verify "$cache/$1" "$2"; then return; fi
      local stage
      stage="$(mktemp "$cache/.voice.XXXXXXXX")"
      if curl --fail --location --silent --show-error --max-time 180 "$base/$1" -o "$stage" &&
         verify "$stage" "$2"; then
        mv -f -- "$stage" "$cache/$1"
      else
        rm -f -- "$stage"
        echo "Download/hash verification failed for $1. No asset was installed." >&2
        return 1
      fi
    }
    fetch kokoro-v1.0.int8.onnx 6e742170d309016e5891a994e1ce1559c702a2ccd0075e67ef7157974f6406cb
    fetch voices-v1.0.bin bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d
    ;;
  status)
    if [[ ! -x "$runner" || ! -s "$cache/kokoro-v1.0.int8.onnx" || ! -s "$cache/voices-v1.0.bin" ]]; then
      echo "Live voice is not installed. Run: bash scripts/setup-golf-live-voice.sh" >&2
      exit 1
    fi
    ;;
  *) echo "Usage: bash scripts/setup-golf-live-voice.sh [install|status]" >&2; exit 2;;
esac
PYTHONPATH="$root/game-tools" "$runner" -c '
from golf_live_voice import load_voice, MIN_BYTES, MAX_BYTES
import sys
clip=load_voice(sys.argv[1])("That putt keeps turning, and it falls.")
if not clip or not MIN_BYTES <= len(clip) <= MAX_BYTES:
    sys.exit("Installed speech model failed its local audio check.")
print("Live neural announcer is ready. No network speech service required.")
' "$cache"
