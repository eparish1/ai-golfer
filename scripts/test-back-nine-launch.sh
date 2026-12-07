#!/usr/bin/env bash
# Test the actual launcher without needing Unreal, Xcode, or course assets.
set -euo pipefail
cd "$(dirname "$0")/.."
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
export UE_ROOT="$tmp/Engine folder"
export UNREAL_SKIP_BUILD=1
export PYTHON_BIN="$tmp/no-python"
unset AIGOLFER_QUALITY_PROFILE AIGOLFER_SHOW_FRAME_STATS
editor="$UE_ROOT/Engine/Binaries/Mac/UnrealEditor.app/Contents/MacOS/UnrealEditor"
mkdir -p "$(dirname "$editor")" "$UE_ROOT/Engine/Build/BatchFiles/Mac" "$tmp/project/unreal/Content/Maps"
cp -R scripts game-tools "$tmp/project/"
touch "$tmp/project/unreal/Content/Maps/AugustaBackNineSmooth.umap"
cat > "$editor" <<'STUB'
#!/usr/bin/env bash
[[ -z "${AIGOLFER_OPENAI_API_KEY+x}" ]] || exit 70
printf '%s\n' "$@"
if [[ -n "${AIGOLFER_NARRATOR_PATH:-}" ]]; then
  printf 'Narrator path: %s\nNarrator voice: %s\nNarrator defer: %s\n'     "$AIGOLFER_NARRATOR_PATH" "$AIGOLFER_NARRATOR_VOICE" "${AIGOLFER_NARRATOR_DEFER:-0}"
fi
STUB
chmod +x "$editor"
cat > "$UE_ROOT/Engine/Build/BatchFiles/Mac/Build.sh" <<'STUB'
exit 42
STUB
cd "$tmp/project"
launch() { bash scripts/setup-back-nine.sh --smooth "$@"; }
check() { grep -Fq -- "$2" <<<"$1"; }

air="$(launch --play -- -Hole=16)"
check "$air" /Game/Maps/AugustaBackNineSmooth
check "$air" -Hole=16
check "$air" -ResX=1280
check "$air" 'r.ScreenPercentage 75'
check "$air" 't.MaxFPS 30'
if check "$air" 'stat unit'; then echo 'Default play should hide stats' >&2; exit 1; fi

lite="$(launch --play --profile air-lite --stats)"
check "$lite" -ResX=960
check "$lite" 'r.ScreenPercentage 70'
check "$lite" 'sg.ShadowQuality 0'
check "$lite" 'stat fps,stat unit'
standard="$(launch --play --profile standard --stats)"
check "$standard" -ResX=1600
check "$standard" '-ExecCmds=stat fps,stat unit'
season="$(launch --play --season)"
check "$season" -Season
if launch --season; then exit 1; fi
if check "$standard" 'grass.Enable'; then echo 'Standard profile changed graphics' >&2; exit 1; fi
custom="$(launch --play --profile standard -- '-ExecCmds=stat gpu')"
check "$custom" '-ExecCmds=stat gpu'
if launch --play -- '-EXECcmds=stat gpu'; then exit 1; fi
if launch --stats; then exit 1; fi
if launch --play --profile typo; then exit 1; fi
if bash scripts/setup-back-nine.sh --play; then exit 1; fi
touch "$tmp/project/unreal/Content/Maps/AugustaFrontNine.umap"
front="$(bash scripts/setup-front-nine.sh --play -- -Hole=6)"
check "$front" /Game/Maps/AugustaFrontNine
check "$front" -Hole=6
check "$front" -ResX=1280
if check "$front" -GolfCommentaryAI || check "$front" -NoGolfCommentaryAudio; then exit 1; fi
if bash scripts/setup-front-nine.sh --play -- -Season; then exit 1; fi
if bash scripts/setup-front-nine.sh; then exit 1; fi
# Pretend an enhanced voice is installed, then remove it. The play entry
# point must keep captions and never select an unintended system voice.
fake="$tmp/project/Fake narrator"
cat > "$fake" <<'STUB'
#!/usr/bin/env bash
[[ "${1:-}" == select && "${TEST_VOICE_AVAILABLE:-1}" == 1 ]] || exit 1
printf '%s\n' 'test.en-US.male.premium'
STUB
chmod +x "$fake"
export TEST_NARRATOR_BIN="$fake"
cat > scripts/golf-voice.sh <<'STUB'
#!/usr/bin/env bash
[[ "${1:-}" == binary ]] || exit 1
printf '%s\n' "$TEST_NARRATOR_BIN"
STUB
voice="$(bash scripts/setup-front-nine.sh --play -- --commentary-voice)"
check "$voice" -GolfCommentaryVoice
if check "$voice" "Narrator path:"; then exit 1; fi
silent="$(TEST_VOICE_AVAILABLE=0 bash scripts/setup-front-nine.sh --play -- --commentary=chatgpt --commentary-system-voice 2>&1)"
check "$silent" "fresh lines will be captions"
if check "$silent" "Narrator path:"; then exit 1; fi
nosound="$(bash scripts/setup-front-nine.sh --play -- --commentary=chatgpt --commentary-system-voice -nosound)"
if check "$nosound" "Narrator path:"; then exit 1; fi
captions="$(bash scripts/setup-front-nine.sh --play -- --commentary=chatgpt --commentary-voice --commentary-captions-only)"
check "$captions" -NoGolfCommentaryAudio
if check "$captions" "Narrator path:"; then exit 1; fi
quiet="$(bash scripts/setup-front-nine.sh --play -- --commentary=off --commentary-voice)"
check "$quiet" -NoGolfCommentary
if check "$quiet" -GolfCommentaryVoice || check "$quiet" "Narrator path:"; then exit 1; fi
api="$(AIGOLFER_OPENAI_API_KEY=mock-key bash scripts/setup-front-nine.sh --play -- --commentary=ai --commentary-voice --commentary-system-voice)"
check "$api" 'at most 6 API calls'
check "$api" -GolfCommentaryAI
check "$api" -GolfCommentaryVoice
check "$api" "Narrator voice: test.en-US.male.premium"
default_speech="$(bash scripts/setup-front-nine.sh --play -- --commentary=chatgpt)"
check "$default_speech" "Fresh commentary speech: macOS."
check "$default_speech" "Narrator defer: 0"
if bash scripts/setup-front-nine.sh --play -- --commentary=invalid; then exit 1; fi
plan="$(AIGOLFER_COMMENTARY_CALLS=0 AIGOLFER_OPENAI_API_KEY=mock-key bash scripts/setup-front-nine.sh --play -- --commentary=chatgpt)"
check "$plan" 'ChatGPT plan commentary budget is zero'
check "$plan" -GolfCommentaryAI
mkdir -p unreal/Saved/GolfLiveVoice/venv/bin
printf data > unreal/Saved/GolfLiveVoice/kokoro-v1.0.int8.onnx
printf data > unreal/Saved/GolfLiveVoice/voices-v1.0.bin
cat > unreal/Saved/GolfLiveVoice/venv/bin/python <<'STUB'
#!/usr/bin/env bash
printf '%s\n' "$@"
STUB
chmod +x unreal/Saved/GolfLiveVoice/venv/bin/python
neural="$(bash scripts/setup-front-nine.sh --play -- --commentary=chatgpt)"
check "$neural" --voice-assets
check "$neural" "Kokoro with macOS fallback"
system="$(bash scripts/setup-front-nine.sh --play -- --commentary=chatgpt --commentary-system-voice)"
check "$system" 'Fresh commentary speech: macOS.'
if check "$system" --voice-assets; then exit 1; fi
check "$neural" "chatgpt"
neural_muted="$(bash scripts/setup-front-nine.sh --play -- --commentary=chatgpt --commentary-captions-only)"
if check "$neural_muted" --voice-assets; then exit 1; fi
full="$(bash scripts/setup-front-nine.sh --play -- --commentary=chatgpt --commentary-every-line)"
check "$full" --density
check "$full" all
check "$full" 180
! grep -Fxq -- --commentary-every-line <<<"$full"
echo 'Back-nine launch profiles, diagnostics, and argument handling passed'
