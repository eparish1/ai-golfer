"""Original front-nine landscaping and three tee-to-green views per hole."""
import hashlib
import json
import math
from pathlib import Path

import numpy as np
import rasterio
from rasterio.warp import transform
from shapely.geometry import Polygon, box

from back_nine_landmarks import clubhouse_mesh,named_way
from build_hole_foliage import build_assets
from detail_back_nine import MARGIN,bearing
from export_smooth_water import terrain_sampler
from project_sunday_pins import project

REFERENCE=Path(__file__).parent/"reference/masters-2026-sunday-front-pins.json"
# Club photo captions establish terrain/hazard emphasis, not plant GPS.
# Plant pockets are relative to the final approach, in metres.
DESIGNS={
    1: ("teaolive", ((-8,-22),(14,18)), (("Right drive bunker from the corridor", -135,11,5.8),("Left greenside bunker and green",18,-23,5.1))),
    2: ("pinkdogwood", ((4,-27),(14,23)), (("Downhill par-five approach",-90,-13,6.5),("Dogwood and guarding sand",20,23,6.2))),
    3: ("peach", ((-9,23),(15,-22)), (("Approach to the perched green",-48,15,3.5),("The plateau and falloffs",13,-21,4.5))),
    4: ("crabapple", ((-55,29),(-13,26)), (("Downhill carry between sand",-70,17,6.9),("Right-side crab apples",17,25,5.5))),
    5: ("magnolia", ((5,-26),(24,25)), (("Long approach from the fairway",-77,19,5.0),("Low view across the green contours",10,-19,2.9))),
    6: ("juniper", ((-13,-22),(16,19)), (("Elevated view across the green",-55,-12,5.8),("Putting tiers and the hillside",18,-14,6.4))),
    7: ("pampas", ((-57,-25),(-26,-25)), (("Narrow pine-lined approach",-68,-14,4.5),("Bunker ring around the shallow green",16,23,6.5))),
    8: ("jasmine", ((-31,20),(19,-24)), (("Uphill third-shot approach",-68,13,4.0),("Mounds from behind the green",28,-14,7.0))),
    9: ("cherry", ((-16,27),(19,23)), (("Uphill approach below the clubhouse",-62,17,5.5),("Deep left bunkers and clubhouse ridge",15,-24,6.5))),
}


def attach_sunday(layout,features):
    sheet=json.loads(REFERENCE.read_text())
    for hole,pin in zip(layout["holes"],project(layout,features,sheet),strict=True):
        hole["sunday_pin_delta_cm"]=[*pin["delta_cm"],0.]


def front_landmarks(osm,m,sample):
    g=m["georeference"]
    w,h=m["extent_cm"]
    result=[]
    for identifier,match,label,style in (
            (871993726,"clubhouse","Clubhouse backdrop","clubhouse"),
            (931236815,"eisenhower","Eisenhower Cabin","cabin")):
        way=named_way(osm,identifier,match)
        pts=way["geometry"]
        x,y=transform("EPSG:4326",g["crs_wkt"],[p["lon"] for p in pts],[p["lat"] for p in pts])
        p=Polygon([(100*(a-g["origin_easting_m"]),100*(g["origin_northing_m"]-b)) for a,b in zip(x,y)])
        if not p.is_valid or not box(-w/2+600,-h/2+600,w/2-600,h/2-600).covers(p):
            raise ValueError(f"Front-nine crop does not safely contain {label}")
        z=float(sample(*p.representative_point().coords[0]))
        asset=clubhouse_mesh(p,z,f"OSM way {identifier}: footprint; original stylized exterior",cabin=style=="cabin")
        asset["name"]=label
        asset["kind"]=style
        result.append(asset)
    return result


def generate(m,rgb,sample,occupied):
    w,h=m["surface_extent_cm"]
    ex,ey=np.asarray(m["extent_cm"])*.5
    nr,nc=rgb.shape[:2]
    def inside(p):return abs(p[0])<ex-200 and abs(p[1])<ey-200
    def margin(p):
        row,col=int((p[1]/h+.5)*nr),int((p[0]/w+.5)*nc)
        return inside(p) and 0<=row<nr and 0<=col<nc and tuple(rgb[row,col]) in MARGIN
    def camera(n,i,label,p,target,lift):
        if not inside(p) or not inside(target):raise ValueError(f"No. {n} camera outside the crop")
        z=float(sample(*p))+100*lift
        axis=target-p
        return dict(tag=n*10+i,name=f"No. {n}: {label}",location_cm=[*p,z],
                    yaw_deg=math.degrees(math.atan2(axis[1],axis[0])),
                    pitch_deg=math.degrees(math.atan2(float(sample(*target))+80-z,np.linalg.norm(axis))),
                    horizontal_fov_deg=70 if i==0 else 66)
    ring=np.column_stack((np.cos(np.arange(16)*math.tau/16),np.sin(np.arange(16)*math.tau/16)))
    plants=[]; views=[]
    for hole in m["holes"]:
        n=hole["number"]
        role,pockets,cameras=DESIGNS[n]
        route=np.asarray(hole["centerline_cm"])[:,:2]
        g=route[-1]; f=bearing(route); r=np.array([-f[1],f[0]])
        rng=np.random.default_rng(5540+n)
        tree=role in ("pinkdogwood","peach","crabapple","magnolia","juniper")
        lo,hi=(3.5,6.2) if tree else (1.0,1.9)
        if role=="pampas":lo,hi=1.04,1.68
        before=len(plants)
        for along,right in pockets:
            anchor=g+100*(along*f+right*r)
            placed=0
            for _ in range(360):
                jitter=rng.normal(0.,420.,2)
                if np.linalg.norm(jitter)>1000.:continue
                point=anchor+jitter
                size=100*rng.uniform(lo,hi)
                radius=max(105.,.44*size)
                if not all(margin(q) for q in np.vstack((point,point+radius*ring))):continue
                if np.any(np.linalg.norm(occupied-point,axis=1)<radius+78):continue
                if any(np.linalg.norm(point-x["location_cm"][:2])<radius+max(105.,.44*x["height_cm"])+42. for x in plants):continue
                plants.append(dict(hole=n,role=role,height_cm=round(size,2),location_cm=[*point,float(sample(*point))]))
                placed+=1
                if placed==(5 if tree else 10):break
        if len(plants)==before:raise ValueError(f"No safe planting margin at hole {n}")
        views.append(camera(n,0,hole["name"]+" tee",route[0],route[1],1.72))
        for i,(label,along,right,z) in enumerate(cameras,1):
            views.append(camera(n,i,label,g+100*(along*f+right*r),g,z))
    return plants,views


def export_front(manifest,osm):
    manifest=Path(manifest)
    m=json.loads(manifest.read_text())
    raw=(manifest.parent/m["heightmap_raw"]).read_bytes()
    terrain=terrain_sampler(m,raw)
    with rasterio.open(manifest.parent/m["surface_texture"]) as raster:
        rgb=raster.read().transpose(1,2,0)
    occupied=np.array([p["location_cm"][:2] for p in json.loads((manifest.parent/m["trees"]).read_text())]).reshape(-1,2)
    plants,views=generate(m,rgb,terrain,occupied)
    landmarks=front_landmarks(osm,m,terrain)
    assets=manifest.parent/"front-hole-details"
    def write(file,data):
        tmp=file.with_suffix(".tmp")
        tmp.write_text(json.dumps(data,allow_nan=False,separators=(",",":"))+"\n")
        tmp.replace(file)
    write(assets/"assets.json",{"schema_version":1,"assets":build_assets(assets,tuple(v[0] for v in DESIGNS.values()))})
    summary=[dict(hole=n,plant_count=sum(p["hole"]==n for p in plants),views=3,
                  reference=f"https://shop.masters.com/details.aspx?cat=24&pn=MSTRI{82+n:03d}") for n in DESIGNS]
    write(manifest.parent/"front-nine-detail.json",dict(schema_version=1,revision="front_detail_v1",
        layout_sha256=hashlib.sha256(manifest.read_bytes()).hexdigest(),
        height_sha256=hashlib.sha256(raw).hexdigest(),plants=plants,views=views,landmarks=landmarks,summary=summary))
    return dict(holes=summary,landmarks=[x["name"] for x in landmarks],placed_plants=len(plants))
