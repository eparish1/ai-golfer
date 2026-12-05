# AI Golfer — Unreal Engine development

The active visual benchmark targets Unreal Engine 5.7 on macOS. The previous Godot prototype remains available on the m0-walkable-terrain branch. Our geospatial data generation is engine-independent.

Install Unreal 5.7, Xcode and Python, then run `bash scripts/setup-hole12.sh` for a fresh course or `bash scripts/setup-hole12.sh --upgrade` for an existing map. Launch with `bash scripts/setup-hole12.sh --play`. See the [setup and recovery guide](docs/UNREAL.md). GitHub Actions are manual-only.

For the separate original-1-meter LiDAR and turf benchmark, see [LiDAR benchmark](docs/lidar-benchmark.md) (`bash scripts/setup-hole12.sh --lidar`).

---

## Previous Godot prototype notes

# AI Golfer

A Mac-first 3D golf game with real-world, data-driven courses. The long-term goal is to combine engaging golf gameplay with physically realistic shots and optional launch-monitor integration.

## Current status

M0 and M1: synthetic terrain, real Augusta-area 5 m and 2.5 m elevation grids, tiled collision and walking have passed headless tests. M2 mapped surfaces and scenery are under development; visual Mac acceptance remains outstanding.

## First objective

Build a walkable 3D recreation of a real golf course using LiDAR terrain, with Augusta National as the initial target subject to data availability and rights. Establish the 12th hole as the visual benchmark before extending detail across the full course.

The first release focuses on terrain, first-person exploration, realistic golf-course surfaces, vegetation, water and lighting. Golf physics and launch monitors come later.

## Run locally

Install [Godot 4.5.1 stable](https://godotengine.org/download/archive/4.5.1-stable/) (standard edition, not .NET). Open `game/project.godot` in Godot and press F5, or run:

```sh
./scripts/run-game.sh
```

Set `GODOT_BIN` if Godot is not in `/Applications/Godot.app/Contents/MacOS/Godot` or on your PATH. See [development guide](docs/DEVELOPMENT.md) for controls and tests.

## Launch Augusta locally

After installing Godot and the Python dependencies (`python3 -m pip install -r course-tools/requirements.txt`, preferably in a virtual environment), run `bash scripts/run-augusta.sh`. It reuses downloaded terrain and map data where available. The scenery download remains dependent on external OSM services.

## Import a course

See [course import instructions](docs/COURSE_IMPORT.md) for USGS discovery, DEM export and launching the game with an imported terrain. Real Augusta data has not yet been acquired or verified.

## Development

See the [project plan](docs/PROJECT_PLAN.md) for architecture, milestones, acceptance criteria, data provenance and the immediate backlog.

Proposed stack: Godot 4, Terrain3D and Python geospatial tooling; target native Apple Silicon execution. These choices will be validated during the bootstrap milestone.

This is an independent project, not affiliated with or endorsed by Augusta National Golf Club or any golf equipment or software vendor.
