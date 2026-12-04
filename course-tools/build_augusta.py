"""Build a coarse Augusta-area prototype using the USGS dynamic 3DEP service."""
import argparse
import json
from pathlib import Path
import urllib.parse
import urllib.request

import numpy as np
import rasterio
from rasterio.warp import transform
from export_dem import export, sha256

SERVICE = "https://elevation.nationalmap.gov/arcgis/rest/services/3DEPElevation/ImageServer"
CRS = 26917
CENTER = (-82.022971, 33.501707)
SIDE_M = 2600
SPACING_M = 5


def request_params(spacing=SPACING_M):
    xs, ys = transform("EPSG:4326", f"EPSG:{CRS}", [CENTER[0]], [CENTER[1]])
    x = round(xs[0] / spacing) * spacing
    y = round(ys[0] / spacing) * spacing
    half = SIDE_M / 2
    size = round(SIDE_M / spacing)
    bounds = [x-half, y-half, x+half, y+half]
    return {
        "bbox": ",".join(map(str, bounds)), "bboxSR": CRS, "imageSR": CRS,
        "size": f"{size},{size}", "format": "tiff", "pixelType": "F32",
        "noData": "-9999", "renderingRule": json.dumps({"rasterFunction": "None"}),
        "interpolation": "RSP_BilinearInterpolation", "f": "image",
    }, bounds, size


def download(url, path):
    temp = path.with_suffix(".partial")
    try:
        request = urllib.request.Request(url, headers={"User-Agent": "ai-golfer terrain research/0.1"})
        with urllib.request.urlopen(request, timeout=120) as response, temp.open("wb") as out:
            total = 0
            while chunk := response.read(1024 * 1024):
                total += len(chunk)
                if total > 32 * 1024 * 1024:
                    raise ValueError("Unexpectedly large DEM response")
                out.write(chunk)
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)


def validate_dem(path, bounds, size, spacing=SPACING_M):
    with rasterio.open(path) as ds:
        if ds.crs is None or ds.crs.to_epsg() != CRS or ds.count != 1 or (ds.width, ds.height) != (size, size):
            raise ValueError("Unexpected DEM CRS, band count or dimensions")
        if ds.dtypes[0] not in ("float32", "float64"):
            raise ValueError("Expected floating-point elevation, not rendered imagery")
        if not np.allclose(list(ds.bounds), bounds, rtol=0, atol=0.05):
            raise ValueError("Returned DEM bounds differ from requested bounds")
        if not np.allclose(ds.res, [spacing, spacing], rtol=0, atol=0.001):
            raise ValueError("Returned pixel spacing differs from requested spacing")
        heights = ds.read(1, masked=True)
        if np.ma.getmaskarray(heights).any() or not np.isfinite(heights.data).all():
            raise ValueError("DEM contains uncovered or invalid pixels")
        lo, hi = float(heights.min()), float(heights.max())
        if not (-50 < lo < hi < 300 and hi-lo > 5):
            raise ValueError(f"Implausible Augusta-area elevation range: {lo}..{hi} m")
        return {"minimum_m": lo, "maximum_m": hi, "relief_m": hi-lo}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output-dir", type=Path, default=Path("data/augusta"))
    p.add_argument("--reuse-dem", action="store_true")
    p.add_argument("--spacing", type=float, choices=[5.0, 2.5], default=5.0)
    a = p.parse_args()
    out = a.output_dir
    out.mkdir(parents=True, exist_ok=True)
    params, bounds, size = request_params(a.spacing)
    url = SERVICE + "/exportImage?" + urllib.parse.urlencode(params)
    dem = out / "terrain.tif"
    if not a.reuse_dem:
        download(url, dem)
    stats = validate_dem(dem, bounds, size, a.spacing)
    package = out / "course.json"
    data = export([dem], package, name=f"Augusta area - {a.spacing:g} m terrain",
                  vertical_datum="USGS 3DEP service; source vertical datum unverified",
                  spacing=a.spacing)
    provenance = {
        "service": SERVICE, "request_url": url,
        "requested_spacing_m": a.spacing,
        "source_resolution": "unverified; dynamic multi-resolution service",
        "vertical_datum": "unverified",
        "center_wgs84": CENTER,
        "center_reference": "https://sport.pressassociation.io/docs/venue-1",
        "bounds_projected_m": bounds,
        "course_coverage": "approximate extent; actual hole coverage unverified",
        "terrain_sha256": sha256(dem), "course_sha256": sha256(package),
        "statistics": stats, "grid": [data["width"], data["depth"]],
    }
    (out / "provenance.json").write_text(json.dumps(provenance, indent=2) + "\n")
    print(json.dumps(provenance, indent=2))


if __name__ == "__main__":
    main()
