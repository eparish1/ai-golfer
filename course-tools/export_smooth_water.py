"""Export polygon-conforming water for an existing landscape; never write terrain."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import numpy as np
import shapely
from shapely.geometry import shape, box
from shapely.affinity import affine_transform
from rasterio.warp import transform_geom

def polygons(g):
    if g.geom_type=="Polygon" and not g.is_empty:
        yield g
    elif hasattr(g,"geoms"):
        for part in g.geoms:
            yield from polygons(part)

def triangulate(poly,level):
    vertices,indices,keys=[],[],{}
    triangles=shapely.constrained_delaunay_triangles(poly)
    area=sum(t.area for t in triangles.geoms)
    if not math.isclose(area,poly.area,rel_tol=1e-7,abs_tol=1e-4):
        raise ValueError("Water triangulation area mismatch")
    for tri in triangles.geoms:
        pts=list(tri.exterior.coords)[:-1]
        if len(pts)!=3 or tri.area<=0:
            raise ValueError("Invalid water triangle")
        a,b,c=pts
        cross=(b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])
        if cross>0:
            pts=[a,c,b]
        for xy in pts:
            if xy not in keys:
                keys[xy]=len(vertices)
                vertices.append([*xy,level])
            indices.append(keys[xy])
    if not indices or len(indices)>1200000 or len(vertices)>810000:
        raise ValueError("Invalid water geometry size")
    return vertices,indices

def terrain_sampler(m,payload):
    n=int(m["size"])
    sx,sy,sz=map(float,m["scale"])
    ex,ey=map(float,m["extent_cm"])
    if n<2 or len(payload)!=2*n*n or min(sx,sy,sz)<=0:
        raise ValueError("Invalid existing landscape")
    if not (math.isclose(ex,sx*(n-1),rel_tol=1e-8) and math.isclose(ey,sy*(n-1),rel_tol=1e-8)):
        raise ValueError("Landscape extent mismatch")
    z=(np.frombuffer(payload,dtype="<u2").astype(float).reshape(n,n)-32768)*sz/128
    def sample(x,y):
        gx=np.clip(np.asarray(x)/sx+(n-1)/2,0,n-1)
        gy=np.clip(np.asarray(y)/sy+(n-1)/2,0,n-1)
        i=np.minimum(gx.astype(int),n-2)
        j=np.minimum(gy.astype(int),n-2)
        u,v=gx-i,gy-j
        return (1-v)*((1-u)*z[j,i]+u*z[j,i+1])+v*((1-u)*z[j+1,i]+u*z[j+1,i+1])
    return sample

def build(m,features,sample,offset=0.,levels=None):
    if not math.isfinite(offset) or abs(offset)>100:
        raise ValueError("Water offset must be within +/-100 cm")
    geo=m["georeference"]
    ex,ey=m["extent_cm"]
    domain=box(-ex/2,-ey/2,ex/2,ey/2)
    shapes=[]
    for feature in features["features"]:
        if feature.get("properties",{}).get("surface")!="water":
            continue
        projected=shape(transform_geom("EPSG:4326",geo["crs_wkt"],feature["geometry"]))
        local=affine_transform(projected,[100,0,0,-100,-100*geo["origin_easting_m"],100*geo["origin_northing_m"]])
        shapes.extend(polygons(shapely.make_valid(local).intersection(domain)))
    if not shapes:
        raise ValueError("No mapped water polygons in landscape")
    parts=sorted(polygons(shapely.union_all(shapes)),key=lambda p:p.bounds)
    levels=levels or {}
    bodies=[]
    for poly in parts:
        if poly.area<10000:  # one square meter
            continue
        name=f"polygon_{len(bodies):03d}"
        xmin,ymin,xmax,ymax=poly.bounds
        step=max(50.,math.sqrt((xmax-xmin)*(ymax-ymin)/250000))
        x,y=np.meshgrid(np.arange(xmin+step/2,xmax,step),np.arange(ymin+step/2,ymax,step))
        inside=shapely.contains_xy(poly,x,y)
        if not inside.any():
            p=poly.representative_point()
            h=np.atleast_1d(sample(p.x,p.y))
        else:
            h=sample(x[inside],y[inside])
        level=float(levels.get(name,np.percentile(h,75)+12+offset))
        if not np.isfinite(h).all() or not math.isfinite(level):
            raise ValueError("Invalid sampled water elevations")
        vertices,indices=triangulate(poly,level)
        exposed=float(np.mean(h<level))
        bodies.append({"id":name,"level_cm":level,"area_m2":poly.area/10000,
            "visible_center_fraction":exposed,"vertices_cm":vertices,"triangles":indices,
            "level_source":"override" if name in levels else "DEM 75th percentile + 12 cm + offset"})
    if set(levels)-{b["id"] for b in bodies} or not bodies:
        raise ValueError("Unknown water level ID or empty water export")
    return bodies

def export(manifest,features,offset=0.,levels=None):
    manifest=Path(manifest).resolve()
    raw_manifest=manifest.read_bytes()
    m=json.loads(raw_manifest)
    if m.get("schema_version")!=1 or m.get("units")!="cm":
        raise ValueError("Expected Unreal landscape manifest")
    raw=(manifest.parent/m["heightmap_raw"]).resolve()
    if not raw.is_relative_to(manifest.parent):
        raise ValueError("Heightfield outside manifest directory")
    payload=raw.read_bytes()
    bodies=build(m,json.loads(Path(features).read_text()),terrain_sampler(m,payload),offset,levels)
    out=manifest.parent/"water-smooth-install.json"
    result={"schema_version":1,"manifest_sha256":hashlib.sha256(raw_manifest).hexdigest(),
        "heightfield_sha256":hashlib.sha256(payload).hexdigest(),"bodies":bodies,
        "limitations":"Original mapped polygon boundaries; estimated levels; no terrain carving."}
    tmp=out.with_suffix(".tmp")
    tmp.write_text(json.dumps(result,separators=(",",":")))
    tmp.replace(out)
    for b in bodies:
        print(f"{b['id']}: {b['area_m2']:.1f} m2, level {b['level_cm']:.1f} cm, estimated exposed {b['visible_center_fraction']:.1%}, {len(b['triangles'])//3} triangles")
    print("Wrote "+str(out))
    return result

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--manifest",type=Path,default=Path("data/unreal/hole12/landscape.json"))
    p.add_argument("--features",type=Path,default=Path("data/hole12/features.geojson"))
    p.add_argument("--offset-cm",type=float,default=0.)
    p.add_argument("--levels",type=Path,help="Optional JSON mapping polygon IDs to absolute local cm")
    a=p.parse_args()
    export(a.manifest,a.features,a.offset_cm,json.loads(a.levels.read_text()) if a.levels else None)
