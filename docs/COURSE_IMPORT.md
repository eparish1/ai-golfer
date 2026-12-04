# Course import: first vertical slice

USGS 3DEP offers LiDAR-derived 1 m bare-earth DEMs:
- https://apps.nationalmap.gov/tnmaccess/
- https://apps.nationalmap.gov/downloader/
- https://www.usgs.gov/3d-elevation-program/about-3dep-products-services

Discover candidate products with the National Map API:
```sh
python3 course-tools/find_usgs.py --bbox WEST SOUTH EAST NORTH > candidates.json
```
Use WGS84 longitude/latitude bounds. Select and download suitable GeoTIFF products after inspecting coverage, acquisition dates, vertical datum/units and source rights; this command does not establish full coverage. Augusta-specific product IDs and coverage remain unverified.

## Export

```sh
python3 -m venv .venv
source .venv/bin/activate
pip install -r course-tools/requirements.txt
python course-tools/export_dem.py data/tile1.tif data/tile2.tif \
  --name "Terrain test" --vertical-datum NAVD88 \
  --spacing 2 --bounds WEST SOUTH EAST NORTH \
  --output data/course.json
./scripts/run-game.sh -- --course "$PWD/data/course.json"
```

Here bounds are in **source projected meters**, not geographic degrees. Replace NAVD88 with the actual verified vertical datum and ensure elevations are in meters. Inputs must share a projected metric CRS and be north-up single-band rasters. The exporter mosaics overlapping tiles, resamples to requested spacing, refuses nodata and writes a source checksum manifest. It does not reproject, convert vertical units or resolve inter-survey offsets; inspect source compatibility before mosaicking.

Schema v1 stores a row-major elevation grid (north to south), relative elevation, CRS WKT, projected origin and vertical datum. In Godot +X is east, +Y up and +Z south. The grid is centered horizontally and local height subtracts a reference elevation. Samples represent pixel centers. Rendering and collision share triangles; interpolated heights use the same diagonal. The runtime now partitions the grid into shared-edge 128-cell tiles with global-neighbor normals and matching collision triangles. The current total limit is 1,200,000 vertices (before shared edge duplication). All tiles are still resident; asynchronous streaming, adaptive LOD and Terrain3D evaluation are future work.

Imported terrain is plain green and contains no inferred course features. The initial 5 m Augusta-area terrain download and collision smoke test passed; full course boundaries and underlying source resolution remain unverified.

## Test

```sh
python -m unittest discover -s course-tools -p 'test_*.py'
python course-tools/make_fixture.py /tmp/ai-golfer-course.json
./scripts/test-game.sh -- --course /tmp/ai-golfer-course.json
```

The end-to-end fixture checks an asymmetric known slope so axis orientation and height are not accidentally reversed.

## Augusta-area coarse build

The USGS dynamic 3DEP elevation service exposes a direct floating-point GeoTIFF export. The prototype requests a 2.6 km square centered near the course, at 5 m output spacing (520 × 520 samples). This is an approximate extent, not a verified course boundary. The multi-resolution service does not establish underlying LiDAR resolution or acquisition date.

```sh
python course-tools/build_augusta.py
./scripts/run-game.sh -- --course "$PWD/data/augusta/course.json"
```

Install the course-tools requirements first. The build checks the raster bounds, CRS, pixel spacing, nodata and elevation range and writes a provenance file with request URL and checksums. Source vertical datum and resolution remain unverified. The separate Augusta terrain build workflow attempts the download, publishes a short-lived generated terrain artifact and runs a Godot collision/spawn smoke test. No imagery or mapped holes are included.

Source: https://elevation.nationalmap.gov/arcgis/rest/services/3DEPElevation/ImageServer

## Higher-resolution build

```sh
python course-tools/build_augusta.py --spacing 2.5 --output-dir data/augusta-2.5m
./scripts/run-game.sh -- --course "$PWD/data/augusta-2.5m/course.json"
```

This requests 1,040 × 1,040 elevation samples over the same nominal 2.6 km extent, four times as many samples as the 5 m prototype. Requested sample spacing is not measured source resolution. The Augusta workflow tests both resolutions, including collision probes at tile boundaries. All tiles currently load at startup, and visual performance remains unmeasured.

## Mapped course surfaces and vegetation

```sh
python course-tools/build_osm_scenery.py --course data/augusta/course.json --output-dir data/augusta
./scripts/run-game.sh -- --course "$PWD/data/augusta/course.json" --surface-map "$PWD/data/augusta/surface.png" --scenery "$PWD/data/augusta/scenery.json"
```

The builder requests OpenStreetMap golf and woodland features over the terrain bounds, retains the source JSON and GeoJSON separately, rasterizes polygons at approximately 1 m, and generates trees from mapped tree nodes and a deterministic woodland-only placement rule. Tree heights and unmapped tree positions are synthetic; tree geometry is a low-poly placeholder with spatially batched MultiMesh rendering and no collision. Water is a surface color only. Closed ways are supported; multipolygon relations and open ways are counted and skipped. Coverage, course identity and feature freshness need inspection. This is not a verified complete course map. Use both surface and scenery flags for attribution in the HUD.

OSM data © OpenStreetMap contributors, ODbL 1.0: https://www.openstreetmap.org/copyright. Preserve attribution and the corresponding source/derived database when distributing OSM-derived assets; review the license before distributing the combined course. The external API is not guaranteed to be available. The optional Augusta scenery workflow builds and validates the package and uploads an artifact if acquisition succeeds. 

## Local development loop and download fallback

Run `bash scripts/run-augusta.sh` after installing course-tool dependencies. The script reuses the existing course package, surface map, scenery and saved OSM extract. Set `AUGUSTA_DATA_DIR` to choose a separate cache, and `AUGUSTA_SPACING=2.5` when first building a higher-resolution cache. The primary Overpass endpoint returned HTTP 502 in the initial scenery integration run; the builder now attempts a single small bounded OSM map API request if Overpass is unavailable. An offline OSM JSON extract is also accepted. Neither alternative has yet been validated against live Augusta feature data.

Visual placeholder materials now add mowing stripes, ground detail and animated water-colored shading. Tree geometry includes layered pine crowns and a synthetic mix of broadleaf trees; species are not measured. Water still follows terrain and is not a separate planar water surface. All workflows are opt-in; use local builds to avoid consuming GitHub Actions minutes.

## Golden Bell visual benchmark (experimental)

```sh
source .venv/bin/activate
bash scripts/run-hole12.sh
```

This uses the cached full Augusta dataset, queries the mapped golf=hole/ref=12 way, requests a 700 m square 1 m sample-spacing DEM, rebuilds the surface/scenery textures from cached OSM data, and launches from the mapped tee looking toward the green. If the hole query is ambiguous, inspect the candidate IDs and explicitly set HOLE12_OSM_WAY_ID. A unique result is only an approximate OSM location; verify visually. The focused scene is separate from the full-course cache. The 1 m request is not proof of native LiDAR resolution.

The material fetcher downloads three 2k sets (albedo, normal, roughness) from Poly Haven, with source and hash manifest. The textures are CC0; the HUD includes API credit. They are initial photographic substitutes, not measured Augusta turf. Forward+ lighting, fog, ambient occlusion, screen-space reflections, mipmapped detail textures and short grass geometry are enabled. The grass patches are static around the starting tee rather than streamed with the player.

Optional: set TREE_MODEL=/absolute/path/to/optimized-tree.glb (or glTF with its referenced textures). A model with up to 30,000 triangles replaces up to 120 nearby trees; remaining trees use existing proxies. Source and optimize an appropriately licensed, textured pine model separately. No high-quality tree asset is bundled or downloaded automatically. Keep a license/provenance record for any third-party model. Use H to toggle HUD, F12 to save a HUD-free rendered PNG to Godot's user data directory (printed in terminal). No cloud CI is triggered for this milestone; visual/macOS validation, accurate water meshes, real vegetation asset pack, and multipolygon support remain outstanding.
