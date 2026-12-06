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
if bash scripts/setup-front-nine.sh --play -- -Season; then exit 1; fi
if bash scripts/setup-front-nine.sh; then exit 1; fi
quiet="$(bash scripts/setup-front-nine.sh --play -- --commentary=off)"
check "$quiet" -NoGolfCommentary
api="$(AIGOLFER_OPENAI_API_KEY=mock-key bash scripts/setup-front-nine.sh --play -- --commentary=ai --commentary-voice)"
check "$api" 'at most 6 API calls'
check "$api" -GolfCommentaryAI
check "$api" -GolfCommentaryVoice
if bash scripts/setup-front-nine.sh --play -- --commentary=invalid; then exit 1; fi
plan="$(AIGOLFER_COMMENTARY_CALLS=0 AIGOLFER_OPENAI_API_KEY=mock-key bash scripts/setup-front-nine.sh --play -- --commentary=chatgpt)"
check "$plan" 'ChatGPT plan commentary budget is zero'
check "$plan" -GolfCommentaryAI
echo 'Back-nine launch profiles, diagnostics, and argument handling passed'
