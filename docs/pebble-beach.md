# Pebble Beach preview

Separate prototype for the Links at Pebble Beach, California. Start with No. 7, the downhill coastal par 3.

```bash
bash scripts/play-pebble-beach.sh --hole 7 --player "Your Name"
```

Omit `--hole` for an 18-hole round that starts from No. 1 and transitions
from the front to the back nine with one scorecard. `--prepare-only` builds
course files without starting Unreal. Open the project with the same Unreal 5.7
and Python setup as Augusta (including Shapely 2.1+). First build can download
data and bake maps. Saved Pebble maps and Augusta maps are not overwritten.

## Sources and limitations

- [USGS 3DEP](https://www.usgs.gov/3d-elevation-program/about-3dep-products-services) is sampled at 2 m in NAD83 / UTM 10N. Export resolution is not a guarantee of source data resolution. Original land heights are retained before interpolation.
- [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), ODbL: 18 mapped hole ways, surface polygons, and the coast. The prep script records the request URLs and SHA-256 source fingerprints in each manifest. The OSM inputs may also be supplied locally with `--osm-json FILE`.
- Real-world hole order and par are checked against the [course scorecard](https://www.pebblebeach.com/content/uploads/PebbleBeach-Scorecard.pdf). Tees and green centers come from playable mapped cells; not an official tournament tee/pin setup.
- Offshore bottoms and sea level are visual approximations, not surveyed bathymetry, tides, or an ocean simulation. No Pebble-specific landmarks, cypress art, season events, or commentary yet.
- Native Unreal/macOS play and frame time still require verification.

### Refresh the visuals on an installed course

With Unreal closed, run:

```bash
UNREAL_SKIP_BUILD=1 bash scripts/update-pebble-visuals.sh
```

Use `--front` or `--back` to update only one nine. The updater uses the prepared
data you already have, backs up the installed maps, and replaces only the
generated landscape material and adds versioned coastal tree groups. Terrain,
the water mesh, ball lies and yardages are unchanged. A new map install includes
this pass automatically. Pillow and NumPy are reused or installed into a
project-local graphics environment when needed.

Tree species and exact individual placements are illustrative, not surveyed.
The baker places denser groves in mapped woodland, and more widely spaced
cypress shapes on dry rough away from greens, tees, fairways, bunkers and ocean
edges. Three instanced meshes share the existing CC0 Poly Haven bark and
needle textures. Turf blends are a separate visual mask; they do not soften the
gameplay boundaries. This pass does not add landscape grass instances.

### Same-budget turf polish for both courses

After pulling the preview branch, quit Unreal and run:

```bash
UNREAL_SKIP_BUILD=0 bash scripts/update-course-turf.sh
UNREAL_SKIP_BUILD=1 bash scripts/play-golf.sh --player Eric
```

The updater targets installed Augusta and Pebble maps and backs them up first.
Use `--augusta` or `--pebble` to restrict it to one course. Pebble-only updates
can skip the build; Augusta uses an editor-only texture substitution helper.
Augusta gets softer display-only turf edges and hole-specific mowing at the
original albedo resolution. Pebble puts its mowing pattern into the existing
visual weight texture and removes the corresponding live pattern math. Neither
path changes terrain, lies, tree counts, render settings, or adds shader texture
samples relative to the previous visual version. Actual Mac frame times should
still be checked in-game with `--stats`. To revert, quit Unreal and restore the
corresponding `.umap` from the backups printed by the updater.
