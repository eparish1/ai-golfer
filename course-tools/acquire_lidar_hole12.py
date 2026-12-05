"""Download and validate original USGS 3DEP 1 m project tiles for Hole 12.

Uses cached OSM hole geometry to derive the exact target bounds. Never modifies
the baseline. Requires complete finite coverage from a single catalog project.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import urllib.parse
import urllib.request
import numpy as np
import rasterio
from rasterio.warp import transform,transform_bounds
from build_hole12 import SIDE,SPACING,CRS,local_lidar_mosaic
from discover_lidar_dem import API,DATASET,candidates
from export_dem import export,sha256

BASE=Path("data/hole12")
OUT=Path("data/hole12-lidar")
MAX_TILE=512*1024*1024
MAX_TOTAL=2*1024*1024*1024
DATUM="NAVD88 (USGS standard 3DEP 1 meter DEM collection; meters)"
DATUM_SOURCE="https://data.usgs.gov/datacatalog/data/USGS:77ae0551-c61e-4979-aedd-d797abdcde0e"
HOSTS={"prd-tnm.s3.amazonaws.com","rockyweb.usgs.gov","nationalmap.gov"}
def atomic_json(path,obj):
    tmp=path.with_suffix(".tmp")
    tmp.write_text(json.dumps(obj,indent=2)+"\n")
    tmp.replace(path)

def target(hole):
    coords=hole["geometry"]
    xs,ys=transform("EPSG:4326",f"EPSG:{CRS}",[p["lon"] for p in coords],[p["lat"] for p in coords])
    cx,cy=round((xs[0]+xs[-1])/2),round((ys[0]+ys[-1])/2)
    if not 80<=np.hypot(xs[-1]-xs[0],ys[-1]-ys[0])<=220:
        raise ValueError("Invalid mapped Hole 12")
    return (cx-SIDE/2,cy-SIDE/2,cx+SIDE/2,cy+SIDE/2),xs,ys

def project(url):
    u=urllib.parse.urlparse(url)
    if u.scheme!="https" or u.hostname not in HOSTS:
        return None
    match=re.search(r"/Elevation/1m/Projects/([^/]+)/",u.path,re.I)
    return match.group(1) if match else None

def groups(products):
    grouped={}
    for p in products:
        group=project(p["download_url"])
        if group:
            grouped.setdefault(group,[]).append(p)
    return sorted(grouped.items(),key=lambda item:max(str(p.get("publication_date") or "") for p in item[1]),reverse=True)

def download(p,cache):
    url=p["download_url"]
    name=Path(urllib.parse.urlparse(url).path).name
    destination=cache/(hashlib.sha256(url.encode()).hexdigest()[:12]+"_"+name)
    proof=destination.with_suffix(".json")
    if destination.is_file() and proof.is_file():
        record=json.loads(proof.read_text())
        if record.get("url")==url and record.get("sha256")==sha256(destination):
            print("Cached "+name,flush=True)
            return destination
    expected=p.get("size_bytes")
    expected=int(expected) if expected else None
    if expected and expected>MAX_TILE:
        raise ValueError("Tile exceeds download budget: "+name)
    temp=destination.with_suffix(".partial")
    try:
        print("Downloading "+name,flush=True)
        with urllib.request.urlopen(urllib.request.Request(url,headers={"User-Agent":"AI-Golfer terrain research"}),timeout=120) as r,temp.open("wb") as f:
            if urllib.parse.urlparse(r.geturl()).hostname not in HOSTS:
                raise ValueError("Unexpected download redirect")
            n=0
            while chunk:=r.read(1024*1024):
                n+=len(chunk)
                if n>MAX_TILE:
                    raise ValueError("Tile exceeds download budget")
                f.write(chunk)
        with rasterio.open(temp) as ds:
            if ds.count!=1 or ds.crs is None or not ds.crs.is_projected or max(ds.res)>1.01 or ds.dtypes[0] not in ("float32","float64"):
                raise ValueError("Not an original metric one-meter DEM")
        temp.replace(destination)
        atomic_json(proof,{"url":url,"sha256":sha256(destination)})
        return destination
    finally:
        temp.unlink(missing_ok=True)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--catalog-json",type=Path,help="Use a saved TNM catalog response")
    p.add_argument("--project",help="Restrict to this exact USGS project")
    a=p.parse_args()
    hole=json.loads((BASE/"hole-osm.json").read_text())
    bounds,xs,ys=target(hole)
    OUT.mkdir(parents=True,exist_ok=True)
    cache=OUT/"tiles";cache.mkdir(exist_ok=True)
    wgs=transform_bounds(f"EPSG:{CRS}","EPSG:4326",*bounds)
    url=API+"?"+urllib.parse.urlencode({"datasets":DATASET,"bbox":",".join(map(str,wgs)),"max":100,"offset":0,"outputFormat":"JSON"})
    if a.catalog_json:
        raw=json.loads(a.catalog_json.read_text())
    else:
        with urllib.request.urlopen(urllib.request.Request(url,headers={"User-Agent":"AI-Golfer terrain research"}),timeout=60) as r:
            payload=r.read(8*1024*1024+1)
        if len(payload)>8*1024*1024:
            raise ValueError("Oversized catalog response")
        raw=json.loads(payload)
    atomic_json(OUT/"catalog.json",raw)
    products=candidates(raw)
    options=groups(products)
    if a.project:
        options=[g for g in options if g[0]==a.project]
    atomic_json(OUT/"lidar-candidates.json",{"query":url,"bounds_wgs84":wgs,"products":products,"projects":[g[0] for g in options]})
    print("Original DEM projects: "+str([g[0] for g in options]),flush=True)
    dem=OUT/"lidar-terrain.tif"
    failures=[]
    used=0
    for name,items in options:
        if len(items)>8 or used+len(items)>12:
            failures.append(name+": exceeds bounded tile count")
            continue
        try:
            # Only combine products in the same USGS project.
            paths=[]
            for item in items:
                used+=1
                path=download(item,cache)
                paths.append(path)
                if sum(f.stat().st_size for f in cache.glob("*.tif"))>MAX_TOTAL:
                    raise ValueError("LiDAR cache exceeds 2 GiB; review downloaded tiles")
            stats,resolutions=local_lidar_mosaic(paths,bounds,dem)
        except (OSError,ValueError,rasterio.errors.RasterioError) as exc:
            failures.append(name+": "+str(exc))
            print(f"Project {name} rejected: {exc}",flush=True)
            continue
        course=export([dem],OUT/"course.json",name="Golden Bell — original 3DEP 1 m",vertical_datum=DATUM,spacing=SPACING)
        g=course["georeference"]
        tee=[xs[0]-g["origin_easting_m"],g["origin_northing_m"]-ys[0]]
        green=[xs[-1]-g["origin_easting_m"],g["origin_northing_m"]-ys[-1]]
        atomic_json(OUT/"viewpoint.json",{"schema_version":1,"name":"Hole 12 mapped tee","x":tee[0],"z":tee[1],"target_x":green[0],"target_z":green[1]})
        atomic_json(OUT/"hole-osm.json",hole)
        atomic_json(OUT/"provenance.json",{"terrain_mode":"original_usgs_3dep_1m","project":name,"query":url,
            "vertical_datum":DATUM,"datum_source":DATUM_SOURCE,"source_resolutions_m":resolutions,
            "sources":[{"product":item,"path":str(path),"sha256":sha256(path)} for item,path in zip(items,paths)],
            "terrain_sha256":sha256(dem),"course_sha256":sha256(OUT/"course.json"),"statistics":stats,
            "actual_spacing_m":SPACING,"bounds_projected_m":bounds,"rejected_projects":failures})
        print(f"Verified full 1 m coverage from {name}: {stats}",flush=True)
        return
    raise RuntimeError("No single original 3DEP 1 m project provided complete coverage: "+str(failures)+"; inspect lidar-candidates.json. No coarse fallback.")

if __name__=="__main__":
    main()
