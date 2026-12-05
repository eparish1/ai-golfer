"""Opt-in, bounded query for a named Hogan Bridge way; never infer unnamed ways."""
import argparse
import json
from pathlib import Path
import urllib.parse
import urllib.request
import urllib.error

WAY_ID=927385548
WAY_URL=f'https://api.openstreetmap.org/api/0.6/way/{WAY_ID}/full.json'


def normalize_full_way(data):
    nodes={e['id']:e for e in data.get('elements',[]) if e.get('type')=='node'}
    ways=[]
    for e in data.get('elements',[]):
        if e.get('type')=='way' and e.get('id')==WAY_ID:
            ways.append({**e,'geometry':[{'lon':nodes[n]['lon'],'lat':nodes[n]['lat']} for n in e['nodes']]})
    return {'elements':ways}


def fetch_json(req):
    with urllib.request.urlopen(req,timeout=45) as response:
        raw=response.read(1024*1024+1)
    if len(raw)>1024*1024:
        raise ValueError('Oversized bridge response')
    return json.loads(raw)

def parse(data, bridge_keyword="hogan"):
    # A man_made=bridge outline is often a closed polygon rather than
    # a highway centerline. Use its long axis, not the coincident ring ends.
    import math
    ways={}
    for e in data.get("elements",[]):
        tags=e.get("tags",{})
        names=(tags.get("name","")+" "+tags.get("bridge:name","")).lower()
        geometry=e.get("geometry",[])
        if e.get("type")=="way" and bridge_keyword in names and "bridge" in names and len(geometry)>=2:
            ways[e["id"]]=e
    if len(ways)!=1:
        raise ValueError(f"Expected one uniquely named bridge way; got {len(ways)} (IDs {list(ways)}).")
    way=next(iter(ways.values()))
    points=way["geometry"]
    coords=[(float(p["lon"]),float(p["lat"])) for p in points]
    if not all(math.isfinite(x) and math.isfinite(y) and -82.030<=x<=-82.015 and 33.490<=y<=33.500 for x,y in coords):
        raise ValueError("Bridge geometry outside expected Augusta bounds")
    if coords[0]!=coords[-1]:
        endpoints=[list(coords[0]),list(coords[-1])]
        method="mapped open-way endpoints"
    else:
        from shapely.geometry import Polygon
        from shapely.affinity import affine_transform
        if len(coords)<4:
            raise ValueError("Invalid bridge outline")
        lon,lat=coords[0]
        sy=111132.
        sx=111320.*math.cos(math.radians(lat))
        poly=Polygon([((x-lon)*sx,(y-lat)*sy) for x,y in coords])
        if not poly.is_valid or poly.area<=0:
            raise ValueError("Invalid mapped bridge polygon")
        corners=list(poly.minimum_rotated_rectangle.exterior.coords)[:-1]
        if len(corners)!=4:
            raise ValueError("Bridge footprint not rectangular")
        lengths=[math.dist(corners[k],corners[(k+1)%4]) for k in range(4)]
        k=min(range(4),key=lambda k:lengths[k])
        width,length=lengths[k],lengths[(k+1)%4]
        if not (1<=width<=8 and 5<=length<=60 and length/width>=1.5 and poly.area/(width*length)>=.65):
            raise ValueError(f"Ambiguous bridge outline ({length:.1f} x {width:.1f} m)")
        ends=[tuple((corners[n][i]+corners[(n+1)%4][i])/2 for i in (0,1)) for n in (k,(k+2)%4)]
        endpoints=[[lon+x/sx,lat+y/sy] for x,y in ends]
        method="estimated centerline from mapped bridge footprint (minimum-area bounding rectangle)"
    length=math.hypot((endpoints[1][0]-endpoints[0][0])*111320*math.cos(math.radians(coords[0][1])),(endpoints[1][1]-endpoints[0][1])*111132)
    if not 5<=length<=60:
        raise ValueError(f"Implausible mapped bridge span: {length:.1f} m")
    return {"schema_version":1,"source":"OpenStreetMap way "+str(way["id"])+" (ODbL 1.0); "+method+"; visual verification required",
            "endpoints_lon_lat":endpoints,
            "width_cm":230,"rise_cm":55,"foundation_depth_cm":170}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output",type=Path,default=Path("data/hole12/bridge-config.json"))
    p.add_argument("--osm-json",type=Path)
    a=p.parse_args()
    if a.output.exists():
        raise ValueError("Refusing to overwrite bridge configuration")
    if a.osm_json:
        data=json.loads(a.osm_json.read_text())
        if any(e.get("type")=="way" and "nodes" in e and "geometry" not in e for e in data.get("elements",[])):
            data=normalize_full_way(data)
    else:
        query='[out:json][timeout:25];(way["name"~"Hogan.*Bridge",i](33.490,-82.030,33.500,-82.015);way["bridge:name"~"Hogan.*Bridge",i](33.490,-82.030,33.500,-82.015););out geom;'
        req=urllib.request.Request("https://overpass-api.de/api/interpreter",
            data=urllib.parse.urlencode({"data":query}).encode(),headers={"User-Agent":"AI-Golfer terrain research"})
        # Prefer one direct request for the publicly identified OSM way.
        # Mapcarta indexes this as Ben Hogan Bridge; still validate the actual tags.
        try:
            direct=urllib.request.Request(WAY_URL,headers={"User-Agent":"AI-Golfer terrain research"})
            data=normalize_full_way(fetch_json(direct))
            parse(data)
        except (urllib.error.URLError,TimeoutError,ValueError,KeyError):
            data=fetch_json(req)
    if data.get("remark"):
        raise ValueError(data["remark"])
    config=parse(data)
    a.output.parent.mkdir(parents=True,exist_ok=True)
    a.output.write_text(json.dumps(config,indent=2)+"\n")
    print(json.dumps(config,indent=2))

if __name__=="__main__":
    main()
