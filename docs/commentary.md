# On-course commentary

- **Local** (default): original, offline calls, selected by observed game events.
- **Voice** (optional): reads the caption with the configured macOS system
  voice using `/usr/bin/say`. Text is the default. Adds no cloud speech cost,
  and doesn't use or imitate a named broadcaster's voice. Voice can overlap
  with other game sounds. `-nosound` also suppresses speech.
- **AI** (optional): a local Python broker requests short rewrites for selected
  highlights. Ordinary outcomes are local. Start with an API project key
  supplied via the environment as `AIGOLFER_OPENAI_API_KEY`; do not add a key
  to the repo, put one on the command line, or paste one in a chat. The broker
  strips the key before starting Unreal and binds to loopback with a random
  per-launch token. This is a local-development integration; a distributed
  game should use a service-side broker and never ship keys.

## Low-cost settings

`AIGOLFER_COMMENTARY_CALLS` defaults to **6** per launch and accepts **0–12**.
There is a hard 45-second gap between attempts and at most one request in
flight. Every upstream attempt counts, even if it fails. Nothing is sent
during normal offline play. The game sends only the hole number and event
type (for example, No. 12 and water): no player names, scorecard, microphone,
images, account identifiers, or chat history. The broker adds a fixed style
instruction and uses the [Responses API](https://developers.openai.com/api/reference/resources/responses/methods/create)
with `store: false`, no tools, and a 48-output-token cap. The default is
[GPT-6 Luna](https://developers.openai.com/api/docs/models/gpt-6-luna) with
reasoning off.

Unavailable, malformed, slow, or over-budget responses fall back to local
captions. Nothing retries. Responses completed after a new stroke or tee
load are discarded to avoid calling the last shot during the next one.
Generated phrases may still be less accurate than local calls, so the score
and result on the HUD remain authoritative.

## Local checks

```bash
python3 -m unittest discover -s game-tools
bash scripts/test-golf-physics.sh
bash scripts/test-back-nine-launch.sh
```

The broker tests exercise the loopback protocol with a fake API and confirm
the game subprocess never receives the key. They make no billable calls.
For a native smoke test, play a deliberate water shot, a long putt, and a
birdie with default settings. Check the same with voice and with AI at
`AIGOLFER_COMMENTARY_CALLS=1`. After the allowed call, the other highlights
should still have local captions.
