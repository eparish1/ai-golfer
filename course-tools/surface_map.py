"""Build a color surface map from lawful WGS84 GeoJSON Polygon/MultiPolygon features.

Features use properties.surface = rough, fairway, tee, green, bunker, water, path, woodland.
Feature order within a class is irrelevant; later classes in PRIORITY overlay earlier ones.
"""
import argparse
import json
import math
from pathlib import Path

import numpy as np
import rasterio
from rasterio.crs import CRS
from rasterio.features import rasterize
from rasterio.transform import from_bounds
from rasterio.warp import transform_geom

PALETTE = {
    "rough": (73, 104, 42), "woodland": (46, 73, 33),
    "fairway": (100, 144, 59), "tee": (109, 155, 67),
    "green": (124, 169, 70), "bunker": (209, 196, 157),
    "path": (151, 142, 121), "water": (63, 102, 112),
}


def build(course, geojson, output, spacing=1.0):
    data = json.loads(Path(course).read_text())
    features = json.loads(Path(geojson).read_text())
    if data.get("schema_version") != 1 or features.get("type") != "FeatureCollection":
        raise ValueError("Expected schema v1 course and GeoJSON FeatureCollection")
    g = data["georeference"]
    crs = CRS.from_wkt(g["crs_wkt"])
    x, y = g["origin_easting_m"], g["origin_northing_m"]
    w, h = data["width"] * data["spacing_m"], data["depth"] * data["spacing_m"]
    if not math.isfinite(spacing) or spacing <= 0:
        raise ValueError("Invalid surface map spacing")
    cols, rows = math.ceil(w / spacing), math.ceil(h / spacing)
    if min(cols, rows) < 2 or max(cols, rows) > 8192 or cols * rows > 32_000_000:
        raise ValueError("Surface map dimensions outside prototype limits")
    transform = from_bounds(x-w/2, y-h/2, x+w/2, y+h/2, cols, rows)
    classes = list(PALETTE)
    shapes = []
    for feature in features["features"]:
        surface = feature.get("properties", {}).get("surface")
        geometry = feature.get("geometry")
        if surface not in PALETTE or not geometry or geometry.get("type") not in ("Polygon", "MultiPolygon"):
            raise ValueError("Every feature must have a known surface and polygon geometry")
        shapes.append((transform_geom("EPSG:4326", crs, geometry), classes.index(surface)))
    shapes.sort(key=lambda shape: shape[1])
    labels = rasterize(shapes, out_shape=(rows, cols), transform=transform,
                       fill=0, dtype="uint8") if shapes else np.zeros((rows, cols), dtype=np.uint8)
    rgb = np.asarray(list(PALETTE.values()), dtype=np.uint8)[labels]
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    with rasterio.open(output, "w", driver="PNG", width=cols, height=rows,
                       count=3, dtype="uint8") as ds:
        ds.write(rgb.transpose(2, 0, 1))
    return {surface: int((labels == i).sum()) for i, surface in enumerate(classes)}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--course", type=Path, required=True)
    p.add_argument("--features", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--spacing", type=float, default=1.0)
    a = p.parse_args()
    print(json.dumps(build(a.course, a.features, a.output, a.spacing), indent=2))


if __name__ == "__main__":
    main()
