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
