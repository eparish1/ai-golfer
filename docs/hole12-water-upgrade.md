# Hole 12 creek upgrade

The V3 freshwater material provides six animated ripple components, variable roughness and Single Layer Water optics. The optional polygon export uses the original mapped water boundaries, rather than pixel rectangles, and constrained Delaunay triangles that preserve holes. It does not interpolate or invent surveyed shoreline detail.

## Install on an existing Hole12 map

Close Unreal/game first. Preserve the exact manifest and raw heightfield used to create the map; this workflow does not regenerate them.

```bash
source .venv/bin/activate
python -m pip install 'shapely==2.1.2'
python course-tools/export_smooth_water.py
mkdir -p failed_maps
cp unreal/Content/Maps/Hole12.umap "failed_maps/Hole12-before-smooth-water-$(date +%Y%m%d-%H%M%S).umap"
UNREAL_SKIP_BUILD=1 bash scripts/run-unreal-hole12.sh editor -nosound -ExecutePythonScript="$PWD/unreal/Content/Python/install_smooth_water.py"
```

The exporter requires the existing data/hole12/features.geojson. It prints each polygon's area, water elevation, estimated fraction above the underlying landscape, and triangle count. The installer verifies the exported manifest and heightfield hashes, bounds and scale; stages all new actors before deleting old generated water; and preserves trees, bridge, terrain and lighting. It refuses to replace custom water materials. Expected completion: AI Golfer: polygon shoreline water saved. If there is an exception, close without saving and restore the backed-up map as needed.

## Calibrate elevations

The default level remains an estimate (75th percentile of the sampled polygon elevations plus 12 cm). A coarse DEM is not a creek-bed survey. A low exposed fraction indicates likely burial, not a shader problem. The optional --offset-cm argument changes all automatically estimated levels within +/-100 cm; --levels supplies absolute local elevations keyed by the printed polygon IDs. For example, `python course-tools/export_smooth_water.py --offset-cm 10` makes a separate 10 cm higher water export; rerun the installer only after inspecting the report. Higher levels can create floating edges, so do not treat increased exposed fraction alone as success. No riverbed carving is performed.

## Local tests

```bash
python -m unittest discover -s course-tools -p test_smooth_water.py
```

The implementation still requires testing on the actual local source geometry and in Unreal. Inspect banks, creek-bed visibility, reflections and bridge clearance at the fixed reference views. Accurate bathymetry, vegetation along the waterline and lighting calibration remain separate work.
