"""Vector-derived signed-distance masks, separate from terrain and gameplay rasters."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import numpy as np
import rasterio
from rasterio.features import rasterize
from rasterio.transform import from_bounds
from rasterio.warp import transform_geom
from affine import Affine
import shapely
from shapely.geometry import shape
from surface_map import PALETTE

BAND=.65 # metres; encoded zero crossing is the actual mapped boundary
CHANNELS=(("bunker","woodland","water"),("fairway","green","path"))

def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def dimensions(w,h):
    def axis(v):
        return min(8192, max(256, 2**math.ceil(math.log2(v/.25))))
    cols,rows=axis(w),axis(h)
    while cols*rows>32*1024*1024:
        if cols>=rows: cols//=2
        else: rows//=2
    return cols,rows

def encode_distance(distance,inside):
    return np.rint(255*np.clip(.5+np.where(inside,distance,-distance)/(2*BAND),0,1)).astype(np.uint8)

def export(manifest,features):
    manifest,features=Path(manifest),Path(features)
    m=json.loads(manifest.read_text())
    f=json.loads(features.read_text())
    root=manifest.parent
    dest=root/"visual_v1"
    dest.mkdir(exist_ok=True)
    meta=dest/"manifest.json"
    w,h=(x/100 for x in m["surface_extent_cm"])
    cols,rows=dimensions(w,h)
    geo=m["georeference"]
    x,y=geo["origin_easting_m"],geo["origin_northing_m"]
    transform=from_bounds(x-w/2,y-h/2,x+w/2,y+h/2,cols,rows)
    identity={"schema_version":1,"layout_sha256":digest(manifest),"features_sha256":digest(features),
              "size":[cols,rows],"spacing_m":[w/cols,h/rows],"band_m":BAND}
    filenames=("non_turf.png","turf.png")
    if meta.is_file():
        old=json.loads(meta.read_text())
        if all(old.get(k)==v for k,v in identity.items()) and all((dest/n).is_file() and old.get("files",{}).get(n)==digest(dest/n) for n in filenames):
            print("Using cached vector visual masks",flush=True);return
    grouped={k:[] for k in PALETTE}
    for feature in f["features"]:
        role=feature["properties"]["surface"]
        if role not in grouped: continue
        geom=shapely.make_valid(shape(transform_geom("EPSG:4326",geo["crs_wkt"],feature["geometry"])))
        if not geom.is_empty: grouped[role].append(geom)
    # Preserve the same priority as the gameplay raster, but use vector edges.
    covered=shapely.GeometryCollection()
    effective={}
    for role in reversed(list(PALETTE)):
        merged=shapely.union_all(grouped[role])
        effective[role]=merged.difference(covered)
        covered=covered.union(merged)
    effective["fairway"]=effective["fairway"].union(effective["tee"])
    for filename,names in zip(filenames,CHANNELS):
        target=dest/filename
        temp=dest/(filename+".tmp.png")
        with rasterio.open(temp,"w",driver="PNG",width=cols,height=rows,count=3,dtype="uint8") as ds:
            for channel,role in enumerate(names,1):
                geom=effective[role]
                if geom.is_empty:
                    if role!="path": raise ValueError("Missing mapped surface: "+role)
                    ds.write(np.zeros((rows,cols),dtype=np.uint8),channel)
                    continue
                boundary=geom.boundary
                segments=[]
                for line in shapely.get_parts(boundary):
                    coordinates=shapely.get_coordinates(line)
                    if len(coordinates)>1:
                        segments.extend(shapely.linestrings(np.stack([coordinates[:-1],coordinates[1:]],axis=1)))
                tree=shapely.STRtree(segments)
                # Only evaluate exact vector distances for pixels near an edge.
                near=boundary.buffer(BAND+max(w/cols,h/rows))
                for row in range(0,rows,256):
                    nr=min(256,rows-row)
                    tx=transform*Affine.translation(0,row)
                    inside=rasterize([(geom,1)],out_shape=(nr,cols),transform=tx,dtype="uint8").astype(bool)
                    close=rasterize([(near,1)],out_shape=(nr,cols),transform=tx,dtype="uint8",all_touched=True).astype(bool)
                    result=inside.astype(np.uint8)*255
                    iy,ix=np.nonzero(close)
                    if len(ix):
                        px=tx.c+(ix+.5)*tx.a
                        py=tx.f+(iy+.5)*tx.e
                        indices,distances=tree.query_nearest(shapely.points(px,py),all_matches=False,return_distance=True)
                        distance=np.empty(len(ix),dtype=float)
                        distance[indices[0]]=distances
                        result[iy,ix]=encode_distance(distance,inside[iy,ix])
                    ds.write(result,channel,window=rasterio.windows.Window(0,row,cols,nr))
                print("Vector distance field:",role,flush=True)
        temp.replace(target)
    identity["files"]={n:digest(dest/n) for n in filenames}
    tmp=meta.with_suffix(".tmp")
    tmp.write_text(json.dumps(identity,indent=2)+"\n")
    tmp.replace(meta)
    print(f"Visual masks: {cols} x {rows}, {w/cols:.3f} x {h/rows:.3f} m; exact vector distances near edges",flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("manifest")
    p.add_argument("features")
    a=p.parse_args()
    export(a.manifest,a.features)
