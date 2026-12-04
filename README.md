# AI Golfer

A Mac-first 3D golf game with real-world, data-driven courses. The long-term goal is to combine engaging golf gameplay with physically realistic shots and optional launch-monitor integration.

## Current status

M0 prototype: procedural practice terrain, first-person walking, free flight and a diagnostic HUD. The initial headless smoke tests passed. M1 adds a DEM import pipeline; imported-terrain CI and Mac acceptance are pending.

## First objective

Build a walkable 3D recreation of a real golf course using LiDAR terrain, with Augusta National as the initial target subject to data availability and rights. Establish the 12th hole as the visual benchmark before extending detail across the full course.

The first release focuses on terrain, first-person exploration, realistic golf-course surfaces, vegetation, water and lighting. Golf physics and launch monitors come later.

## Run locally

Install [Godot 4.5.1 stable](https://godotengine.org/download/archive/4.5.1-stable/) (standard edition, not .NET). Open `game/project.godot` in Godot and press F5, or run:

```sh
./scripts/run-game.sh
```

Set `GODOT_BIN` if Godot is not in `/Applications/Godot.app/Contents/MacOS/Godot` or on your PATH. See [development guide](docs/DEVELOPMENT.md) for controls and tests.

## Import a course

See [course import instructions](docs/COURSE_IMPORT.md) for USGS discovery, DEM export and launching the game with an imported terrain. Real Augusta data has not yet been acquired or verified.

## Development

See the [project plan](docs/PROJECT_PLAN.md) for architecture, milestones, acceptance criteria, data provenance and the immediate backlog.

Proposed stack: Godot 4, Terrain3D and Python geospatial tooling; target native Apple Silicon execution. These choices will be validated during the bootstrap milestone.

This is an independent project, not affiliated with or endorsed by Augusta National Golf Club or any golf equipment or software vendor.
