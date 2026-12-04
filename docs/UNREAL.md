# Unreal Engine visual benchmark

The primary development direction is Unreal Engine 5.7 (selected baseline, not a claim of the latest release). The Godot prototype is retained on m0-walkable-terrain; the Python geospatial pipeline and local cache are reusable. No GitHub Actions should run automatically.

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

## First landscape import (manual)

A saved Unreal map and binary asset pack do not exist yet. Use a new non-World-Partition **Empty Level**, not the default Open World map. Remove any existing PlayerStart.

1. Enter Landscape mode, Import from File. Choose data/unreal/hole12/height.png. Keep Flip Y disabled initially.
2. Select 63 quads per section, 2x2 sections per component and 4x4 components for the default 505 grid (8x8 for 1009).
3. Use the three exact scale values in data/unreal/hole12/landscape.json; set rotation to zero. Do not arbitrarily scale terrain vertically. Leave Z location zero.
4. Import. Select the imported Landscape actor in the Outliner.
5. Open the Output Log Python console, or use Tools > Execute Python Script, and run unreal/Content/Python/setup_hole12.py. The helper validates horizontal extents, places the tee PlayerStart and adds outdoor lighting if absent. It does not save automatically.
6. Save the level, e.g. Content/Maps/Hole12.umap, set it as the editor/game startup map in Project Settings, and Play using the default PlayerStart. WASD, mouse, Shift.
7. Verify orientation against the map: X east, Y south. The tee should face the mapped green. If the map is flipped, fix the height and weightmap import consistently before placing assets.

See official Landscape import instructions: https://dev.epicgames.com/documentation/en-us/unreal-engine/importing-and-exporting-landscape-heightmaps-in-unreal-engine.

## Assets and rendering

The exporter writes 16-bit grayscale height.png, 8-bit layer_*.png files (one exclusive mask per surface type), a placement manifest with scales, and trees.json in centered Unreal centimeters. The initial 505 x 505 grid resamples the cached data; UNREAL_LANDSCAPE_SIZE=1009 selects 1009 x 1009. Resampling cannot restore missing elevation detail. The original grid's pixel-center endpoints are preserved. Height decoding is (encoded-32768)*ZScale/128 centimeters.

Next create a Landscape material with named weight-blended layers corresponding to the masks, import each weightmap, and use licensed PBR turf/sand/forest floor assets. Place trees with native foliage or PCG using trees.json; model heights and procedural locations are estimates. Water plugin is enabled but Rae's Creek geometry/material is not built. PCG and Water are enabled for development, not yet configured. Lumen software GI/reflections and TSR are initial renderer settings; virtual shadow maps are disabled initially for Mac compatibility. Do not assume Nanite/Windows feature parity or a target frame rate.

## Validation and milestone

Run offline Python tests locally: python -m unittest discover -s course-tools -p 'test_*.py'. No cloud CI. The Unreal C++ project, import helper and actual editor rendering have not been tested in the current environment.

Acceptance: geographically correct, walkable Hole 12, recognizable landscape materials, trees, creek and bridges, then visual screenshots and measured frame times on the target Mac. Full-course rendering and gameplay are deferred.
