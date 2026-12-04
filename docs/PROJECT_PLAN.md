# ai-golfer

A Mac-first 3D golf video game and, eventually, a launch-monitor-independent golf simulator. The first goal is an explorable, visually convincing real-world golf course, not a swing simulator.

## Project principles

- Real-world scale and data-driven course reconstruction; avoid hand-building an entire course.
- Prioritize a playable vertical slice, then improve fidelity and expand coverage.
- Native Apple Silicon execution; no Windows dependency for the core game.
- Keep course generation, game rendering, shot physics and future device integration separate.
- Make development reproducible and testable; use original or appropriately licensed assets.
- No launch-monitor hardware, commercial subscription, cloud service or generative AI runtime required for the first release.

## Initial technical choices (proposed)

| Area | Choice |
|---|---|
| Engine | Godot 4, pinned stable version; Forward+ renderer, test native Metal on macOS |
| Terrain | Terrain3D GDExtension, pinned compatible release; validate arm64 support first |
| Game code | Typed GDScript; C++ GDExtension only where profiling or numerical requirements justify it |
| Course tooling | Python, NumPy, Rasterio/GDAL, PyProj; PDAL or equivalent for point-cloud processing |
| Assets | glTF/GLB, engine-native terrain assets and textures; track source and license |
| Testing | Python unit tests, Godot headless smoke tests, interactive Mac acceptance tests |

Keep these choices revisable after the first rendering and terrain-import spike. Avoid custom rendering or terrain engines unless off-the-shelf options fail measurable requirements.

## Roadmap

### M0 — Bootstrap

- [ ] Create Godot project, basic scene and reproducible Mac setup.
- [ ] Pin engine/plugin and Python tool versions; add setup instructions and scripts.
- [ ] Configure CI for course tools and headless engine checks; avoid requiring large private or licensed datasets in CI.
- [ ] Establish a synthetic terrain fixture so development is independent of real-world data availability.

**Exit:** clean checkout can launch a small 3D scene on Apple Silicon; smoke tests run.

### M1 — Walkable real-world terrain

- [ ] Identify lawful public elevation and imagery sources for Augusta National, including coverage, acquisition date, resolution and vertical datum.
- [ ] Build a deterministic acquisition/preprocessing pipeline with source manifests and checksums.
- [ ] Convert georeferenced ground elevation into tiled local-meter terrain and collision geometry.
- [ ] Implement first-person WASD/mouse movement, sprint, gravity, collision and free-flight inspection mode.
- [ ] Add spawn points and a minimal debugging HUD (position, elevation, frame time).
- [ ] Import full course extent at usable resolution; allow inspection of all holes.

**Exit:** walk continuously over real terrain without falling through it; compare known control-point distances and elevations to source data. If Augusta data access fails, prove the pipeline on a lawful alternative course or synthetic fixture and document the gap.

### M2 — Visually recognizable golf course

- [ ] Derive/edit tee, fairway, rough, green, bunker, water and path polygons from licensed imagery and course data.
- [ ] Generate surface masks and material blending, with distinct grass and sand appearance.
- [ ] Render water with stable shoreline geometry and reflections; place vegetation using classified LiDAR or imagery where available.
- [ ] Implement reusable tree/grass instancing, distance culling and LOD.
- [ ] Add a simple sky, directional sunlight, shadows and ambient audio.
- [ ] Develop hole 12 (Golden Bell) as the first visual vertical slice, including recognizable terrain, water, bunkers and vegetation; use original/licensed landmark assets.

**Exit:** walk from tee to green on hole 12 and visually recognize course geometry. Entire course is traversable with basic surface coverage; detailed art need not yet extend to every hole.

### M3 — Full-course environment and optimization

- [ ] Extend the M2 pipeline to all 18 holes; refine Amen Corner first (11–13).
- [ ] Add course navigation, hole selection, flyovers and adjustable quality settings.
- [ ] Improve vegetation, grass detail, materials, lighting and landmarks.
- [ ] Profile CPU/GPU frame time, draw calls, memory and load time on the target Mac.
- [ ] Export a local arm64 macOS .app and document how to launch it.

**Exit:** full walkable course, no major terrain seams/collision defects. Target 60 FPS at 2560×1440 on M5 Max-class hardware at an agreed quality preset; record measured median and 95th-percentile frame time, and adjust based on actual profiling. This is a target, not a demonstrated benchmark.

### M4 — First playable golf hole

- [ ] Introduce game state, ball placement, club selection, aim and a simple mouse/controller swing.
- [ ] Implement deterministic 3D ball flight with gravity, aerodynamic drag, Magnus lift, wind and spin decay; validate using reference trajectories and numerical convergence.
- [ ] Add collision, bounce and roll with surface-dependent properties, then putting on reconstructed green slopes.
- [ ] Add shot camera, tracer, distance-to-pin, strokes, penalties and hole completion.
- [ ] Use a unified launch-state representation (SI units, documented axis and spin conventions) for all shot sources.

**Exit:** complete a hole from tee to cup using game controls; repeatable physics tests pass.

### M5 — Golf game

- [ ] Full 18-hole rounds, scorecards, tee/pin selection, weather and difficulty settings.
- [ ] Improve swing feedback, club/lie behavior, shot shaping, putting UI and camera presentation.
- [ ] Save settings and rounds; add practice range and basic shot statistics.
- [ ] Expand courses via the same import pipeline rather than course-specific game code.

**Exit:** standalone single-player golf game with repeatable full-round gameplay.

### M6+ — Simulator and advanced game features (deferred)

- [ ] Shot analytics, dispersion, gapping, strokes gained and historical sessions.
- [ ] Hardware-independent shot input interface and recorded shot replay.
- [ ] Evaluate authorized launch-monitor SDKs, documented open network protocols and native Mac adapters; confirm device compatibility, licensing and subscriptions before promising support.
- [ ] Career progression, AI opponents, tournaments, course editor and multiplayer only after the core golf loop is solid.

## Scope of first release

The first release is M0–M3: a walkable Augusta-inspired/accurate-to-available-data environment, with the 12th hole as the detailed benchmark and the whole course terrain available. It excludes golf shots, avatars with swing animation, multiplayer, career mode, launch monitors and commercial-grade photorealism. M4 is the first actual golf gameplay milestone. Work should advance in small independently reviewable increments.

## Proposed repository layout

```text
ai-golfer/
  README.md
  game/                  # Godot project, scenes, scripts, shaders
    player/
    world/
    terrain/
    environment/
    ui/
    golf/                 # later
  course-tools/           # acquisition, CRS, raster/point cloud processing
  courses/                # small manifests and synthetic fixtures
  physics/                # independent numerical model, later
  tests/
  scripts/
  docs/
    PROJECT_PLAN.md
  .github/workflows/
```

Generated rasters, point clouds, large textures and imported Godot caches should not be committed to ordinary Git. Use ignored local build directories and reproducible fetch/build commands; use Git LFS or external asset storage only when appropriate and licensed.

## Course data contract

Course tooling emits a versioned package, independent of the game engine, containing:

- Manifest: schema version, course ID, geographic bounds, CRS, vertical datum, local origin, axis mapping, units, acquisition provenance, checksums, licenses and build parameters.
- Terrain tiles: elevation samples or meshes, spacing, extents, nodata mask, deterministic tile alignment and LOD metadata.
- Surface classifications and editable vector polygons.
- Vegetation instances (species/category if known, position, height, scale), water features and optional landmark asset references.
- Hole definitions: tee positions, green polygons, pin candidates, par, routing and hazard metadata.

Use a projected local metric coordinate system, explicit vertical datum and a stable transform into Godot's Y-up coordinates. Maintain consistency between rendered and collision terrain. Keep source observations separate from inferred geometry. Fine mesh spacing does not imply fine measurement accuracy: preserve data quality metadata and validate green contours before using them for precision putting.

## Quality, verification and performance

- Course tests: coordinate transform round trips, units, tile seams, nodata handling, surface classification alignment, reproducible builds.
- Runtime tests: scene loading, movement and collision, camera transitions, tile streaming and surface queries.
- Physics tests (later): vacuum trajectory, drag/lift symmetry, wind and spin sign conventions, time-step convergence, energy loss at impact, putting on flat and inclined surfaces.
- Visual acceptance: repeatable screenshots from fixed tee/green viewpoints; compare terrain and landmarks to lawful references.
- Performance: collect frame-time distributions and memory on real Mac hardware; don't claim 60 FPS from headless CI.
- Each milestone should include runnable instructions, known limitations, tests and an acceptance checklist.

## Data and intellectual property

Investigate USGS 3DEP point clouds/DEMs and appropriately licensed aerial imagery before importing. Availability and resolution at Augusta have not been verified in this repository. Record data dates and rights; do not scrape restricted mapping imagery or redistribute third-party assets without permission. Augusta National names, marks and recognizable recreation raise separate rights questions; treat it as a research/personal prototype until reviewed. No endorsement or affiliation is implied. The repo is public: keep unlicensed imagery, private datasets and credentials out of Git.

## Immediate backlog (in order)

1. Bootstrap Godot and a synthetic walkable terrain; prove native Mac execution.
2. Verify terrain plugin compatibility and import a small test heightmap.
3. Investigate Augusta source coverage, rights and quality; create a course manifest.
4. Build deterministic geospatial preprocessing and full-course heightmap/tile export.
5. Integrate real terrain, collision, first-person controller and fly mode.
6. Add surface masks, water and vegetation for hole 12; establish screenshot/performance baselines.

Do not implement golf mechanics or launch-monitor integration during the initial terrain and rendering milestone.
