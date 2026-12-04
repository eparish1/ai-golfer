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

Schema v1 stores a row-major elevation grid (north to south), relative elevation, CRS WKT, projected origin and vertical datum. In Godot +X is east, +Y up and +Z south. The grid is centered horizontally and local height subtracts a reference elevation. Samples represent pixel centers. Rendering and collision share triangles; interpolated heights use the same diagonal. The runtime intentionally limits grids to 300,000 vertices and uses one mesh, so crop or increase spacing for a large area. Future tile streaming and Terrain3D integration will remove this prototype limitation.

Imported terrain is plain green and contains no inferred course features. No claim of actual Augusta geometry is made until products are acquired and inspected.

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
