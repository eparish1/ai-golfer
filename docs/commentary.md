# On-course commentary

- **Local** (standalone practice default and full-course fallback): bottom-center captions and an original, prerecorded
  neural announcer from the first tee. All 51 calls play offline. The
  announcer reads the next shot when you pause at address, calls the result
  once the ball stops, and sometimes sets the scene at the tee. Nothing is
  downloaded, inferred, or sent to an API during play. The audio is rendered
  with [Kokoro v1.0](https://huggingface.co/onnx-community/Kokoro-82M-v1.0-ONNX)
  by blending its two stock US English male voices; no announcer was cloned.
- **Captions only**: add `-- --commentary-captions-only`. Use
  `-- --commentary=off` to turn off both captions and the voice.
- **Spoken generated lines** (optional one-time setup): run
  `bash scripts/setup-golf-live-voice.sh` to install the compact local Kokoro
  runtime. When AI is enabled, the same voice now speaks the fresh lines once
  the model has warmed up. Valid fresh captions appear immediately. For a
  missed or slow neural voice response, the installed macOS narrator reads
  that exact caption. Without either voice the generated line stays silent.
  It never plays a different prerecorded line underneath it. Only the text generation uses ChatGPT;
  the voice makes no network requests. Pass `--commentary-system-voice` to
  use macOS speech without starting the neural voice.
- **AI** (optional): a local Python broker requests short rewrites for selected
  highlights. Ordinary outcomes are local. Start with an API project key
  supplied via the environment as `AIGOLFER_OPENAI_API_KEY`; do not add a key
  to the repo, put one on the command line, or paste one in a chat. The broker
  strips the key before starting Unreal and binds to loopback with a random
  per-launch token. This is a local-development integration; a distributed
  game should use a service-side broker and never ship keys.

## Broadcast variety

The default offline voice alternates grounded reads and result calls based on
the hole and stroke, including fairway position, the bunker lip, the first
bounce of a chip, and the pace of a lag putt. Captions and prepared recordings
use the same line. Try No. 12's tee color, then a chip or a long putt on another
hole: those are distinct beats, not the same introduction with different nouns.

When optional AI commentary is enabled, the broker assigns a different
editorial angle to each cue, from setting a scene to calling a consequence.
Measured distance and the actual result come first. Course notes offer
possibilities, not live pin or lie data. Water and out-of-bounds distances
are never called as leaves. A couple of previous openings are enough to
steer the next line away from familiar phrasing without sending prior
transcripts. This adds no model calls, speech retries or larger call budgets.

## Pacing

One pre-shot read is allowed after you settle near the ball; it does not
repeat when you change clubs, switch cameras, or cancel your swing. Fairway,
rough, bunker, hazards, and both good and missed putts receive result calls.
The result queue takes priority over the next read, and clips do not play on
top of one another. You can swing before a read or leave a hole without
waiting: the announcer skips unstarted reads and doesn't trail you with old
lines at the next tee.

Selected tee reads reference enduring course features described by the
Masters: [Juniper's elevated tee](https://shop.masters.com/details.aspx?cat=24&pn=MSTRI088),
[Camellia's original place in the routing](https://shop.masters.com/details.aspx?cat=24&pn=MSTRI092),
[Golden Bell and Rae's Creek](https://shop.masters.com/details.aspx?cat=24&pn=MSTRI094),
[Azalea's creek at the green](https://shop.masters.com/details.aspx?cat=24&pn=MSTRI096),
and [Holly's uphill finish](https://shop.masters.com/details.aspx?cat=24&pn=MSTRI101).

## Speak fresh lines with the offline announcer

```bash
# One-time: checks and installs the model, voices, and isolated Python runtime
bash scripts/setup-golf-live-voice.sh
# Enable fresh lines; setup-chatgpt-commentary.sh login is still required once
bash scripts/play-full-course.sh -- --commentary=chatgpt
```

The model and voice pack are about 115 MiB, plus the Python dependencies.
They download only during setup and are checked against pinned hashes.
The game warms up one CPU voice model in the background only when a
remote commentary source is active. Stock clips play only with their own
local captions. Each generated line gets at most one audio fetch. A new
stroke cancels a pending request; only a result whose text was not delivered
can return to the local results queue. It never waits for the announcer. Fresh text does not require the local
Kokoro runtime. `bash scripts/setup-golf-live-voice.sh
status` checks the local voice without launching Unreal.

## Try the optional macOS voice for live lines

```bash
bash scripts/golf-voice.sh demo
```

The narrator prefers an installed Enhanced or Premium English male voice,
and can use a compact English male voice if needed. If no compatible voice
is installed, open **System Settings → Accessibility →
Read & Speak** (called **Spoken Content** in older macOS releases), then
**System Voice → Manage Voices**. Download an Enhanced or Premium male
English (US) voice. You do not have to select it as the system default.
Run the demo again, then start a full course with AI commentary enabled:

```bash
bash scripts/play-full-course.sh -- --commentary=chatgpt --commentary-system-voice
```

## Sign in with ChatGPT instead of an API key

This optional **personal, local macOS** mode uses the official
[Sign in with ChatGPT DevKit](https://github.com/openai/sign-in-with-chatgpt-devkit)
and its noncommercial license. The installer reuses a compatible Node.js
(22.12 or later) and npm when available. Otherwise it verifies and installs
a pinned Node.js build inside the project, with no Homebrew, sudo, or
shell-profile changes. The Xcode Swift compiler is still required. It does not add Electron or the DevKit to the game's
default offline/API-key launch path.

```bash
# One-time setup
bash scripts/setup-chatgpt-commentary.sh install
bash scripts/setup-chatgpt-commentary.sh login
# Later launches, for all 18 holes
bash scripts/play-full-course.sh -- --commentary=chatgpt
```

The browser shows the requested permissions, including optional plan usage.
The SDK stores the account credentials encrypted with a key held in the macOS
Keychain; neither token reaches Unreal or the commentary broker. Use
`bash scripts/setup-chatgpt-commentary.sh status` to check the connection,
`usage` to open the ChatGPT usage page, or `disconnect` to remove the local
connection and request revocation. The sign-in step is separate from play;
starting the game never opens a sign-in prompt.

[Eligible requests use your ChatGPT plan](https://help.openai.com/en/articles/20001542-using-your-chatgpt-plan-in-other-apps-and-sites),
including your app limit. Available credits can be used only according to
your ChatGPT settings. This mode picks an eligible Luna model from the
connected account's catalog; if none is available, consent is missing, or
a plan limit is reached, it uses local commentary. It never silently
switches to metered API-key billing, even if a key is set in your shell.

The [account preview API](https://developers.openai.com/siwc/token-sharing-open-source/preview-limitations)
requires streaming and does not accept `max_output_tokens`. The highlights-only mode retains
the six-attempt default and 45-second cooldown. The game asks for one short sentence,
rejects overlong lines, and cancels the stream when possible. That is a
client-side limit, not a guarantee of how many tokens the service used.

## Fresh lines throughout the round

After signing in, the normal full-course command uses the more talkative
online mode:

```bash
bash scripts/play-full-course.sh
```

This requests fresh writing for first-tee and turn intros, reads, hole color,
and ordinary shot results as well as highlights. Each request includes the
current hole's Augusta name, par and a short course card, plus the game cue
and (when available) strokes taken and approximate distance to the cup.
The broker keeps up to three recent shot outcomes and the last two generated
lines in memory during the session. It uses those to connect related shots
and avoid repeating phrases. It sends a compact prompt, not a chat thread,
and clears the history when the game exits.

Hole names follow the [Masters course map](https://www.masters.com/pdf/ANGC_CourseMap2025.pdf).
Course facts describe the real layout, not the exact location of the ball or
the current pin; the distances come from the game. The
broker allows one request at a time with a short 1.5-second pacing guard.
The default budget is 180 attempts for the round (set
`AIGOLFER_COMMENTARY_CALLS` to 0–220 to override). When the player moves on
or a response is slow, the game uses the appropriate local line instead.
A generic throttle pauses upstream requests briefly, then tries an eligible later cue.
An explicit plan-limit or permission error
uses stock commentary for the rest of the session and logs the reason.
There is no automatic switch to API billing. To play offline, add
`-- --commentary=local`; to use the original highlights-only budget, add
`-- --commentary=chatgpt` without `--commentary-every-line`. Standalone
practice launchers still default to local commentary.

## Low-cost settings

In highlights-only mode, `AIGOLFER_COMMENTARY_CALLS` defaults to **6** per
launch and accepts **0–12**. There is a 45-second gap between attempts in that mode and at most one request in
flight. Every upstream attempt counts, even if it fails. Nothing is sent
during offline play. Online requests use the course card and bounded game
context described above, not player names, scorecards, microphone audio,
images, account identifiers, or ChatGPT conversation history. The broker adds a fixed style
instruction and uses the [Responses API](https://developers.openai.com/api/reference/resources/responses/methods/create)
with `store: false` and no tools. API-key mode has a 384-output-token safety ceiling and uses
[GPT-6 Luna](https://developers.openai.com/api/docs/models/gpt-6-luna) with
reasoning off.

The prompt asks for a few natural sentences. Digits and ordinary punctuation
are accepted or normalized. Only unusually large replies are bounded to
1,200 characters, using complete sentences where possible.

Unavailable, malformed, slow, or over-budget text responses fall back to
the local caption and recording. A valid text response with unavailable
speech stays silent. A tee change clears the old hole.
Generated phrases may still be less accurate than local calls, so the score
and result on the HUD remain authoritative.

## Local checks

```bash
python3 -m unittest discover -s game-tools
node --test game-tools/test_golf_chatgpt.mjs
bash scripts/test-golf-physics.sh
bash scripts/test-back-nine-launch.sh
python3 game-tools/render_announcer.py --check
```

The broker tests exercise the loopback protocol with a fake API and confirm
the game subprocess never receives the key. They make no billable calls.
For a native smoke test, stand by the tee until the upcoming-shot call, aim
again without hearing a duplicate, then hit a fairway drive. Check a missed
putt and a quick tap-in to make sure both result lines are heard in order.
Then check a water shot, a long putt, and a birdie. Check the same with voice and with AI at
`AIGOLFER_COMMENTARY_CALLS=1`. After the allowed call, the other highlights
should still have local calls.

## Rebuilding the offline voice bank

The launcher does not require these tools. To change the spoken script,
install `kokoro-onnx`, `soundfile`, and FFmpeg in a separate rendering
environment. Obtain the Kokoro v1.0 model and voice pack from the
[Kokoro ONNX v1.0 release](https://github.com/thewh1teagle/kokoro-onnx/releases/tag/model-files-v1.0).
Run `python3 game-tools/render_announcer.py --model <kokoro-v1.0.onnx> --voices <voices-v1.0.bin>`.
Verify the resulting assets with `--check`. The repo contains only the
finished audio clips, not the model or voice weights.
