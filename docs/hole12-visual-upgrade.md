# Hole 12 visual upgrade, phase 1

This workflow is opt-in and operates on the existing non-partitioned map. No landscape regeneration or native build is needed if the editor module already works. Close all game/editor processes before running it. The source assets are CC0 from [Poly Haven](https://polyhaven.com/); the downloaded source and prepared GLBs stay under ignored data/ directories.

## Textured trees

Selected models: [Pine Tree 01](https://polyhaven.com/a/pine_tree_01) and [Tree Small 02](https://polyhaven.com/a/tree_small_02). These are approximations to Augusta's vegetation, not site-specific scans. Start with 1K textures on M1; 2K can be evaluated later. Blender joins the meshes, reduces geometry to a target of 24k triangles, and exports material-bearing GLB. Unreal rejects meshes above 30k triangles and generates three LODs when needed (100%, 45%, 15%). Inspect silhouette, alpha-masked foliage, materials and LOD transitions before treating the assets as production-ready.

From the repo root, using Python 3.10+ and Blender installed in Applications:

```bash
python course-tools/fetch_tree_models.py
/Applications/Blender.app/Contents/MacOS/Blender -b --python-exit-code 1 --python course-tools/prepare_tree_models.py
mkdir -p failed_maps
cp unreal/Content/Maps/Hole12.umap "failed_maps/Hole12-before-realistic-trees-$(date +%Y%m%d-%H%M%S).umap"
UNREAL_SKIP_BUILD=1 bash scripts/run-unreal-hole12.sh editor -nosound -ExecutePythonScript="$PWD/unreal/Content/Python/upgrade_hole12_trees.py"
```

Expected completion: AI Golfer: realistic tree upgrade saved /Game/Maps/Hole12. The upgrade imports and saves new meshes first, replaces only preview pine and broadleaf actors, and leaves existing planting, terrain and lighting alone. If an exception occurs, close without saving and restore your backup if necessary. Existing non-preview tree actors are not overwritten. Asset folders are versioned; do not reuse realistic_v1 for different source geometry.

## Physical daylight (separate experiment)

After inspecting trees in the existing lighting, back up again. Fixed EV100 exposure avoids relying on auto exposure to adapt to a large sunlight change. Start with 45,000 lux, EV100 13 (f/8, ISO 100, 1/128 s), skylight intensity 0.5 and no fog. These are calibration starting values, not measured site conditions. Adjust EV upward for a brighter scene that needs to be darkened, or downward for a dark scene. Run with AIGOLFER_SKYLIGHT_INTENSITY=0 to isolate sunlight if needed.

```bash
cp unreal/Content/Maps/Hole12.umap "failed_maps/Hole12-before-daylight-$(date +%Y%m%d-%H%M%S).umap"
UNREAL_SKIP_BUILD=1 bash scripts/run-unreal-hole12.sh editor -nosound -ExecutePythonScript="$PWD/unreal/Content/Python/calibrate_hole12_daylight.py"
```

Expected completion: AI Golfer: daylight saved. Close the editor after success.

## Repeatable comparison

```bash
UNREAL_SKIP_BUILD=1 bash scripts/run-unreal-hole12.sh play -ResX=1920 -ResY=1080 -nosound \
  -ExecCmds="t.MaxFPS 60,sg.GlobalIlluminationQuality 2,sg.ReflectionQuality 3,sg.ShadowQuality 3,sg.TextureQuality 3,sg.AntiAliasingQuality 3,sg.EffectsQuality 3,sg.PostProcessQuality 3,sg.ViewDistanceQuality 3,sg.FoliageQuality 3,sg.ShadingQuality 3,r.AntiAliasingMethod 2,r.ScreenPercentage 100,r.MaxAnisotropy 16,stat fps,stat unit"
```

V cycles the existing reference cameras; F12 captures a screenshot (under unreal/Saved/Screenshots or the platform screenshot directory); R returns to the tee. Compare the same camera positions and record GPU frame time before/after each upgrade. Disable overlays before capturing clean reference images. Avoid switching Lumen, resolution or exposure between vegetation A/B tests.

## Remaining work

Verify actual GLB downloads and import, foliage alpha and texture colors in Unreal; select authentic flowering azalea assets; add variation to trees; validate daylight, and then improve grass, creek and shoreline. No automatic CI or engine validation was run for this phase.
