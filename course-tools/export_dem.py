"""Export north-up, projected metric DEMs to AI Golfer course schema v1."""
import argparse
import hashlib
import json
import math
from pathlib import Path

import numpy as np
import rasterio
from rasterio.merge import merge
from rasterio.enums import Resampling

MAX_VERTICES = 1_200_000


def export(inputs, output, *, name, vertical_datum, spacing, bounds=None):
    if not math.isfinite(spacing) or not 0.05 <= spacing <= 100:
        raise ValueError("spacing must be between 0.05 and 100 m")
    from contextlib import ExitStack

    with ExitStack() as stack:
        datasets = [stack.enter_context(rasterio.open(p)) for p in inputs]
        crs = datasets[0].crs
        if crs is None or not crs.is_projected or abs(crs.linear_units_factor[1] - 1) > 1e-9:
            raise ValueError("DEM must use a projected CRS with metre units")
        for ds in datasets:
            t = ds.transform
            if ds.crs != crs or ds.count != 1 or t.a <= 0 or t.e >= 0 or t.b != 0 or t.d != 0:
                raise ValueError("DEM inputs must share CRS and be north-up single-band rasters")
        if bounds is None:
            bounds = (min(d.bounds.left for d in datasets), min(d.bounds.bottom for d in datasets),
                      max(d.bounds.right for d in datasets), max(d.bounds.top for d in datasets))
        west, south, east, north = bounds
        if not all(map(math.isfinite, bounds)) or east <= west or north <= south:
            raise ValueError("invalid projected bounds")
        cols, rows = round((east-west)/spacing), round((north-south)/spacing)
        if min(cols, rows) < 2 or min((cols-1)*spacing, (rows-1)*spacing) < 4 or cols*rows > MAX_VERTICES or max(cols,rows)*spacing > 10000:
            raise ValueError("crop or increase spacing: prototype grid limit is 1,200,000 vertices")
        raster, transform = merge(datasets, bounds=bounds, res=spacing, dtype="float64",
                                  nodata=float("nan"), resampling=Resampling.bilinear)
        data = raster[0]
        if not np.isfinite(data).all():
            raise ValueError("uncovered or nodata pixels; crop to a fully covered area")
        rows, cols = data.shape
        if rows*cols > MAX_VERTICES:
            raise ValueError("grid exceeds vertex limit")
        # Grid vertices lie at pixel centers, rows north to south.
        easting, northing = transform * (cols / 2, rows / 2)
        z0 = float(data[rows//2, cols//2])
        local = np.round(data - z0, 4)
        if np.max(np.abs(local)) > 10000:
            raise ValueError("elevation range outside supported bounds")
        payload = {
            "schema_version": 1, "name": name,
            "width": cols, "depth": rows, "spacing_m": spacing,
            "heights_m": local.ravel().tolist(),
            "georeference": {
                "crs_wkt": crs.to_wkt(), "vertical_datum": vertical_datum,
                "origin_easting_m": easting, "origin_northing_m": northing,
                "origin_elevation_m": z0, "axes": "+X east, +Y up, +Z south",
                "pixel_center_samples": True,
            },
            "sources": [{"filename": Path(p).name, "sha256": sha256(p)} for p in inputs],
        }
        output = Path(output)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(payload, allow_nan=False, separators=(",", ":")) + "\n")
        return payload


def sha256(path):
    with open(path, "rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("inputs", type=Path, nargs="+")
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--name", required=True)
    p.add_argument("--vertical-datum", required=True, help="Verified source vertical datum; elevations must be metres")
    p.add_argument("--spacing", type=float, default=2.0)
    p.add_argument("--bounds", nargs=4, type=float, metavar=("WEST", "SOUTH", "EAST", "NORTH"))
    a = p.parse_args()
    try:
        result = export(a.inputs, a.output, name=a.name, vertical_datum=a.vertical_datum,
                        spacing=a.spacing, bounds=a.bounds)
    except (ValueError, OSError, rasterio.errors.RasterioError) as exc:
        p.error(str(exc))
    print(f"Exported {result['width']} x {result['depth']} samples to {a.output}")


if __name__ == "__main__":
    main()
