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

def parse(data):
    ways=[]
    for e in data.get("elements",[]):
        tags=e.get("tags",{})
        names=(tags.get("name","")+" "+tags.get("bridge:name","")).lower()
        geometry=e.get("geometry",[])
        if e.get("type")=="way" and "hogan" in names and "bridge" in names and len(geometry)>=2 and geometry[0]!=geometry[-1]:
            ways.append(e)
    if len(ways)!=1:
        raise ValueError("Expected one uniquely named bridge way; inspect source or supply independently verified endpoints.")
    way=ways[0]
    points=way["geometry"]
    return {"schema_version":1,"source":"OpenStreetMap way "+str(way["id"])+" (ODbL 1.0); endpoints require visual verification",
            "endpoints_lon_lat":[[p["lon"],p["lat"]] for p in (points[0],points[-1])],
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
