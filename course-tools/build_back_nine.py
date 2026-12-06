"""Prepare a georeferenced Unreal landscape for Augusta’s front or back nine."""
import argparse
from collections import Counter
import json
import math
from pathlib import Path
import urllib.parse
import urllib.request

import numpy as np
import rasterio
from rasterio.warp import transform

from build_augusta import CRS, SERVICE, download
from build_osm_scenery import OSM_MAP, extract, normalize_map, read_json, vegetation
from build_azalea_meshes import build as flowering_turf
from export_dem import MAX_VERTICES, export, sha256
from export_play_surface import export as play_surface
from detail_camellia import export_detail
from detail_back_nine import export_detail as export_remaining_holes
from detail_grandstands import export_detail as export_grandstands
from export_unreal import build as unreal_export
from hole12_landscape_design import planting
from surface_map import PALETTE, build as rasterize_surfaces
from validate_unreal_export import validate

HOLES = tuple(range(10, 19))
OSM_BOUNDS = (-82.037, 33.488, -82.006, 33.515)
ATTRIBUTION = "© OpenStreetMap contributors, ODbL 1.0 (https://www.openstreetmap.org/copyright)"


def write(path, data):
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, allow_nan=False, indent=2) + "\n")
    tmp.replace(path)


def routes(data, holes=HOLES):
    """Reject lookalike hole refs from surrounding courses and incomplete ways."""
    nodes = {e["id"]: e for e in data["elements"] if e["type"] == "node"}
    found = {}
    for e in data["elements"]:
        tags = e.get("tags", {})
        if (e["type"] != "way" or tags.get("golf") != "hole"
                or tags.get("golf:course:name") != "Augusta National"
                or tags.get("ref") not in {str(n) for n in holes}):
            continue
        number = int(tags["ref"])
        if number in found:
            raise ValueError(f"Duplicate Augusta route for hole {number}")
        geometry = e.get("geometry")
        if geometry is None:
            ids = e.get("nodes", [])
            if any(n not in nodes for n in ids):
                raise ValueError(f"Incomplete geometry for hole {number}")
            geometry = [nodes[n] for n in ids]
        if len(geometry) < 2:
            raise ValueError(f"Missing geometry for hole {number}")
        lon, lat = ([v[key] for v in geometry] for key in ("lon", "lat"))
        w, s, east, north = OSM_BOUNDS
        if not all(w <= x <= east and s <= y <= north for x, y in zip(lon, lat)):
            raise ValueError(f"Out-of-bounds geometry for hole {number}")
        x, y = transform("EPSG:4326", f"EPSG:{CRS}", lon, lat)
        distance = float(np.hypot(np.diff(x), np.diff(y)).sum())
        if not 75 <= distance <= 850:
            raise ValueError(f"Implausible mapped length for hole {number}")
        found[number] = dict(number=number, name=tags.get("name", f"Hole {number}"),
                             par=int(tags["par"]), osm_way=e["id"],
                             mapped_centerline_length_m=distance, projected=list(zip(x, y)))
    if set(found) != set(holes):
        raise ValueError(f"Missing Augusta routes: {sorted(set(holes)-set(found))}")
    return [found[n] for n in holes]


def bounds_for(lines, spacing):
    points = np.array([p for line in lines for p in line["projected"]])
    lo, hi = points.min(axis=0) - 120, points.max(axis=0) + 120
    return tuple([*(np.floor(lo/spacing)*spacing), *(np.ceil(hi/spacing)*spacing)])


def acquire_dem(path, bounds, spacing, reuse):
    w, s, e, n = bounds
    cols, rows = round((e-w)/spacing), round((n-s)/spacing)
    if cols*rows > MAX_VERTICES:
        raise ValueError("Augusta terrain exceeds the source grid budget")
    params = dict(bbox=",".join(map(str, bounds)), bboxSR=CRS, imageSR=CRS,
                  size=f"{cols},{rows}", format="tiff", pixelType="F32", noData=-9999,
                  renderingRule=json.dumps({"rasterFunction": "None"}),
                  interpolation="RSP_BilinearInterpolation", f="image")
    url = SERVICE + "/exportImage?" + urllib.parse.urlencode(params)
    if not reuse:
        download(url, path)
    with rasterio.open(path) as ds:
        if (ds.crs is None or ds.crs.to_epsg() != CRS or ds.count != 1
                or ds.shape != (rows, cols) or ds.dtypes[0] not in ("float32", "float64")
                or not np.allclose(ds.bounds, bounds, rtol=0., atol=.02)
                or not np.allclose(ds.res, spacing, rtol=0., atol=.001)):
            raise ValueError("DEM does not match the requested metric crop, spacing and format")
        h = ds.read(1, masked=True)
        if np.ma.getmaskarray(h).any() or not np.isfinite(h).all() or not -50 < h.min() < h.max() < 300:
            raise ValueError("Incomplete or implausible Augusta elevation")
    return url


def attach_routes(manifest, lines, sample, nine="back"):
    g = manifest["georeference"]
    xe, yn = g["origin_easting_m"], g["origin_northing_m"]
    records, views = [], []
    for line in lines:
        route = [[100*(x-xe), 100*(yn-y)] for x,y in line["projected"]]
        for p in route:
            if any(abs(v) >= limit/2 for v,limit in zip(p,manifest["extent_cm"])):
                raise ValueError(f"Hole {line['number']} is outside importable terrain")
        points = [[x,y,float(sample(x,y))] for x,y in route]
        def pose(a, b, height, target_height, fov=None):
            dx,dy = b[0]-a[0],b[1]-a[1]
            result = dict(location_cm=[a[0],a[1],a[2]+height],
                          yaw_deg=math.degrees(math.atan2(dy,dx)))
            if fov is not None:
                result.update(pitch_deg=math.degrees(math.atan2(b[2]+target_height-result["location_cm"][2],
                                                               math.hypot(dx,dy))), horizontal_fov_deg=fov)
            return result
        number, name = line["number"], line["name"]
        record = {k:v for k,v in line.items() if k!="projected"}
        record.update(centerline_cm=points, tee=pose(points[0],points[1],110,0),
                      green_cm=points[-1])
        records.append(record)
        views.append(dict(name=f"Hole {number} • {name} (tee overview)",
                          **pose(points[0],points[1],1000,60,72)))
    manifest.update(course_id=f"augusta-{nine}-nine", holes=records,
                    player_start={"name": f"Hole {records[0]['number']} Tee", **records[0]["tee"]},
                    reference_cameras=views, attribution=ATTRIBUTION)
    return records


def prepare(source, raw_dir, out, spacing=1., reuse_dem=False, landscape_size=2017, terrain_interpolation="bilinear", nine="back"):
    from export_smooth_water import export as smooth_water, terrain_sampler

    if nine not in ("front","back"):
        raise ValueError("Expected front or back nine")
    wanted=tuple(range(1,10)) if nine=="front" else HOLES
    raw_dir.mkdir(parents=True, exist_ok=True)
    out.mkdir(parents=True, exist_ok=True)
    if source is None:
        cache = raw_dir/"osm-raw.json"
        if not cache.is_file():
            url = OSM_MAP + "?" + urllib.parse.urlencode({"bbox": ",".join(map(str,OSM_BOUNDS))})
            data = read_json(urllib.request.Request(url, headers={
                "Accept":"application/json","User-Agent":"AI-Golfer course research"}), timeout=75)
            routes(data,wanted)
            write(cache, data)
        source = cache
    osm = json.loads(source.read_text())
    lines = routes(osm,wanted)
    bounds = bounds_for(lines, spacing)
    dem = raw_dir/"terrain.tif"
    url = acquire_dem(dem,bounds,spacing,reuse_dem)
    course_path = raw_dir/"course.json"
    course = export([dem],course_path,name=f"Augusta {nine} nine",
                    vertical_datum="USGS 3DEP service; source vertical datum unverified",
                    spacing=spacing,bounds=bounds)
    normalized = normalize_map(osm) if any(e.get("nodes") and not e.get("geometry")
                                         for e in osm["elements"] if e["type"]=="way") else osm
    features, trees, skipped = extract(normalized["elements"])
    fp = raw_dir/"features.geojson"
    write(fp,features)
    surface = raw_dir/"surface.png"
    counts = rasterize_surfaces(course_path,fp,surface,spacing=.5)
    if not all(counts[k] for k in ("tee","green","fairway","bunker","woodland")) or (nine=="back" and not counts["water"]):
        raise ValueError(f"Incomplete playing surface coverage: {counts}")
    plants = vegetation(course,surface,trees)
    scenery = raw_dir/"scenery.json"
    write(scenery,dict(schema_version=1,attribution=ATTRIBUTION,trees=plants))
    # Reconstruct between source elevations. No blur, vertical exaggeration or
    # Hole 12-specific bunker edits. All placements use the new export.
    m = unreal_export(course_path,out,landscape_size,surface,scenery,
        terrain_interpolation=terrain_interpolation)
    sample = terrain_sampler(m,(out/m["heightmap_raw"]).read_bytes())
    records = attach_routes(m,lines,sample,nine)
    with rasterio.open(surface) as ds:
        rgb = ds.read().transpose(1,2,0)
    w, h = m["surface_extent_cm"]
    for r in records:
        for p, label in ((r["tee"]["location_cm"], "tee"), (r["green_cm"], "green")):
            row, col = int((p[1]/h+.5)*rgb.shape[0]), int((p[0]/w+.5)*rgb.shape[1])
            if tuple(rgb[row,col]) != PALETTE[label]:
                raise ValueError(f"Hole {r['number']} {label} endpoint does not match its mapped surface")
    blooms = []
    for r in records:
        if r["number"] not in (12,13):
            continue
        # Use the approach direction on dogleg 13 rather than the direct tee bearing.
        approach, green = r["centerline_cm"][-2:]
        blooms += planting(rgb,(w/100,h/100),
                           {"x":approach[0]/100,"z":approach[1]/100,
                            "target_x":green[0]/100,"target_z":green[1]/100},
                           lambda x,y: float(sample(x*100,y*100))/100,
                           seed=1200+r["number"])
    if blooms:
        m["planting"] = "planting.json"
        write(out/m["planting"], blooms)
    tree_file = out/m["trees"]
    instances = json.loads(tree_file.read_text())
    # Stable mixed canopy, not a claim about surveyed species.
    if blooms:
        centers=np.asarray([b["location_cm"][:2] for b in blooms])
        instances=[t for t in instances if t["source"]!="procedural_woodland"
                   or not np.any(np.sum((centers-t["location_cm"][:2])**2,axis=1)<150**2)]
    for t in instances:
        x,y,_ = t["location_cm"]
        t["role"] = "broadleaf" if (round(x)*31+round(y)*17)%10 < 3 else "pine"
    write(tree_file,instances)
    if nine=="front":
        from detail_front_nine import attach_sunday
        attach_sunday(m,features)
        # Mirror the runtime's green-mask clearance and steepness sanity gates.
        for hole in records:
            x,y,_=np.asarray(hole["green_cm"])+hole["sunday_pin_delta_cm"]
            for dx,dy in ((0,0),(130,0),(-130,0),(0,130),(0,-130)):
                row,col=int(((y+dy)/h+.5)*rgb.shape[0]),int(((x+dx)/w+.5)*rgb.shape[1])
                if not (0<=row<rgb.shape[0] and 0<=col<rgb.shape[1]) or tuple(rgb[row,col])!=PALETTE["green"]:
                    raise ValueError(f"Hole {hole['number']} projected pin fails green clearance")
            grad=math.hypot((sample(x+60,y)-sample(x-60,y))/120, (sample(x,y+60)-sample(x,y-60))/120)
            if not math.isfinite(grad) or grad>=.75:
                raise ValueError(f"Hole {hole['number']} projected pin is on an invalid slope")
    mp = out/"landscape.json"
    write(mp,m)
    checked = validate(mp)
    water = smooth_water(mp,fp)
    play_surface(mp)
    if nine=="front":
        from detail_front_nine import export_front
        remaining=export_front(mp,osm)
        camellia=None
        stands=export_grandstands(mp)
    else:
        camellia = export_detail(mp,fp)
        remaining = export_remaining_holes(mp,source)
        stands = export_grandstands(mp)
    vdir = out/"vegetation"
    entries = flowering_turf(vdir)
    write(vdir/"assets.json",dict(schema_version=1,assets=entries))
    report = dict(holes=[{k:r[k] for k in ("number","name","par","osm_way","mapped_centerline_length_m")}
                         for r in records],
                  camellia=camellia, hole_details=remaining, observation_stands=stands,
                  terrain_interpolation=terrain_interpolation,
                  source_spacing_m=spacing, source_resolution="USGS dynamic service; native resolution unverified",
                  projected_bounds_m=bounds, dem_url=url, dem_sha256=sha256(dem), osm_sha256=sha256(source),
                  surface_pixels=counts, tree_roles=dict(Counter(t["role"] for t in instances)),
                  polygon_water_bodies=len(water["bodies"]), azalea_instances=len(blooms),
                  validation=checked, skipped_osm_fragments=skipped,
                  notes="Tee/green endpoints are mapped approximations. Water levels and woodland species are estimates; flowering placements are artistic.",
                  attribution=ATTRIBUTION)
    write(out/f"{nine}-nine-report.json",report)
    print(json.dumps(report,indent=2))
    return report


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--osm-json",type=Path,help="Use a cached full OSM map or Overpass extract with hole geometry")
    p.add_argument("--nine",choices=("front","back"),default="back")
    p.add_argument("--source-dir",type=Path)
    p.add_argument("--output-dir",type=Path)
    p.add_argument("--reuse-dem",action="store_true")
    p.add_argument("--spacing",type=float,choices=(1.,2.),default=1.)
    p.add_argument("--landscape-size",type=int,choices=(1009,2017),default=2017)
    p.add_argument("--terrain-interpolation",choices=("bilinear","monotone-cubic"),default="bilinear")
    a = p.parse_args()
    prepare(a.osm_json,a.source_dir or Path(f"data/{a.nine}-nine"),a.output_dir or Path(f"data/unreal/{a.nine}-nine"),a.spacing,a.reuse_dem,a.landscape_size,a.terrain_interpolation,a.nine)
