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
2. Select 63 quads per section, 2x2 sections per component and 4x4 components for the default 505 grid (8x8 for 1009).
3. Use the three exact scale values in data/unreal/hole12/landscape.json; set rotation to zero. Do not arbitrarily scale terrain vertically. Leave Z location zero.
4. Import. Select the imported Landscape actor in the Outliner.
5. Open the Output Log Python console, or use Tools > Execute Python Script, and run unreal/Content/Python/setup_hole12.py. The helper validates horizontal extents, places the tee PlayerStart and adds outdoor lighting if absent. It does not save automatically.
6. Save the level, e.g. Content/Maps/Hole12.umap, set it as the editor/game startup map in Project Settings, and Play using the default PlayerStart. WASD, mouse, Shift.
7. Verify orientation against the map: X east, Y south. The tee should face the mapped green. If the map is flipped, fix the height and weightmap import consistently before placing assets.

See official Landscape import instructions: https://dev.epicgames.com/documentation/en-us/unreal-engine/importing-and-exporting-landscape-heightmaps-in-unreal-engine.

## Assets and rendering

The exporter writes raw little-endian height.r16, 16-bit grayscale height.png, 8-bit layer_*.png files (one exclusive mask per surface type), a placement manifest with scales, and trees.json in centered Unreal centimeters. The initial 505 x 505 grid resamples the cached data; UNREAL_LANDSCAPE_SIZE=1009 selects 1009 x 1009. Resampling cannot restore missing elevation detail. The original grid's pixel-center endpoints are preserved. Height decoding is (encoded-32768)*ZScale/128 centimeters.

The automated scene uses packed surface masks; the native paint weightmaps are still exported for future artist editing. For photographic ground material inputs, run `python course-tools/fetch_materials.py` from the repository root. This is optional; absent textures fall back to generated colors. The first pass downloads CC0 source images from Poly Haven; they are not actual Augusta turf scans. Place trees with native foliage or PCG using trees.json; model heights and procedural locations are estimates. Water plugin is enabled but Rae's Creek geometry/material is not built. PCG and Water are enabled for development, not yet configured. Lumen software GI/reflections and TSR are initial renderer settings; virtual shadow maps are disabled initially for Mac compatibility. Do not assume Nanite/Windows feature parity or a target frame rate.

## Validation and milestone

Run offline Python tests locally: python -m unittest discover -s course-tools -p 'test_*.py'. No cloud CI. The Unreal C++ project, import helper and actual editor rendering have not been tested in the current environment.

Acceptance: geographically correct, walkable Hole 12, recognizable landscape materials, trees, creek and bridges, then visual screenshots and measured frame times on the target Mac. Full-course rendering and gameplay are deferred.
