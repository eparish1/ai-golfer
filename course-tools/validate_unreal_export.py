"""Offline validation of a generated Unreal landscape bundle."""
import argparse
import json
import math
from pathlib import Path
import numpy as np
import rasterio


def validate(path):
    path=Path(path)
    m=json.loads(path.read_text())
    root=path.parent
    def require(condition,message):
        if not condition:
            raise ValueError(message)
    def file(key):
        name=m.get(key)
        require(isinstance(name,str) and Path(name).name==name,"Invalid path: "+key)
        p=root/name
        require(p.is_file(),"Missing "+str(p))
        return p
    require(m.get("schema_version")==1,"Unsupported manifest schema")
    landscape_size=m["size"]
    require(landscape_size in (253,505,1009,2017),"Unsupported landscape size")
    scale=np.asarray(m["scale"],dtype=float)
    extent=np.asarray(m["extent_cm"],dtype=float)
    require(scale.shape==(3,) and np.isfinite(scale).all() and np.all(scale>0),"Invalid scale")
    require(extent.shape==(2,) and np.allclose(extent,scale[:2]*(landscape_size-1)),"Landscape scale/extent mismatch")
    raw=file("heightmap_raw")
    require(raw.stat().st_size==2*landscape_size*landscape_size,"Incorrect R16 file size")
    with rasterio.open(file("heightmap")) as ds:
        require(ds.count==1 and ds.shape==(landscape_size,landscape_size) and ds.dtypes[0]=="uint16","Invalid height PNG format")
        h=ds.read(1)
    require(np.array_equal(h,np.fromfile(raw,dtype="<u2").reshape(landscape_size,landscape_size)),"Height PNG and R16 disagree")
    with rasterio.open(file("surface_texture")) as ds:
        require(ds.count==3 and ds.dtypes[0]=="uint8","Invalid surface texture")
        shape=ds.shape
    for name in ("mask_non_turf.png","mask_turf.png"):
        require(name in m["material_masks"],"Missing material mask "+name)
        with rasterio.open(root/name) as ds:
            require(ds.count==3 and ds.shape==shape and ds.dtypes[0]=="uint8","Invalid mask shape or format")
            require(np.isin(ds.read(),[0,255]).all(),"Nonbinary material mask")
    require(m["material_masks"].get("mask_detail.png")==["wet_bank","green_collar","bunker_lip"],"Missing visual transition masks")
    with rasterio.open(root/"mask_detail.png") as ds:
        require(ds.count==3 and ds.shape==shape and ds.dtypes[0]=="uint8","Invalid transition mask")
    if m.get("lighting"):
        light=m["lighting"]
        require(8<=light["altitude_deg"]<=90 and 0<=light["azimuth_deg"]<360 and
                math.isfinite(light["light_yaw_deg"]) and math.isclose(light["light_pitch_deg"],-light["altitude_deg"]) and
                0<light["intensity_lux"]<=150000,"Invalid daylight preset")
    start=m["player_start"]
    def location(v):
        v=np.asarray(v,dtype=float)
        return v.shape==(3,) and np.isfinite(v).all() and np.all(np.abs(v[:2])<=extent/2+.01)
    require(location(start["location_cm"]) and math.isfinite(start["yaw_deg"]),"Invalid tee position")
    trees=json.loads(file("trees").read_text())
    require(len(trees)<=10000,"Too many trees")
    for t in trees:
        require(location(t["location_cm"]) and 100<=t["height_cm"]<=5000,"Invalid tree placement")
    if m.get("planting"):
        shrubs=json.loads(file("planting").read_text())
        require(len(shrubs)<=2000,"Too many shrubs")
        for p in shrubs:
            require(location(p["location_cm"]) and 50<=p["height_cm"]<=300 and p["role"] in ("azalea_pink","azalea_white","azalea_magenta"),"Invalid shrub placement")
    if m.get("bridge"):
        b=json.loads(file("bridge").read_text())
        v=np.asarray(b["vertices_cm"],dtype=float)
        normals=np.asarray(b["normals"],dtype=float)
        uv=np.asarray(b["uv"],dtype=float)
        t=np.asarray(b["triangles"])
        require(location(b["center_cm"]) and math.isfinite(b["yaw_deg"]),"Invalid bridge pose")
        require(v.ndim==2 and v.shape[1]==3 and 0<len(v)<=50000,"Invalid bridge vertices")
        require(normals.shape==v.shape and uv.shape==(len(v),2) and np.isfinite(v).all()
                and np.isfinite(normals).all() and np.isfinite(uv).all(),"Invalid bridge normals or UVs")
        require(t.ndim==1 and t.dtype.kind in "iu" and 0<len(t)<=150000 and len(t)%3==0
                and t.min()>=0 and t.max()<len(v),"Invalid bridge indices")
        split=b["stone_index_count"]
        require(isinstance(split,int) and 0<split<len(t) and split%3==0 and b["deck_triangle_count"]==len(t)-split,"Invalid bridge material sections")
        require(np.allclose(np.linalg.norm(normals,axis=1),1,atol=1e-5),"Invalid unit bridge normals")
        require(np.all(normals[t[split:],2]>0),"Bridge deck normals must face up")
    for camera in m.get("reference_cameras",[]):
        require(location(camera["location_cm"]) and math.isfinite(camera["yaw_deg"])
                and math.isfinite(camera["pitch_deg"]) and 20<=camera["horizontal_fov_deg"]<=120,"Invalid reference camera")
    water=json.loads(file("water").read_text())
    require(water["schema_version"]==1,"Invalid water schema")
    seen=set()
    for b in water["bodies"]:
        require(b["id"] not in seen,"Duplicate water body")
        seen.add(b["id"])
        v=np.asarray(b["vertices_cm"],dtype=float)
        t=np.asarray(b["triangles"])
        require(v.ndim==2 and v.shape[1]==3 and 0<len(v)<=810000,"Invalid water vertices")
        require(np.isfinite(v).all() and np.all(np.abs(v[:,:2])<=extent/2+.01),"Water outside terrain")
        require(np.allclose(v[:,2],b["level_cm"],rtol=0,atol=.001),"Nonplanar water body")
        require(t.ndim==1 and 0<len(t)<=1200000 and len(t)%3==0 and t.dtype.kind in "iu","Invalid water indices")
        require(t.min()>=0 and t.max()<len(v),"Water index out of range")
    return {"size":landscape_size,"terrain_extent_m":(extent/100).tolist(),"trees":len(trees),"water_bodies":len(seen)}


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("manifest",type=Path)
    a=p.parse_args()
    print(json.dumps(validate(a.manifest),indent=2))
