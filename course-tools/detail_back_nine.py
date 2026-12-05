"""Bake an additive, source-bound art pass for Augusta holes 11–18."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import numpy as np
import rasterio

from back_nine_landmarks import landmarks
from build_azalea_meshes import COLORS, REVISION as BLOOM, shrub
from build_hole_foliage import build_assets
from build_turf_meshes import glb
from export_smooth_water import terrain_sampler
from surface_map import PALETTE

# Planting pockets in metres from the green in approach-relative coordinates.
# These are art-directed, not OSM tree observations. Negative side is left.
PLANTS = {
    11: (("dogwood",30,7,4,3.8,5.6), ("dogwood",9,-23,3,4.0,6.0)),
    12: (("goldenbell",15,-12,13,.95,1.55), ("goldenbell",21,5,9,1.,1.55),
         ("dogwood",12,29,4,3.5,5.6)),
    13: (("azalea_white",12,-22,10,.65,1.25), ("azalea_magenta",26,-4,13,.7,1.35),
         ("dogwood",19,20,3,4.0,5.7)),
    14: (("chinesefir",17,29,5,4.2,7.3), ("chinesefir",7,-23,4,4.8,8.2)),
    15: (("firethorn",30,36,14,.85,1.55), ("firethorn",36,37,10,.8,1.45)),
    16: (("redbud",15,18,5,3.1,5.3), ("redbud",24,4,4,3.3,5.8),
         ("dogwood",28,30,3,4.,6.2)),
    17: (("nandina",32,-7,15,.65,1.25), ("nandina",21,-32,12,.65,1.2)),
    18: (("holly",20,17,10,1.15,2.0), ("holly",23,-12,11,1.1,1.8)),
}
# Reference for hole name and feature emphasis, not licensed photo textures.
REFS={11:"MSTRI093",12:"MSTRI094",13:"MSTRI096",14:"MSTRI097",
      15:"MSTRI098",16:"MSTRI099",17:"MSTRI100",18:"MSTRI101"}
CAMERAS = {
    11: ("Pond-left approach", -66, 17, 6.8, 63, "Green to Rae's Creek", 18, 23, 8.5, 68),
    12: ("Across Rae's Creek", -67, 24, 6.2, 68, "Golden Bell green", 14, 22, 5.0, 68),
    13: ("Creek-front approach", -45, 14, 4.8, 66, "Azalea bank and rear bunkers", 22, 25, 6.3, 69),
    14: ("Low look at green contours", -30, 7, 1.7, 65, "Chinese Fir green from behind", 25, -8, 6.2, 69),
    15: ("Pond carry", -77, 15, 5.6, 66, "Firethorn from the far bank", 16, 22, 5.6, 72),
    16: ("Pond and three bunkers", -69, 26, 7.6, 67, "Redbud green looking back", 24, 11, 8.8, 70),
    17: ("Nandina approach", -48, 12, 5.5, 64, "Two greenside bunkers", 10, -25, 7.5, 67),
    18: ("Climb to the clubhouse", -74, 10, 6.8, 62, "Holly green looking downhill", 23, -17, 7.6, 67),
}
MARGIN={PALETTE["woodland"],PALETTE["rough"]}


def bearing(route):
    green=route[-1]
    for p in route[-2::-1]:
        delta=green-p
        distance=np.linalg.norm(delta)
        if distance>1000.:
            return delta/distance
    raise ValueError("Route too short to establish approach bearing")


def generate_holes(m, rgb, sample, occupied, geometry):
    w,h=m["surface_extent_cm"]
    ex,ey=np.array(m["extent_cm"])*.5
    height,width=rgb.shape[:2]
    def classify(x,y):
        u,v=(x/w+.5),(y/h+.5)
        if 0<=u<1 and 0<=v<1:
            return tuple(rgb[int(v*height),int(u*width)])
        return None
    def inside(p):
        return abs(p[0])<ex-200. and abs(p[1])<ey-200.
    if {h["number"] for h in m["holes"]}!=set(range(10,19)):
        raise ValueError("Back-nine detail requires all nine numbered holes")
    def view(hole,index,label,point,aim,lift,fov,aim_lift=1.):
        if not inside(point) or not inside(aim):
            raise ValueError(f"Camera {hole} {label} outside terrain")
        z=float(sample(*point))+100*lift
        axis=aim-point
        pitch=math.degrees(math.atan2(float(sample(*aim))+100*aim_lift-z,np.linalg.norm(axis)))
        return {"tag": hole*10+index, "name":f"No. {hole}: {label}",
                "location_cm":[*map(float,point),z], "pitch_deg":pitch,
                "yaw_deg": math.degrees(math.atan2(axis[1],axis[0])),
                "horizontal_fov_deg":fov}
    plants=[];views=[]
    clubhouse=np.array(next(a["center_cm"][:2] for a in geometry if a["kind"]=="clubhouse"))
    for hole in sorted(m["holes"],key=lambda p:p["number"]):
        number=hole["number"]
        if number==10: continue
        route=np.array(hole["centerline_cm"],float)[:,:2]
        green=route[-1]
        forward=bearing(route); right=np.array([-forward[1],forward[0]])
        biome=PLANTS[number]
        rnd=np.random.default_rng(number+8172)
        trunks=occupied[np.sum((occupied-green)**2,axis=1)<7500.**2]
        plants_old=len(plants)
        for role,along,side,count,min_h,max_h in biome:
            anchor=green+100*(along*forward+side*right)
            scale=390. if max_h>3 else 300.
            for _ in range(215):
                a,b=rnd.normal(0,scale,2)
                p=anchor+a*forward+b*right
                if not inside(p) or np.hypot(a,b)>scale*2.4:
                    continue
                height_m=rnd.uniform(min_h,max_h)
                radius=max(95.,height_m*43)
                if np.any(np.sum((trunks-p)**2,axis=1)<(radius+70.)**2):
                    continue
                if any(np.linalg.norm(p-other["location_cm"][:2])<radius+max(95.,other["height_cm"]*.43)+25.
                       for other in plants):
                    continue
                if any(classify(*(p+radius*np.array([np.cos(t),np.sin(t)]))) not in MARGIN
                    for t in np.arange(12)*np.pi/6) or classify(*p) not in MARGIN:
                    continue
                plants.append({"hole":number,"role":role,"location_cm":[*map(float,p),float(sample(*p))],
                               "height_cm":round(float(height_m)*100.,1)})
                count-=1
                if count==0:break
        if plants_old==len(plants):
            raise ValueError(f"No eligible detail vegetation for hole {number}")
        views.append(view(number,0,hole["name"]+" tee",route[0],route[1],1.72,73))
        names_and_positions=CAMERAS[number]
        for i in (0,1):
            label,along,side,lift,fov=names_and_positions[5*i:5*i+5]
            point=green+100*(along*forward+side*right)
            aim=(route[0] if number==16 else route[-2]) if number in (16,18) and i==1 else green
            if number==18 and i==0:
                aim=green*.84+clubhouse*.16
            views.append(view(number,i+1,label,point,aim,lift,fov))
    return plants,views


def export_detail(manifest, osm_path):
    manifest=Path(manifest); folder=manifest.parent
    m=json.loads(manifest.read_text())
    if m.get("course_id")!="augusta-back-nine":
        raise ValueError("Hole details require an Augusta back-nine map")
    raw=(folder/m["heightmap_raw"]).read_bytes()
    sample=terrain_sampler(m,raw)
    osm=json.loads(Path(osm_path).read_text())
    geometry=landmarks(osm,m,sample)
    with rasterio.open(folder/m["surface_texture"]) as f:
        rgb=f.read().transpose(1,2,0)
    occupied=[]
    for key in ("trees","planting"):
        if m.get(key):
            occupied.extend(x["location_cm"][:2] for x in json.loads((folder/m[key]).read_text()))
    if (folder/"camellia-detail.json").is_file():
        patch=json.loads((folder/"camellia-detail.json").read_text())
        occupied.extend(x["location_cm"][:2] for x in patch["plants"])
    plants,views=generate_holes(m,rgb,sample,np.asarray(occupied,dtype=float).reshape(-1,2),geometry)
    assets=folder/"hole-details"
    entries=build_assets(assets)
    for role in sorted({p["role"] for p in plants}&set(COLORS)):
        path=assets/(role+"_"+BLOOM+".glb")
        geo=shrub(role);glb(path,geo)
        entries.append({"role":role,"file":path.name,"asset_revision":BLOOM,
            "sha256":hashlib.sha256(path.read_bytes()).hexdigest(),"flower_mesh":True,"generate_lods":True,
            "source_url":"https://github.com/eparish1/ai-golfer","license":"Original game geometry",
            "triangle_count":len(geo[-1])})
    report=[{"hole":i,"plant_count":sum(p["hole"]==i for p in plants),"views":3,
             "reference":"https://shop.masters.com/details.aspx?cat=24&pn="+REFS[i]} for i in REFS]
    def write(path,obj):
        temp=path.with_suffix(path.suffix+".tmp")
        temp.write_text(json.dumps(obj,allow_nan=False,separators=(",",":"))+"\n")
        temp.replace(path)
    write(assets/"assets.json",{"schema_version":1,"assets":entries})
    write(folder/"back-nine-detail.json",{
        "schema_version":1,"revision":"hole_detail_v1",
        "layout_sha256":hashlib.sha256(manifest.read_bytes()).hexdigest(),
        "height_sha256":hashlib.sha256(raw).hexdigest(),
        "plants":plants,"views":views,"landmarks":geometry,"summary":report})
    return {"holes":report,"landmarks":[g["name"] for g in geometry],"placed_plants":len(plants)}


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("manifest",type=Path)
    p.add_argument("osm",type=Path)
    args=p.parse_args()
    print(json.dumps(export_detail(args.manifest,args.osm),indent=2))
