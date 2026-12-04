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

from rasterio.warp import transform, transform_bounds
from build_augusta import SERVICE, CRS, download, validate_dem
from export_dem import export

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


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--full-course", type=Path, default=Path("data/augusta/course.json"))
    p.add_argument("--output-dir", type=Path, default=Path("data/hole12"))
    p.add_argument("--osm-way-id", type=int)
    p.add_argument("--reuse-dem", action="store_true")
    a = p.parse_args()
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
    if not a.reuse_dem:
        download(url, dem)
    stats = validate_dem(dem, bb, size, SPACING)
    course = export([dem], out/"course.json", name="Golden Bell — visual benchmark",
                    vertical_datum="USGS 3DEP; source vertical datum unverified", spacing=SPACING)
    ref = course["georeference"]
    tee = [xs[0]-ref["origin_easting_m"], ref["origin_northing_m"]-ys[0]]
    green = [xs[-1]-ref["origin_easting_m"], ref["origin_northing_m"]-ys[-1]]
    view = {"schema_version": 1, "name": "Hole 12 mapped tee", "x": tee[0], "z": tee[1],
            "target_x": green[0], "target_z": green[1]}
    (out/"viewpoint.json").write_text(json.dumps(view, indent=2))
    (out/"provenance.json").write_text(json.dumps({"source": url, "osm_way_id": hole["id"],
        "attribution": "© OpenStreetMap contributors — ODbL 1.0",
        "mapped_hole_distance_m": distance, "requested_spacing_m": SPACING,
        "source_resolution": "unverified", "statistics": stats}, indent=2))
    print(json.dumps(view, indent=2))


if __name__ == "__main__":
    main()
