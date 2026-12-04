# Unreal Engine visual benchmark

The primary development direction is Unreal Engine 5.7 (selected baseline, not a claim of the latest release). The Godot prototype is retained on m0-walkable-terrain; the Python geospatial pipeline and local cache are reusable. No GitHub Actions should run automatically.

## Recommended one-command setup

Install UE 5.7, full Xcode and Python 3.10+ (3.12 recommended). Blender is no longer required for the default tree pipeline. Close any running Unreal instances. From the repository root:

```bash
bash scripts/setup-hole12.sh
bash scripts/setup-hole12.sh --play
```

Fresh setup creates/reuses .venv, installs pinned Python dependencies, acquires USGS terrain and mapped OSM data, downloads CC0 ground/stone textures and pinned EZ-Tree leaf/ambientCG bark textures, generates runtime-budget trees with full textured canopies, exports and validates the Landscape, creates the native module, builds the scene with polygon water, bridge, trees, turf, atmosphere and reference cameras, and saves the map. UE and Xcode are not installed automatically. The default realistic asset profile uses a 1009 grid (resampling, not new elevation detail). Use UNREAL_LANDSCAPE_SIZE=505 to match the smaller benchmark or choose the preview profile:

```bash
bash scripts/setup-hole12.sh --profile preview
bash scripts/setup-hole12.sh --play --quality low
```

Preview uses original lightweight trees, a 505 grid, and omits generated grass and synthetic ambient sound by default. Both profiles use the known-working 10-lux sunlight, enabled atmosphere, disabled skylight and fog for fresh maps. --daylight opts into the experimental physical exposure calibration; apply it separately if validating appearance. The default play preset is 1080p with Lumen GI at high and Epic scalability for most other features.

For an existing Hole12 installation:

```bash
bash scripts/setup-hole12.sh --upgrade
# Optional, after validating vegetation, bridge and water:
bash scripts/setup-hole12.sh --upgrade --daylight
```

Upgrade does not regenerate terrain and requires the original data/unreal/hole12/landscape.json, height.r16 and data/hole12/course.json used for the map. It automatically backs up the map to failed_maps, adds missing bridge and water, replaces previous generated preview or decimated trees with canopy_v2 trees in the realistic profile and upgrades the generated ground material to white quartz sand, and retains existing non-preview/custom trees and already installed polygon water. It leaves lighting unchanged unless --daylight is supplied. It does not replace custom water or overwrite an existing bridge. Mixed generated/custom tree groups are retained for manual review. It does not add generated turf/audio to existing maps. To prepare assets only, append --prepare-only (with --upgrade if a map already exists).

The setup checks for required cache files, validates texture and tree hashes, and verifies the canopy textures referenced by the manifest. Subsequent runs reuse the completed tree mesh and texture cache. The older Blender decimation scripts are retained for experimental use but not called by setup. Terrain/source-data cache files are reused rather than automatically refreshed. If a failure occurs, look at the printed stage and log under data/setup. Rerun the same command; already prepared assets and successfully saved upgrades are retained. A failed fresh build may have created a partial .umap. Inspect/archive it explicitly before retrying fresh setup; the script never overwrites an existing map. If a hard interruption leaves data/setup/lock, remove the empty lock directory only after confirming no setup is running. The editor writes a unique success marker after all requested operations; a zero Unreal exit code by itself is not considered success.

Set UE_ROOT or PYTHON_BIN (for creating .venv) if installed in nonstandard locations. Use UNREAL_SKIP_BUILD=1 only when the native module is already current. Download availability, canopy rendering, map coordinates, local shader compilation and appearance still require verification. Azalea assets, actual bathymetry, original high-resolution DEM acquisition and fully calibrated daylight remain separate work; the automated pipeline uses the existing dynamic USGS DEM and visual approximations. No cloud CI is triggered.

Local cache tests: `python -m unittest discover -s course-tools -p test_setup_hole12.py`.

## Tree canopy and white bunker upgrade

The original Poly Haven decimation experiments could destroy leaf coverage and leave bare branches. The default setup now generates a textured tree at runtime geometry budget from the start (no Blender). Two different material slots retain bark and canopy. The canopy uses pinned leaf textures from [EZ-Tree](https://github.com/dgreenheck/ez-tree) (MIT, Daniel Greenheck), CC0 ambientCG bark, and an explicit Unreal masked two-sided foliage material; the downloader validates the upstream Git LFS SHA-256 and size. Licenses are stored under data/vegetation/canopy_v2/textures. These are authored procedural approximations, not photogrammetry, and have not yet been visually validated. No automatic collapse-based LODs are generated; rendering performance and coverage-preserving LODs require further testing. Native artist-authored game-ready trees remain supported by the local vegetation manifest importer; do not redistribute third-party marketplace content without appropriate rights.

The V6 ground material makes bunker albedo near-white, preserves subdued grayscale sand grain and reduces normal-map relief. Existing generated V5 materials are replaced only on the landscape actor, with existing recognizable generated grass type references retained. The old material asset is preserved. Unknown/custom ground and tree assets are not overwritten.

```bash
git pull
UNREAL_SKIP_BUILD=1 bash scripts/setup-hole12.sh --upgrade
bash scripts/setup-hole12.sh --play
```

Run the local geometry tests with `python -m unittest discover -s course-tools -p test_canopy_trees.py`. Unreal import, leaf opacity, bunker appearance and GPU performance still require local validation.

## Mac setup

Install Epic Games Launcher and Unreal Engine 5.7, and the full Xcode version compatible with that engine and your macOS version. Open Xcode once, accept its license and install required components; select its developer directory using xcode-select if needed. Consult https://dev.epicgames.com/documentation/en-us/unreal-engine/macos-development-requirements-for-unreal-engine?application_version=5.7 for the SDK requirements. The native C++ game module needs the compiler. Existing Python venv and dependencies suffice for the exporter.

From the repository root:

```sh
git switch unreal-visual-benchmark
source .venv/bin/activate
bash scripts/prepare-unreal-hole12.sh
open unreal/AIGolfer.uproject
```

The prepare script consumes existing data/hole12/{course.json,surface.png,scenery.json,viewpoint.json}; no external download needed if cached. If absent, use course-tools/build_hole12.py (with --cached-dem-only if USGS unavailable), then course-tools/build_osm_scenery.py --course data/hole12/course.json --output-dir data/hole12 --osm-json data/augusta/osm-source.json. No need to launch Godot or download Poly Haven materials.

Allow Unreal to build the game module if prompted. Alternatively use the engine's Mac Build.sh with target AIGolferEditor Mac Development and -Project=absolute/path/unreal/AIGolfer.uproject. First build/shader compilation can be expensive.

## Command-line generation and play (experimental)

After installing UE 5.7 and Xcode, use the new Mac launcher from the repository root:

```sh
source .venv/bin/activate
bash scripts/run-unreal-hole12.sh generate
bash scripts/run-unreal-hole12.sh play
```

The generate command exports and validates the cached course bundle, builds AIGolferEditor locally, starts Unreal with ExecutePythonScript, creates a non-partitioned map at /Game/Maps/Hole12, optionally imports assets described by data/vegetation/assets.json, and saves the generated map and its assets. It refuses to overwrite an existing Hole12 map. Run this from a fresh editor session; the new-level operation closes the initial level without saving it. If generation fails after creation of the empty map, inspect the editor log and the partial map before manually removing or renaming it. No user assets are deleted automatically.

Use UE_ROOT to override the default installation /Users/Shared/Epic Games/UE_5.7. UNREAL_SKIP_BUILD=1 skips the local compiler invocation if the native modules are already up to date. Use the build mode for a compile-only check, editor mode to edit the project, and play mode to launch the saved map without the editor interface. The generated map is not a packaged standalone distribution.

Controls: WASD and mouse; Shift sprint; F toggle fly; Space/left Ctrl ascend/descend; R reset to tee; F12 capture a screenshot to the project's Saved/Screenshots directory. Unreal's console commands stat fps and stat unit help compare frame rate, game, render and GPU times.

The offline preflight verifies the R16 and PNG heightfields agree, checks landscape scales, packed mask shapes and values, and validates the tee, tree and water payloads. It does not prove a correct Unreal import or shader compilation. The asset importer now checks actual rendered triangle counts and warns about pine assets with fewer than three LODs.

## Automated first scene (experimental)

After updating the branch, rerun the prepare script to generate the new raw heightfield and full-resolution surface map. Rebuild the editor module when prompted. In Unreal, create a new **Empty Level** (not Open World or World Partition), with no existing landscape or PlayerStart. Use Tools > Execute Python Script and select:

```
unreal/Content/Python/build_hole12_scene.py
```

This calls an editor-only C++ bridge to import the native Landscape at the exact scale and centered XY origin. The Python helper creates the geospatial surface material, adds optional locally cached grass color detail, places the mapped tee and outdoor lighting, and optionally places trees. Inspect the result and save the map and generated assets manually; the script does not overwrite existing landscapes, maps or artist-edited materials. Its material uses absolute world XY coordinates, so do not translate or rotate the automated Landscape. The V2 generated material uses full-resolution linear surface masks for separate turf, sand and woodland albedo/normal/roughness maps, optional fairway mowing stripes, and separate path/creek-bed color. It is a texture-mask material, not yet native painted Landscape layers. Exported paint weightmaps remain available for the native Landscape layer workflow below.

For trees, import a properly licensed game-ready static mesh with LODs into Unreal. In the Output Log Python console, set the asset path (replace the example with your actual asset):

```python
import os
os.environ["AIGOLFER_TREE_MESH"] = "/Game/Trees/SM_Pine"
```

Set it before running the scene build, or select the created Landscape and execute `unreal/Content/Python/place_hole12_trees.py` afterward. The C++ module creates a native hierarchical instanced static mesh component with height normalization, deterministic rotation and distance culling. No tree model is bundled; the instances have no collision yet. Tree position and height remain approximate. The optional native Landscape Grass outputs use separate rough and fairway inputs, with no grass on water, woodland, bunkers, paths or greens. Set AIGOLFER_ROUGH_GRASS_TYPE and AIGOLFER_FAIRWAY_GRASS_TYPE to existing LandscapeGrassType asset paths, or AIGOLFER_ROUGH_GRASS_MESH and AIGOLFER_FAIRWAY_GRASS_MESH to imported game-ready static meshes to generate GrassType assets automatically. Initial rough/fairway densities are 450/650 instances per 10 m², with culling at 45/30 m respectively. Use low-poly tuft meshes with appropriate actual dimensions and material PerInstanceFadeAmount. These are starting values, not measured Mac performance. Set environment variables before first material creation; existing generated assets are not overwritten. If the C++ bridge fails to compile or import, use the manual heightmap workflow below.

## First landscape import (manual fallback)

A saved Unreal map and binary asset pack do not exist yet. Use a new non-World-Partition **Empty Level**, not the default Open World map. Remove any existing PlayerStart.

1. Enter Landscape mode, Import from File. Choose data/unreal/hole12/height.png. Keep Flip Y disabled initially.
2. Select 63 quads per section, 2x2 sections per component and 4x4 components for a 505 grid (8x8 for the current default 1009).
3. Use the three exact scale values in data/unreal/hole12/landscape.json; set rotation to zero. Do not arbitrarily scale terrain vertically. Leave Z location zero.
4. Import. Select the imported Landscape actor in the Outliner.
5. Open the Output Log Python console, or use Tools > Execute Python Script, and run unreal/Content/Python/setup_hole12.py. The helper validates horizontal extents, places the tee PlayerStart and adds outdoor lighting if absent. It does not save automatically.
6. Save the level, e.g. Content/Maps/Hole12.umap, set it as the editor/game startup map in Project Settings, and Play using the default PlayerStart. WASD, mouse, Shift.
7. Verify orientation against the map: X east, Y south. The tee should face the mapped green. If the map is flipped, fix the height and weightmap import consistently before placing assets.

See official Landscape import instructions: https://dev.epicgames.com/documentation/en-us/unreal-engine/importing-and-exporting-landscape-heightmaps-in-unreal-engine.

## Assets and rendering

The exporter writes raw little-endian height.r16, 16-bit grayscale height.png, 8-bit layer_*.png files (one exclusive mask per surface type), a placement manifest with scales, and trees.json in centered Unreal centimeters. The current default 1009 x 1009 grid resamples the cached data; UNREAL_LANDSCAPE_SIZE=505 selects a lower-cost grid. Resampling cannot restore missing elevation detail. The original grid's pixel-center endpoints are preserved. Height decoding is (encoded-32768)*ZScale/128 centimeters.

The automated scene uses packed surface masks; the native paint weightmaps are still exported for future artist editing. For photographic ground material inputs, run `python course-tools/fetch_materials.py` from the repository root. This is optional; absent textures fall back to generated colors. The first pass downloads CC0 source images from Poly Haven; they are not actual Augusta turf scans. Place trees with native foliage or PCG using trees.json; model heights and procedural locations are estimates. Mapped water geometry is generated from the classified raster, with a native Single Layer Water material and animated normals. It is not a WaterBody spline simulation. PCG and Water plugins remain available for further development. Lumen software GI/reflections and TSR are initial renderer settings; virtual shadow maps are disabled initially for Mac compatibility. Do not assume Nanite/Windows feature parity or a target frame rate.

## Validation and milestone

Run offline Python tests locally: python -m unittest discover -s course-tools -p 'test_*.py'. No cloud CI. The Unreal C++ project, import helper and actual editor rendering have not been tested in the current environment.

Acceptance: geographically correct, walkable Hole 12, recognizable landscape materials, trees, creek and bridges, then visual screenshots and measured frame times on the target Mac. Full-course rendering and gameplay are deferred.

## Mapped water and improved OSM geometry

```sh
UNREAL_REBUILD_SURFACES=1 bash scripts/prepare-unreal-hole12.sh
```

Rebuilds surfaces from the cached full-course OSM response (no new request), including complete multipolygon relations and inner rings, and exports water.json. Incomplete or ambiguous relations are skipped. The normal scene script places mapped water; on an existing level select the landscape and execute build_hole12_water.py separately. Set AIGOLFER_SKIP_WATER=1 to bypass water or AIGOLFER_WATER_MATERIAL to an artist-provided material asset. The water geometry consists of connected raster cells with constant local height per body. The default level is the 75th percentile of sampled DEM elevations plus 12 cm; this is a visualization heuristic, not surveyed water height. Review each body's visible_center_fraction in landscape.json. The terrain is not carved; buried water or stair-stepped boundaries may require higher-resolution data and artistic correction. To override, save JSON mapping body IDs to local elevations in cm and set UNREAL_WATER_LEVELS to that file when preparing. Verify water shape, height, reflections and material on Mac.

## Vegetation assets

Source candidates (CC0):
- https://polyhaven.com/a/pine_tree_01 — mature pine; original source approximately 17 million triangles, not suitable for direct mass instancing.
- https://polyhaven.com/a/grass_medium_01 — rough grass source.
- https://polyhaven.com/a/grass_bermuda_01 — short turf source.

These are source candidates, not bundled or optimized game meshes. Bake/optimize to a single textured GLB or FBX per role, using authored LODs or separately configured Unreal LODs, and target at most 30,000 triangles for the pine and 256 for each grass tuft. Configure alpha-masked foliage, normals, dimensions, wind, and fade in Unreal. Copy docs/vegetation-assets.example.json to data/vegetation/assets.json, use actual filenames, licenses, sources and SHA-256 hashes (macOS: shasum -a 256 file.glb). Run import_vegetation.py in the editor before creating a fresh scene. The importer configures environment variables for the current editor process, refuses oversized files or meshes and does not overwrite existing content. Save imported assets manually. No assets are downloaded or purchased automatically.

The water actor, shader, asset importer, updated OSM extraction and new tests remain unvalidated in the target Unreal installation. Offline tests can be run with python -m unittest discover -s course-tools -p 'test_*.py'.

## Golden Bell visual art direction

The visual target is the April tournament setting: an unobstructed view from the tee to the narrow green framed by three bunkers, Rae's Creek, a layered flowering garden and tall pine canopy. Reference: https://www.pgatour.com/article/news/latest/2020/04/07/hole-by-hole-the-pros-break-down-the-masters-tournament-augusta-national-player-perspectives and https://www.pgatour.com/article/news/latest/2026/04/02/the-masters-2026-augusta-national-hole-by-hole-look-golf-course. The images are references only, not bundled game textures.

The preparation script now defaults to reference-guided art direction. It exports flowering shrub drifts behind the green in pink, white and magenta; excludes mapped green, tee, sand and water; mixes pine and broadleaf roles; increases estimated procedural pine heights; and removes conflicting procedural trees near shrubs. These are **artistic approximations, not mapped plant species or surveyed positions**. Mapped tree positions and their prior height estimates are retained. Disable this layer using UNREAL_ART_DIRECTION=0.

For a coarse DEM only, optionally test UNREAL_BUNKER_DEPTH=0.35 bash scripts/prepare-unreal-hole12.sh. This adds up to 35 cm of smooth, bounded basin detail inside mapped sand; maximum supported depth is 0.6 m. It is OFF by default because the actual bunker elevation is unknown and adding relief to an already-resolved bunker is undesirable. Original course JSON and GeoTIFF are never altered. The terrain, water and plant elevations are generated from the same modified grid; the manifest records the applied depth.

For the forest and flower garden, choose high-quality game-ready mesh assets rather than geometric proxies. Existing licensed Unreal StaticMesh assets can be supplied directly in data/vegetation/assets.json:
```json
{"schema_version":1,"assets":[{"role":"pine","existing_unreal_mesh":"/Game/YourAssetPack/SM_Pine","source_url":"https://www.fab.com/listings/a2b04e81-5075-479f-a9d2-4940022f330a","license":"REPLACE_WITH_ACTUAL_ACQUIRED_LICENSE"}]}
```
The paths are examples, not preinstalled assets. Source candidates for visual evaluation (not confirmed botanical matches): [Quixel Megaplants Baltic Pine](https://www.fab.com/listings/a2b04e81-5075-479f-a9d2-4940022f330a) (free; procedural asset requires generation of suitable static meshes), [European Black Alder](https://www.fab.com/listings/9de7ce19-5813-42d2-a5f0-5e6447006f72) (free broadleaf visual stand-in, not native species), [Azalea Shrub Pink](https://www.fab.com/listings/1571195c-57cf-4e20-b2d0-8efb29cf7a35) and [Azalea Shrub White](https://www.fab.com/listings/85eb1fc4-b112-4c51-b655-059537f49687) (check actual license, price and mesh budget before acquiring). No purchase, download, or redistribution of Fab assets is automated. Keep licensed third-party content local unless redistribution rights allow it. Use roles pine, broadleaf, azalea_pink, azalea_white, azalea_magenta, rough and fairway. Missing shrub assets are explicitly skipped. Existing tree asset budget is 30,000 LOD0 triangles; shrubs 12,000; grass 256. Set artist-authored LODs and foliage materials. The full local scene must be rebuilt for initial plant placement.

Review the rendered tee view against reference photography: correct creek and three bunker locations, unobstructed green, flowering garden behind it, tall irregular tree silhouettes, natural daylight and subtle water reflections. Hogan Bridge now has a reference-inspired three-arch mesh, with separate turf deck and masonry sections; mapped endpoints still need verification. Do not present the scene as an exact recreation or distribute reference photographs without rights.

## Higher-fidelity terrain, bridge and camera views

For better source geometry, obtain original <=1 m bare-earth DEM GeoTIFF tiles from https://apps.nationalmap.gov/downloader/. Verify their common vertical datum and meter units. Then use a separate output directory so the existing coarse cache remains intact:

```sh
mkdir -p data/hole12-lidar
cp data/hole12/hole-osm.json data/hole12-lidar/
python course-tools/build_hole12.py --output-dir data/hole12-lidar --lidar-dem /path/to/tile1.tif /path/to/tile2.tif --vertical-datum "REPLACE_WITH_VERIFIED_DATUM"
HOLE12_DATA_DIR=data/hole12-lidar UNREAL_REBUILD_SURFACES=1 bash scripts/prepare-unreal-hole12.sh
```

The loader reprojects/mosaics only the requested crop, checks complete coverage and source resolution, and records tile hashes. Original high-resolution data for this exact site has not yet been downloaded or verified. The default Unreal grid now uses 1009 vertices per side (505 is available for performance testing). Rebuilding OSM masks defaults to 0.5 m; this sharpens rasterized mapped edges but does not improve source positional accuracy.

For Hogan Bridge, run `python course-tools/fetch_hogan_bridge.py` to query a uniquely named OSM way. If it is missing or ambiguous, supply a local bridge-config.json with schema_version: 1, source, endpoints_lon_lat (two verified [longitude, latitude] coordinates), and optionally width_cm, rise_cm, foundation_depth_cm. Never guess coordinates. Put the file in the selected Hole 12 data directory or set UNREAL_BRIDGE_CONFIG. Verify the endpoints on a lawful geographic reference. The mesh uses three rounded openings, curved turf deck, parapets, continuous masonry UVs and collision. Shape and dimensions are estimates, not surveyed geometry. Reference: https://www.golfcompendium.com/2019/03/hogan-bridge-augusta-national.html.

Run `python course-tools/fetch_materials.py --stone` to include CC0 Rustic Stone Wall 02 maps (https://polyhaven.com/a/rustic_stone_wall_02). Optional AIGOLFER_BRIDGE_MATERIAL and AIGOLFER_BRIDGE_DECK_MATERIAL asset paths override the generated stone and turf materials. Without textures the material is a plain fallback. Existing generated assets are not overwritten.

Three fixed camera actors (tee eye level, green looking back, elevated tee overview) are generated automatically. Pilot them in the editor for repeatable screenshot comparisons. They are not exact historical camera positions. Terrain import, lighting, bridge collision, shaders and actual screenshots still require Mac validation.

## Hogan Bridge realism pass

The three-arch stone span is documented at https://www.golfcompendium.com/2019/03/hogan-bridge-augusta-national.html. The public OSM way reference is https://www.openstreetmap.org/way/927385548 (indexed at https://mapcarta.com/W927385548). Fetching is opt-in:

```sh
python course-tools/fetch_hogan_bridge.py
python course-tools/fetch_materials.py --stone
bash scripts/prepare-unreal-hole12.sh
```

The first command attempts the named OSM way directly and falls back to a bounded named-way query; it refuses to overwrite an existing bridge configuration or accept a closed polygon. Inspect the endpoints before using them. If no valid bridge data are available, the scene can omit the landmark. No precise bridge dimensions were verified. The three-arch mesh, gently raised walkway and parapet proportions are reference-inspired approximations; the deck and stone render as separate material sections with collision. Masonry uses local stone texture maps when present, and the deck uses local turf maps. Artists can supply AIGOLFER_BRIDGE_MATERIAL and AIGOLFER_BRIDGE_DECK_MATERIAL asset paths. Re-export older bridge files after updating the source. Native compilation and the actual bridge/terrain fit remain to be verified on Mac.

The bridge deck height follows the terrain sampled at the two endpoints, rather than imposing an assumed absolute elevation. Inspect both approaches for steps and check that the arches are not buried by the coarse DEM or water. Preflight checks the mesh indices, material split and upward-facing deck normals. The generated reference cameras, when available, provide repeatable views for scene comparison.

## Add Hogan Bridge to an existing map (no landscape rebuild)

Use the same landscape manifest and R16 file used to create the existing Hole12. The bridge-only exporter reads their quantized elevations, records both hashes, and writes a separate bridge-install.json. It does not modify terrain, water or vegetation files.

```bash
source .venv/bin/activate
if [[ ! -f data/hole12/bridge-config.json ]]; then
  python course-tools/fetch_hogan_bridge.py
fi
python course-tools/fetch_materials.py --stone
python course-tools/export_hogan_bridge.py
mkdir -p failed_maps
cp unreal/Content/Maps/Hole12.umap "failed_maps/Hole12-before-bridge-$(date +%Y%m%d-%H%M%S).umap"
UNREAL_SKIP_BUILD=1 bash scripts/run-unreal-hole12.sh editor -nosound -ExecutePythonScript="$PWD/unreal/Content/Python/install_hogan_bridge.py"
```

Close the game/editor before installation. The installer verifies export hashes, landscape bounds and scale, refuses duplicate bridges, and saves the new actor and materials. Expected completion: AI Golfer: Hogan Bridge installed and saved /Game/Maps/Hole12. If the named OSM way cannot be resolved, obtain verified endpoints rather than guessing. The hashes identify the exported source files, not any terrain edits made afterward inside the editor. Visually verify the position, approach slopes, arch clearance and collision. This workflow has not yet been executed inside Unreal.

## Visual refinement and repeatable daylight

The latest exporter creates mask_detail.png at surface-raster resolution: red is an estimated wet-bank falloff within 2.5 m of mapped water, green is a putting-green collar within 2 m, blue is a bunker-edge transition within 1.5 m. The masks are visual weights only. They do not move actual mapped boundaries, change water geometry, or carve terrain. The V3 landscape material uses these weights for localized color, roughness and fine normal detail, suppresses longer rough grass near collars and bunker edges, and adds restrained large-scale color variation. The collar appearance is an estimate rather than a mapped mowing boundary.

For a reproducible April lighting setup, the preparation script defaults to a clear-sky artistic preset for 2026-04-10 at 14:30 EDT. Change the sun direction with an offset-aware timestamp:

```sh
UNREAL_SOLAR_TIME=2026-04-10T10:30:00-04:00 bash scripts/prepare-unreal-hole12.sh
```

The geometric direction uses course latitude/longitude and an approximate solar-position calculation; it does not include a surveyed grid-convergence correction or historical atmospheric conditions. The default sun intensity is 90,000 lux and the light source angle is 0.535 degrees. These are visual defaults, not measured tournament weather. A fresh scene uses the calculated sun direction; existing authored lights are left untouched.

Regenerate the map for the new material and tagged cameras. In game, V cycles tee eye-level, green looking back, elevated tee overview and normal player view. R returns to the tee and normal view; F12 captures a screenshot. This makes before/after comparisons at consistent positions and lens settings possible. Use a stationary player on land when cycling views. The camera control, material graph and renderer still require native Unreal validation. The offline preflight checks detail mask dimensions, daylight data and camera positions.

## Submeter shorelines, generated turf and environmental sound

The launcher now generates original rough and fairway blade meshes (GLB) and two synthetic looping ambient WAV files as part of generate mode. Existing licensed vegetation manifests or explicit grass mesh/type settings take precedence over generated turf. The generated grass is a close-range supplement to photographic ground textures, not an alternative to authored pine, broadleaf and azalea models. It uses 140 triangles per rough tuft and 180 per fairway tuft, with an initial density of 6/9 tufts per square meter and cull distances of 22/15 m. The material uses vertex colors, two-sided foliage shading and a root-anchored wind displacement of about 1 cm. Actual GLB import, material compilation, fading and performance must be checked in Unreal. AIGOLFER_SKIP_GENERATED_TURF=1 disables this fallback.

A quiet synthesized wind bed and up to nine spatial creek sound sources are placed near mapped water triangles, with distance attenuation. These are not field recordings. Override AIGOLFER_WIND_SOUND or AIGOLFER_CREEK_SOUND with looping native Unreal assets (mono for spatial water); AIGOLFER_SKIP_AMBIENCE=1 bypasses the pass. Authentic field recordings, bird calls and tree animation remain asset-dependent.

Cached features.geojson enables a separate 0.5 m shoreline raster by default; UNREAL_WATER_SPACING=0.25 optionally increases the sampling detail, subject to geometry/memory limits. This resolves mapped polygons more finely, not underlying DEM elevations. Planar strip merging retains the raster footprint and interior holes while reducing triangle count. UNREAL_REFINE_WATER=0 uses the original classified raster. Existing flat water-level override files use the original raster IDs, so setting UNREAL_WATER_LEVELS disables refinement. Regenerate and inspect the IDs when changing the classification raster; unknown override IDs now fail explicitly. Water remains flat per connected body and is not a surveyed hydraulic surface.

Generated texture names and landscape material names incorporate content fingerprints; grass types incorporate mesh paths and density/cull settings. This avoids accidentally using stale generated materials across data and vegetation changes. Old generated content is not automatically deleted.

### Original USGS elevation discovery

Run python course-tools/discover_lidar_dem.py to query the USGS TNM Access API for original 1-meter DEM products intersecting the local Hole 12 footprint. The tool produces data/hole12/lidar-candidates.json with download and metadata URLs; it does not download tiles or infer their vertical datum. Verify coverage, original source resolution and a common vertical datum, then pass downloaded compatible tiles to build_hole12.py --lidar-dem ... --vertical-datum .... Actual local catalog availability was not verified. Preserve the existing cached DEM and rebuild the matching surface geometry after any terrain update.

### Offline verification

Run python -m unittest discover -s course-tools -p 'test_scene_assets.py' for six regressions covering refined polygon rasterization, merged water mesh area and holes, original grass geometry and GLB structure, audio files, and elevation-catalog filtering. These six tests passed against hash-matched copies of the relevant Python modules in a local Linux environment. The full project, Unreal editor module, generated shaders and gameplay remain uncompiled/unvalidated in the target Mac installation.
