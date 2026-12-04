# Development guide

## Bootstrap

Install Godot 4.5.1 stable (standard, not .NET) from https://godotengine.org/download/archive/4.5.1-stable/. On macOS, use the universal or arm64 build and place Godot.app in Applications. The executable can also be selected through GODOT_BIN.

From the repository root:

```sh
./scripts/run-game.sh
./scripts/test-game.sh
```

For an editor session use `./scripts/run-game.sh --editor`. If the Forward+ renderer is unavailable, try `./scripts/run-game.sh --rendering-method gl_compatibility`. This is a troubleshooting fallback, not the final rendering target.

## Controls

- WASD: movement; mouse: look; Shift: sprint / faster flight.
- F: toggle collision-free flight; Space / Ctrl: ascend / descend. Returning to walk snaps above the terrain or resets if off the map.
- R: reset position; Esc: release mouse; left click: recapture.

## Prototype

The 256 m × 256 m deterministic synthetic fixture has 2 m grid spacing. Its elevation is analytical; the same triangulation backs rendering and static collision. Procedural vertex colors suggest fairway, rough, green and bunker but are not actual course data or physical surface tags. Simple markers, directional sunlight and procedural sky make it possible to orient yourself. This is intentionally not a recreation of Augusta.

No plugin is required for this baseline. Terrain3D is a separate integration spike; compare heightmap import, collision, visual fidelity, native Mac compatibility and performance before replacing the fixture. No external imagery or art assets are used.

## Acceptance and remaining work

Headless CI checks that the scene loads, terrain has collision, the player settles on it, walks, flies, returns to ground and resets. It does not verify rendering, shadows, actual keyboard/mouse handling, Apple Silicon execution or GPU frame time. Run interactively on the target Mac and record renderer/backend, OS, frame times and screenshots before marking M0 complete.

Next: validate Terrain3D and build the geospatial import pipeline with a small known-elevation fixture. Then acquire and verify lawful Augusta terrain sources. Golf gameplay remains deferred.

## CI policy during rapid development

All GitHub Actions workflows are manual-only to conserve the project's Actions allowance. Do not trigger them for routine commits. Run `python -m unittest discover -s course-tools -p 'test_*.py'` and `./scripts/test-game.sh` locally when possible; batch integration verification at meaningful checkpoints. Test data downloads separately from runtime changes, and reuse existing course assets. Workflow dispatch from GitHub's UI requires the workflow to exist on the default branch; until the initial PR is merged, prefer local testing.
