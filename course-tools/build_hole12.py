"""Build a 700 m square visual benchmark around the mapped Augusta 12th hole.

This uses the existing full-course dataset for bounds and cached scenery.
The line endpoints are OSM mapped tee/green approximations, not surveyed pins.
"""
import argparse
import json
import math
from pathlib import Path
import urllib.parse
import urllib.request
import urllib.error
import time
import sys

import rasterio
import numpy as np
from rasterio.warp import reproject, Resampling
from rasterio.transform import from_bounds

from rasterio.warp import transform, transform_bounds
from build_augusta import SERVICE, CRS, download, validate_dem
from export_dem import export, sha256

SIDE = 700
SPACING = 1.0
OVERPASS = "https://overpass-api.de/api/interpreter"


def get_hole(bounds, way_id=None):
    w, s, e, n = bounds
    query = ('[out:json][timeout:30];way["golf"="hole"]["ref"="12"]'
             f'({s},{w},{n},{e});out geom;')
    req = urllib.request.Request(OVERPASS, data=urllib.parse.urlencode({"data": query}).encode(),
                                 headers={"User-Agent": "AI-Golfer/0.1 hole benchmark"})
    with urllib.request.urlopen(req, timeout=60) as stream:
        data = json.load(stream)
    if data.get("remark"):
        raise ValueError(data["remark"])
    candidates = [e for e in data.get("elements", []) if len(e.get("geometry", [])) >= 2]
    if way_id is not None:
        candidates = [e for e in candidates if e["id"] == way_id]
    else:
        named = [e for e in candidates if "golden bell" in e.get("tags", {}).get("name", "").lower()]
        if named:
            candidates = named
    if len(candidates) != 1:
        raise ValueError("Cannot uniquely identify mapped hole 12; choose --osm-way-id from: "
                         + str([(e["id"], e.get("tags", {})) for e in candidates]))
    return candidates[0]


def cached_crop(path, bounds):
    """Snap the detailed extent to the cached DEM's own pixel grid."""
    with rasterio.open(path) as ds:
        if ds.crs is None or ds.crs.to_epsg() != CRS or ds.count != 1:
            raise ValueError("Cached terrain must use the Augusta metric CRS and one band")
        spacing = ds.res[0]
        if not math.isclose(spacing, ds.res[1]) or ds.transform.b != 0 or ds.transform.d != 0 or ds.transform.a <= 0 or ds.transform.e >= 0:
            raise ValueError("Cached terrain must have square north-up pixels")
        west, south, east, north = bounds
        col = round((west - ds.bounds.left) / spacing)
        row = round((ds.bounds.top - north) / spacing)
        size = round(SIDE / spacing)
        if min(col, row) < 0 or col + size > ds.width or row + size > ds.height:
            raise ValueError("Hole 12 detail extent is not covered by cached full-course DEM")
        snapped = rasterio.windows.bounds(rasterio.windows.Window(col, row, size, size), ds.transform)
        return snapped, spacing


def acquire_detail(url, dem, bounds, size, cached, cached_only=False, reuse=False):
    if reuse:
        stats = validate_dem(dem, bounds, size, SPACING)
        return dem, bounds, SPACING, "reused_detail_dem", stats
    if not cached_only:
        for attempt in range(2):
            try:
                download(url, dem)
                stats = validate_dem(dem, bounds, size, SPACING)
                return dem, bounds, SPACING, "usgs_detail_download", stats
            except (urllib.error.URLError, TimeoutError) as exc:
                if isinstance(exc, urllib.error.HTTPError) and exc.code not in (408, 429, 500, 502, 503, 504):
                    raise
                print(f"USGS detail attempt {attempt+1}/2 failed: {exc}", file=sys.stderr)
                if attempt == 0:
                    time.sleep(3)
    if not cached.is_file():
        raise RuntimeError("USGS detail unavailable and no cached full-course DEM at " + str(cached))
    crop, spacing = cached_crop(cached, bounds)
    print(f"Using cached full-course elevation at {spacing:g} m spacing (not 1 m).", file=sys.stderr)
    return cached, crop, spacing, "cached_full_course_dem", None


def local_lidar_mosaic(inputs, bounds, output):
    """Mosaic original metric lidar DEM tiles into the fixed Hole 12 grid.

    All tiles must have matching source vertical datum (verified by caller).
    Reprojection changes only horizontal coordinates.
    """
    size=round(SIDE/SPACING)
    dst_transform=from_bounds(*bounds,size,size)
    dst=np.full((size,size),np.nan,dtype=np.float32)
    resolutions=[]
    for path in inputs:
        with rasterio.open(path) as ds:
            if (ds.crs is None or not ds.crs.is_projected or
                abs(ds.crs.linear_units_factor[1]-1)>1e-9 or ds.count!=1 or
                max(ds.res)>1.01 or ds.dtypes[0] not in ("float32","float64")):
                raise ValueError(f"Expected original <=1 m metric floating point DEM: {path}")
            tile=np.full_like(dst,np.nan)
            reproject(source=rasterio.band(ds,1),destination=tile,
                src_transform=ds.transform,src_crs=ds.crs,src_nodata=ds.nodata,
                dst_transform=dst_transform,dst_crs=f"EPSG:{CRS}",
                dst_nodata=np.nan,resampling=Resampling.bilinear)
            take=np.isfinite(tile)&~np.isfinite(dst)
            dst[take]=tile[take]
            resolutions.append(list(ds.res))
    if not np.isfinite(dst).all():
        raise ValueError("Local lidar tiles do not fully cover the Hole 12 crop")
    temp=output.with_suffix(".partial.tif")
    try:
        with rasterio.open(temp,"w",driver="GTiff",width=size,height=size,count=1,
                dtype="float32",crs=f"EPSG:{CRS}",transform=dst_transform,
                nodata=-9999,compress="deflate") as ds:
            ds.write(dst,1)
        stats=validate_dem(temp,bounds,size,SPACING)
        temp.replace(output)
    finally:
        temp.unlink(missing_ok=True)
    return stats,resolutions


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--full-course", type=Path, default=Path("data/augusta/course.json"))
    p.add_argument("--output-dir", type=Path, default=Path("data/hole12"))
    p.add_argument("--osm-way-id", type=int)
    p.add_argument("--reuse-dem", action="store_true")
    p.add_argument("--cached-dem-only", action="store_true", help="Skip USGS and crop the cached full-course terrain")
    p.add_argument("--lidar-dem", type=Path, nargs="+", help="Original <=1 m USGS GeoTIFF tiles")
    p.add_argument("--vertical-datum", help="Verified common vertical datum; elevations in meters")
    a = p.parse_args()
    if a.lidar_dem and (not a.vertical_datum or a.reuse_dem or a.cached_dem_only):
        p.error("--lidar-dem requires --vertical-datum and cannot be combined with reuse/cache-only")
    full = json.loads(a.full_course.read_text())
    g = full["georeference"]
    x, y = g["origin_easting_m"], g["origin_northing_m"]
    w, h = full["width"]*full["spacing_m"], full["depth"]*full["spacing_m"]
    bounds = transform_bounds(g["crs_wkt"], "EPSG:4326", x-w/2, y-h/2, x+w/2, y+h/2)
    out = a.output_dir
    out.mkdir(parents=True, exist_ok=True)
    hole_file = out/"hole-osm.json"
    hole = json.loads(hole_file.read_text()) if hole_file.exists() and a.osm_way_id is None else get_hole(bounds, a.osm_way_id)
    hole_file.write_text(json.dumps(hole, indent=2))
    geometry = hole["geometry"]
    xs, ys = transform("EPSG:4326", f"EPSG:{CRS}",
                       [v["lon"] for v in geometry], [v["lat"] for v in geometry])
    # OSM golf=hole ways are drawn tee to green. Validate plausible distance.
    distance = math.hypot(xs[-1]-xs[0], ys[-1]-ys[0])
    if not 80 <= distance <= 220:
        raise ValueError(f"Mapped hole length {distance:.1f} m is implausible for Golden Bell")
    cx, cy = round((xs[0]+xs[-1])/2), round((ys[0]+ys[-1])/2)
    bb = [cx-SIDE/2, cy-SIDE/2, cx+SIDE/2, cy+SIDE/2]
    size = int(SIDE/SPACING)
    params = {"bbox": ",".join(map(str, bb)), "bboxSR": CRS, "imageSR": CRS,
              "size": f"{size},{size}", "format": "tiff", "pixelType": "F32",
              "noData": "-9999", "renderingRule": json.dumps({"rasterFunction": "None"}),
              "interpolation": "RSP_BilinearInterpolation", "f": "image"}
    url = SERVICE+"/exportImage?"+urllib.parse.urlencode(params)
    dem = out/"terrain.tif"
    if a.reuse_dem and a.cached_dem_only:
        p.error("--reuse-dem and --cached-dem-only are mutually exclusive")
    resolutions=None
    if a.lidar_dem:
        dem=out/"lidar-terrain.tif"
        stats,resolutions=local_lidar_mosaic(a.lidar_dem,bb,dem)
        source,crop,spacing,mode=dem,bb,SPACING,"local_lidar_tiles"
    else:
        source, crop, spacing, mode, stats = acquire_detail(
            url, dem, bb, size, a.full_course.parent/"terrain.tif",
            cached_only=a.cached_dem_only, reuse=a.reuse_dem)
    course = export([source], out/"course.json", name=f"Golden Bell — {spacing:g} m visual benchmark",
                    vertical_datum=a.vertical_datum if a.lidar_dem else "USGS 3DEP; source vertical datum unverified", spacing=spacing,
                    bounds=crop)
    if stats is None:
        z0 = course["georeference"]["origin_elevation_m"]
        lo, hi = min(course["heights_m"])+z0, max(course["heights_m"])+z0
        stats = {"minimum_m": lo, "maximum_m": hi, "relief_m": hi-lo}
    ref = course["georeference"]
    tee = [xs[0]-ref["origin_easting_m"], ref["origin_northing_m"]-ys[0]]
    green = [xs[-1]-ref["origin_easting_m"], ref["origin_northing_m"]-ys[-1]]
    view = {"schema_version": 1, "name": "Hole 12 mapped tee", "x": tee[0], "z": tee[1],
            "target_x": green[0], "target_z": green[1]}
    (out/"viewpoint.json").write_text(json.dumps(view, indent=2))
    (out/"provenance.json").write_text(json.dumps({"source": str(source) if mode in ("cached_full_course_dem","local_lidar_tiles") else url,
        "requested_detail_url": url, "terrain_mode": mode, "terrain_sha256": sha256(source),
        "osm_way_id": hole["id"],
        "attribution": "© OpenStreetMap contributors — ODbL 1.0",
        "mapped_hole_distance_m": distance, "requested_spacing_m": SPACING, "actual_spacing_m": spacing,
        "source_resolution": resolutions if resolutions is not None else "unverified",
        "source_tiles": [{"file":str(p),"sha256":sha256(p)} for p in a.lidar_dem] if a.lidar_dem else [],
        "vertical_datum":course["georeference"]["vertical_datum"], "statistics": stats}, indent=2))
    print(json.dumps(view, indent=2))


if __name__ == "__main__":
    main()
