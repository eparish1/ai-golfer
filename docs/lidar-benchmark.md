# LiDAR terrain and turf benchmark

The existing Hole12 map and terrain export are retained. This benchmark acquires original USGS standard project-based 1-meter DEM tiles from the National Map catalog, requires complete coverage of the same 700 m crop and avoids combining survey projects. USGS describes this collection as LiDAR-derived bare-earth elevations in meters referenced to NAVD88: https://data.usgs.gov/datacatalog/data/USGS:77ae0551-c61e-4979-aedd-d797abdcde0e . This is not a creek bathymetry survey. Original tile availability for the exact course has not been verified from the development environment.

## Run on the existing installation

Close Unreal. From the repository root:

```bash
git pull
bash scripts/setup-hole12.sh --lidar --prepare-only
```

The preparation stage queries the exact crop derived from the cached OSM hole endpoints, downloads only bounded official project tiles, validates their projected metric resolution and complete finite coverage, caches the files with hashes and records the chosen project, source URLs and datum in data/hole12-lidar/provenance.json. A failed acquisition is an explicit error; there is no fallback to the previous coarse terrain. Candidate products are listed in data/hole12-lidar/lidar-candidates.json after catalog retrieval. The optional --project argument restricts selection to a catalog project; --refresh-dem rechecks the catalog. Existing verified DEM data are reused by default.

Build and play the benchmark:

```bash
bash scripts/setup-hole12.sh --lidar
bash scripts/setup-hole12.sh --play --lidar
```

Return to the original:

```bash
bash scripts/setup-hole12.sh --play
```

The separate map is /Game/Maps/Hole12_Lidar. Its native Landscape uses 1009 x 1009 samples over 699 m (about 0.69 m vertex spacing, interpolated from actual 1 m DEM). This is not submeter source data. Mapped surfaces, tee, cameras, tree elevations, water levels and bridge geometry are recomputed in the new coordinate frame. Existing baseline pine/broadleaf mesh variants are reused, not regenerated or reimported. The same diagnostic lighting preset is used; ambient sound is omitted. The bridge is included if the baseline has its local verified configuration. Existing artist edits and shrub placements are not cloned. The source OSM geometry is reused rather than refreshed.

The V7 benchmark terrain material retains white bunker sand, adds finer 45 cm photographic texture tiling on short turf, smoother putting-green normals, mowing stripes aligned to the mapped playing direction and class-specific roughness. Versioned grass meshes use 80/100 triangles per rough/fairway tuft with initial densities of 18/24 instances per square meter and culling within 14/10 m. These are performance-conscious visual starting points, not measured turf density or validated Mac frame rates. No physical lighting upgrade or creek carving is included.

The original map file is checked by SHA-256 before and after the operation. Generated terrain material and turf mesh revisions are separate; existing tree, water and bridge materials may be shared between maps. Neither map is silently overwritten. If a failed benchmark leaves a partial .umap, inspect and archive that benchmark map explicitly before retrying. Preparation can be repeated using cached data. The editor writes a success marker only after saving the new map and its assets. Logs are under data/setup.

## Evaluate

Use V to compare fixed tee, green and elevated reference views. Use stat fps and stat unit to compare performance at identical render settings. If necessary use --play --lidar --quality low. The new source may not represent a significant improvement if the existing dynamic USGS service already used high-resolution LiDAR. Check the recorded original source project and actual visual results before adopting the benchmark. Local regression tests: python -m unittest discover -s course-tools -p test_lidar_benchmark.py. Live catalog access and Unreal execution remain unvalidated.

## Solid polygon tree A/B experiment

After generating Hole12_Lidar successfully, close Unreal and run:

```bash
bash scripts/setup-hole12.sh --lidar --polygon-trees
bash scripts/setup-hole12.sh --play --polygon-trees
```

This creates Hole12_Lidar_Polygon using the existing LiDAR export and the same generated turf geometry and settings, without downloading or rebuilding terrain. The two existing map files are checked for changes. The new opaque tree meshes have faceted irregular crowns and tapered trunks; no alpha foliage cards or external assets are used. These are stylized proxies rather than photorealistic trees. Compare the fixed V views at identical quality. Unreal import, rendered appearance and frame rate remain to be validated locally.

## Textured turf experiment

After successfully creating Hole12_Lidar, close Unreal and run:

```bash
bash scripts/setup-hole12.sh --lidar --textured-turf
bash scripts/setup-hole12.sh --play --textured-turf
```

The independent Hole12_Lidar_Turf map reuses the validated export and existing LiDAR tree meshes. No new DEM download is needed. The prior baseline and LiDAR map hashes are checked. All grass meshes and materials are versioned separately. Grass patches use stratified blade positions and a generated 64 x 256 longitudinal vein texture (not a photograph); the existing CC0 photographic terrain textures remain. Rough, fairway and fringe have nominal blade heights of 55, 13 and 22 mm and 160, 160 and 140 triangles per patch. The green remains a texture-only surface. Collar masks blend intermediate grass density and ground roughness into the surrounding turf. Native grass cull windows are 8–14 m, 4.5–9 m and 5.5–10 m respectively. Blade heights are intended to diminish with per-instance fade before culling. These are initial rendering settings, not measurements of real turf or validated frame rates. Check close-up blade appearance, fade behavior and performance on the Mac before adoption.

Run the asset regression locally with `python -m unittest discover -s course-tools -p test_textured_turf.py`.

## Flowering azalea experiment

With the original LiDAR map generated, close Unreal and run:

```bash
bash scripts/setup-hole12.sh --lidar --flowers
bash scripts/setup-hole12.sh --play --flowers
```

Hole12_Lidar_Flowers reuses the LiDAR terrain, tree meshes and textured turf experiment, and populates the existing reference-guided shrub positions behind the green with pink, white and magenta azaleas. The positions are artistic approximations, not surveyed plants. Original meshes use modeled five-lobed flowers, folded leaves, tapered branches and clustered blooms, with an opaque two-sided foliage material and automatic LODs. No third-party flower textures or scans are used. The baseline and original LiDAR maps are protected; the flowering map and flower assets have separate names. No additional DEM download or terrain rebuild is required. The setup refuses to report success if there are no shrub placements or a required flower asset is missing.

Run `python -m unittest discover -s course-tools -p test_azalea_meshes.py` for offline mesh/manifest checks. Unreal rendering and LOD appearance still require local verification.
