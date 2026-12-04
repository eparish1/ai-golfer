"""Fetch OSM feature data and build aligned surface map and tree instances.

OSM data: copyright OpenStreetMap contributors, ODbL 1.0.
Closed ways and complete multipolygon relations are imported; incomplete geometry is counted.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import urllib.parse
import urllib.request
import urllib.error
import sys

import numpy as np
import rasterio
from rasterio.warp import transform, transform_bounds
from surface_map import build, PALETTE

OVERPASS = "https://overpass-api.de/api/interpreter"
OSM_MAP = "https://api.openstreetmap.org/api/0.6/map.json"
MAX_RESPONSE = 32 * 1024 * 1024
GOLF = {"fairway": "fairway", "green": "green", "tee": "tee", "bunker": "bunker",
        "rough": "rough", "water_hazard": "water", "lateral_water_hazard": "water"}


def classify(tags):
    if tags.get("golf") in GOLF:
        return GOLF[tags["golf"]]
    if tags.get("natural") == "water":
        return "water"
    if tags.get("natural") == "wood" or tags.get("landuse") == "forest":
        return "woodland"
    return None


def ring_coordinates(geometry):
    return [(p["lon"], p["lat"]) for p in geometry]


def join_rings(parts):
    """Join reversible way fragments by matching OSM vertex coordinates.

    Reject missing, ambiguous, or dangling segments rather than inventing edges.
    """
    pending = [list(p) for p in parts]
    rings = []
    if any(len(p) < 2 for p in pending):
        raise ValueError("Missing member geometry")
    while pending:
        ring = pending.pop()
        while ring[0] != ring[-1]:
            matches = [(i, p[0] != ring[-1]) for i, p in enumerate(pending)
                       if p[0] == ring[-1] or p[-1] == ring[-1]]
            if len(matches) != 1:
                raise ValueError("Unclosed or ambiguous multipolygon ring")
            i, reverse = matches[0]
            part = pending.pop(i)
            if reverse:
                part.reverse()
            ring.extend(part[1:])
        if len(ring) < 4 or len(set(ring[:-1])) < 3:
            raise ValueError("Degenerate multipolygon ring")
        rings.append(ring)
    return rings


def inside(point, ring):
    x, y = point
    result = False
    for (a,b), (c,d) in zip(ring, ring[1:]):
        if (b > y) != (d > y) and x < a+(y-b)*(c-a)/(d-b):
            result = not result
    return result


def multipolygon(relation, ways):
    roles = {"outer": [], "inner": []}
    used = set()
    for member in relation.get("members", []):
        role = member.get("role", "") or "outer"
        if member.get("type") != "way" or role not in roles:
            raise ValueError("Unsupported multipolygon member")
        ref = member["ref"]
        if ref in used:
            raise ValueError("Repeated multipolygon member")
        used.add(ref)
        geometry = member.get("geometry") or ways.get(ref, {}).get("geometry", [])
        roles[role].append(ring_coordinates(geometry))
    outer = join_rings(roles["outer"])
    inner = join_rings(roles["inner"])
    if not outer:
        raise ValueError("Multipolygon lacks an outer ring")
    polygons = [[ring] for ring in outer]
    for hole in inner:
        parents = [p for p in polygons if inside(hole[0], p[0])]
        if len(parents) != 1:
            raise ValueError("Unassigned or ambiguous multipolygon hole")
        parents[0].append(hole)
    return {"type": "MultiPolygon", "coordinates": polygons}, used


def extract(elements):
    features, trees, skipped = [], [], Counter()
    ways = {e["id"]:e for e in elements if e["type"]=="way"}
    covered = set()
    for e in elements:
        tags = e.get("tags", {})
        surface = classify(tags)
        if e["type"] != "relation" or not surface:
            continue
        if tags.get("type") != "multipolygon":
            skipped["relations"] += 1
            continue
        try:
            geometry, members = multipolygon(e, ways)
        except (ValueError, KeyError):
            skipped["relations"] += 1
            continue
        covered.update((ref,surface) for ref in members)
        features.append({"type":"Feature","properties":{"surface":surface,
            "osm_id":e["id"],"osm_type":"relation"},"geometry":geometry})
    for e in elements:
        tags = e.get("tags", {})
        if e["type"] == "node" and tags.get("natural") == "tree":
            trees.append((e["lon"], e["lat"]))
            continue
        surface = classify(tags)
        if not surface:
            continue
        if e["type"] != "way" or (e["id"],surface) in covered:
            continue
        ring = [[p["lon"], p["lat"]] for p in e.get("geometry", [])]
        if len(ring) < 4 or ring[0] != ring[-1]:
            skipped["open_ways"] += 1
            continue
        features.append({"type": "Feature", "properties": {
            "surface": surface, "osm_id": e["id"], "osm_type":"way"},
            "geometry": {"type": "Polygon", "coordinates": [ring]}})
    return {"type": "FeatureCollection", "features": features}, trees, dict(skipped)


def normalize_map(data):
    """Convert OSM API JSON node references into the geometry format we consume."""
    nodes = {e["id"]: e for e in data["elements"] if e["type"] == "node"}
    result = []
    member_ids = {m["ref"] for e in data["elements"]
                  if e["type"] == "relation" and classify(e.get("tags", {}))
                  for m in e.get("members", []) if m.get("type")=="way"}
    for e in data["elements"]:
        tags = e.get("tags", {})
        if e["type"] == "node" and tags.get("natural") == "tree":
            result.append(e)
        elif e["type"] == "way" and (classify(tags) or e["id"] in member_ids):
            refs = e.get("nodes", [])
            geometry = [{"lat": nodes[n]["lat"], "lon": nodes[n]["lon"]}
                        for n in refs if n in nodes]
            # Never silently bridge missing vertices.
            if len(geometry) != len(refs):
                geometry = []
            result.append({**e, "geometry": geometry})
        elif classify(tags) and e["type"] == "relation":
            result.append(e)
    return {"elements": result, "_source": OSM_MAP}


def read_json(request, timeout):
    with urllib.request.urlopen(request, timeout=timeout) as response:
        raw = response.read(MAX_RESPONSE + 1)
    if len(raw) > MAX_RESPONSE:
        raise ValueError("Oversized OSM response")
    data = json.loads(raw)
    if data.get("remark") or not isinstance(data.get("elements"), list):
        raise ValueError("Incomplete OSM response: " + str(data.get("remark")))
    return data


def acquire(bounds):
    w, s, e, n = bounds
    bbox = f"({s},{w},{n},{e})"
    selectors = [
        'way["golf"~"^(fairway|green|tee|bunker|rough|water_hazard|lateral_water_hazard)$"]',
        'way["natural"~"^(wood|water)$"]', 'way["landuse"="forest"]',
        'relation["natural"~"^(wood|water)$"]', 'relation["landuse"="forest"]',
        'relation["golf"~"^(fairway|green|tee|bunker|rough|water_hazard|lateral_water_hazard)$"]',
        'node["natural"="tree"]',
    ]
    query = "[out:json][timeout:60];(" + "".join(x+bbox+";" for x in selectors) + ");out geom;"
    request = urllib.request.Request(OVERPASS, data=urllib.parse.urlencode({"data": query}).encode(),
                                     headers={"User-Agent": "ai-golfer research terrain builder"})
    try:
        data = read_json(request, timeout=75)
        data["_source"] = OVERPASS
        return data
    except (urllib.error.URLError, TimeoutError, ValueError) as exc:
        print(f"Overpass unavailable ({exc}); trying OSM map API once", file=sys.stderr)
    # Use a single small bounded read request, not a scraping loop.
    if (e-w)*(n-s) > 0.01:
        raise ValueError("Fallback bounding box too large; supply an offline extract")
    url = OSM_MAP + "?" + urllib.parse.urlencode({"bbox": ",".join(map(str, bounds))})
    request = urllib.request.Request(url, headers={"User-Agent": "ai-golfer research terrain builder",
                                                   "Accept": "application/json"})
    return normalize_map(read_json(request, timeout=75))


def vegetation(course, surface_path, mapped):
    g = course["georeference"]
    crs = g["crs_wkt"]
    east, north = g["origin_easting_m"], g["origin_northing_m"]
    w, h = course["width"]*course["spacing_m"], course["depth"]*course["spacing_m"]
    with rasterio.open(surface_path) as ds:
        rgb = ds.read().transpose(1, 2, 0)
    rows, cols = rgb.shape[:2]
    rng = np.random.default_rng(29)
    result = []
    occupied = set()

    def add(x, z, source):
        col, row = int((x/w+0.5)*cols), int((z/h+0.5)*rows)
        if abs(x) >= w/2-course["spacing_m"] or abs(z) >= h/2-course["spacing_m"]:
            return
        if not (0 <= col < cols and 0 <= row < rows):
            return
        color = tuple(rgb[row, col])
        if color not in (PALETTE["woodland"], PALETTE["rough"]):
            return
        cell = (int(np.floor(x/5)), int(np.floor(z/5)))
        if cell in occupied or len(result) >= 8000:
            return
        occupied.add(cell)
        result.append({"x": round(float(x), 2), "z": round(float(z), 2),
                       "height": round(float(rng.uniform(8, 17)), 2),
                       "source": source})

    if mapped:
        xx, yy = transform("EPSG:4326", crs, [p[0] for p in mapped], [p[1] for p in mapped])
        for x, y in zip(xx, yy):
            add(x-east, north-y, "osm_tree")
    # Deterministic jittered 9 m lattice within mapped woodland; never infer
    # trees on fairways, greens, tee boxes, bunkers or water.
    for z in np.arange(-h/2+4.5, h/2, 9):
        for x in np.arange(-w/2+4.5, w/2, 9):
            xx, zz = x+rng.uniform(-3,3), z+rng.uniform(-3,3)
            col, row = int((xx/w+0.5)*cols), int((zz/h+0.5)*rows)
            if 0 <= col < cols and 0 <= row < rows and tuple(rgb[row,col]) == PALETTE["woodland"]:
                add(xx, zz, "procedural_woodland")
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--course", type=Path, required=True)
    p.add_argument("--output-dir", type=Path, required=True)
    p.add_argument("--osm-json", type=Path, help="Reuse saved Overpass JSON")
    p.add_argument("--surface-spacing",type=float,default=1.0,choices=[.25,.5,1.0],help="Rasterize mapped boundaries at finer resolution; not new survey detail")
    a = p.parse_args()
    course = json.loads(a.course.read_text())
    g = course["georeference"]
    w, h = course["width"]*course["spacing_m"], course["depth"]*course["spacing_m"]
    x, y = g["origin_easting_m"], g["origin_northing_m"]
    bounds = transform_bounds(g["crs_wkt"], "EPSG:4326", x-w/2,y-h/2,x+w/2,y+h/2)
    out = a.output_dir
    out.mkdir(parents=True, exist_ok=True)
    data = json.loads(a.osm_json.read_text()) if a.osm_json else acquire(bounds)
    if any(e.get("type") == "way" and "nodes" in e and "geometry" not in e for e in data["elements"]):
        data = normalize_map(data)
    features, mapped, skipped = extract(data["elements"])
    counts = Counter(f["properties"]["surface"] for f in features["features"])
    if not all(counts[k] > 0 for k in ("fairway", "green", "bunker")):
        raise ValueError(f"Insufficient mapped golf features: {counts}")
    (out/"osm-source.json").write_text(json.dumps(data))
    (out/"features.geojson").write_text(json.dumps(features))
    pixels = build(a.course, out/"features.geojson", out/"surface.png",spacing=a.surface_spacing)
    trees = vegetation(course, out/"surface.png", mapped)
    attribution = "© OpenStreetMap contributors — ODbL 1.0 (https://www.openstreetmap.org/copyright)"
    (out/"scenery.json").write_text(json.dumps({"schema_version": 1, "attribution": attribution, "trees": trees}))
    report = {"attribution": attribution, "source": data.get("_source", "offline extract" if a.osm_json else OVERPASS), "bounds_wgs84": bounds,
              "osm_base_timestamp": data.get("osm3s", {}).get("timestamp_osm_base"),
              "feature_counts": dict(counts), "surface_pixels": pixels, "requested_surface_spacing_m":a.surface_spacing,
              "tree_counts": dict(Counter(t["source"] for t in trees)),
              "skipped": skipped, "limitations": "Complete closed ways and multipolygons only; tree heights and woodland placements are synthetic."}
    (out/"scenery-provenance.json").write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
