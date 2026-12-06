"""Register the 2026 illustrated spectator map to the baked Augusta export."""
import argparse
import hashlib
import json
import math
from pathlib import Path

import numpy as np
import rasterio

from export_smooth_water import terrain_sampler
from grandstand_mesh import ROW_DEPTH, ROW_RISE, mesh
from surface_map import PALETTE

SOURCE=Path(__file__).parent/"reference/masters-2026-observation-stands.json"
FRONT_SOURCE=SOURCE.with_name("masters-2026-front-observation-stands.json")


def map_registration(source, holes):
    pixels=np.asarray(source["green_control_pixels"],dtype=float)
    grounds=np.array([p["green_cm"][:2] for p in holes],dtype=float)/100
    if pixels.shape!=(9,2) or grounds.shape!=pixels.shape:
        raise ValueError("Observation map registration requires all nine greens")
    coords=np.column_stack((pixels,np.ones(len(pixels))))
    transform,_,_,_=np.linalg.lstsq(coords,grounds,rcond=None)
    err=np.linalg.norm(coords@transform-grounds,axis=1)
    if err.max()>13:
        raise ValueError("Illustrated spectator map does not align with this layout")
    return transform,err


def find_site(source, anchor, aim, permitted, elevation, obstacles):
    """Keep the stand in its researched zone, outside the playable surfaces."""
    # Use a physically smaller stand if protective margins demand it.
    obstacles=obstacles[np.linalg.norm(obstacles-anchor,axis=1)<55.]
    nearby=[(np.array([x,y],float),x*x+y*y) for x in np.arange(-source["search_m"],source["search_m"]+.1,1.0)
            for y in np.arange(-source["search_m"],source["search_m"]+.1,1.0)
            if x*x+y*y<=source["search_m"]**2]
    nearby.sort(key=lambda d:d[1])
    for reduction in (1., .88, .78, .67):
        width=max(10.,source["width_m"]*reduction)
        rows=max(4,round(source["rows"]*reduction))
        depth=rows*ROW_DEPTH
        gx,gy=np.meshgrid(np.linspace(-depth/2-1.35,depth/2+1.35,math.ceil(depth+3)*2),
                          np.linspace(-width/2-2.1,width/2+2.1,math.ceil(width+5)*2))
        probes=np.stack((gx,gy),axis=-1).reshape(-1,2)
        best=None
        for disp,dist2 in nearby:
            c=anchor+disp
            if best and dist2>best[0]:break
            if not permitted(c.reshape(1,2)).all() or np.linalg.norm(aim-c)<8.:
                continue
            base=math.atan2(aim[1]-c[1],aim[0]-c[0])
            for angle in (0,15,-15,30,-30,43,-43):
                yaw=base+math.radians(angle)
                rot=np.array([[math.cos(yaw),math.sin(yaw)],[-math.sin(yaw),math.cos(yaw)]])
                points=c+probes@rot
                if not permitted(points).all():
                    continue
                trunks=(obstacles-c)@rot.T
                if np.any((np.abs(trunks[:,0])<depth/2+1.) & (np.abs(trunks[:,1])<width/2+1.)):
                    continue
                z=elevation(points); relief=float(z.max()-z.min())
                if relief>4.2:continue
                # Favor closer anchors and keep the front low without burying benches.
                cost=dist2+(angle*.09)**2+(3.*relief)**2
                if best is None or cost<best[0]:
                    best=(cost,c,yaw,rot,z,width,rows,math.sqrt(dist2))
        if best:
            _,c,yaw,rot,z,width,rows,offset=best
            return c,yaw,rot,width,rows,offset,float(z.max())
    raise ValueError(f"No safe fit in observation zone {source['id']}")


def search_all(layout, source, permitted, elevation, trees):
    holes={h["number"]:h for h in layout["holes"]}
    transform,err=map_registration(source,layout["holes"])
    stands=[]; forbidden=[]
    for site in source["sites"]:
        anchor=np.array([*site["pixel"],1.])@transform
        if "photo_controls" in site:
            p,q=site["photo_controls"]
            a,b=(complex(*np.array(holes[t[2]]["green_cm"][:2])/100.) for t in (p,q))
            at=a+(complex(*site["photo_pixel"])-complex(*p[:2]))*(b-a)/(complex(*q[:2])-complex(*p[:2]))
            anchor=np.array([at.real,at.imag])
        number,goal=site["aim"]
        a=holes[number]["green_cm"] if goal=="green" else holes[number]["tee"]["location_cm"]
        aim=np.array(a[:2])/100
        def permit(p):
            ok=permitted(p)
            for center,rot,d,w in forbidden:
                local=(p-center)@rot.T
                ok &= (np.abs(local[:,0])>d/2+1.05) | (np.abs(local[:,1])>w/2+1.05)
            return ok
        c,yaw,rot,width,rows,offset,max_z=find_site(site,anchor,aim,permit,elevation,trees)
        depth=rows*ROW_DEPTH
        forbidden.append((c,rot,depth,width))
        # A level platform, held off the sloping ground by measured leg lengths.
        z0=float(elevation(c.reshape(1,2))[0])
        floor=max(site["front_m"],max_z-z0+.20)
        sx=np.array([depth/2-.2,.0,-depth/2+.20])
        sy=np.linspace(-width/2+.29,width/2-.29,num=max(4,math.ceil(width/3)))
        legs=[]; columns=[]
        for x in sx:
            for y in sy:
                where=c+np.array([x,y])@rot
                ground=float(elevation(where.reshape(1,2))[0])-z0
                deck=floor+min(rows-1,int((depth/2-x)/ROW_DEPTH))*ROW_RISE
                legs.append((float(x),float(y),ground-.09,deck))
                columns.append((float(x),float(y),ground))
        b=mesh(width,rows,floor,legs)
        b.update(id=site["id"],holes=site["holes"],name=site["id"].replace("_"," ").title(),
                 center_cm=[*map(float,c*100),z0*100],yaw_deg=math.degrees(yaw),
                 source=site.get("photo_ref",source["map"]),rows=rows,width_m=round(width,2),depth_m=depth,
                 map_guess_cm=(anchor*100).tolist(),fit_adjustment_m=round(offset,2),
                 min_leg_ground_m=round(min(g for _,_,g in columns),2),
                 top_row_m=round(floor+(rows-1)*ROW_RISE,2))
        # One spectators-eye preview per authored position. New camera tags are
        # not needed by the game, but can be used in the editor.
        eye=c+np.array([-depth/2+.34,0])@rot
        b["seat_eye_cm"]=[*map(float,eye*100),(z0+floor+(rows-1)*ROW_RISE+1.22)*100]
        stands.append(b)
    return stands,err


def export_detail(manifest):
    manifest=Path(manifest)
    root=manifest.parent
    m=json.loads(manifest.read_text())
    front=m.get("course_id")=="augusta-front-nine"
    if not front and m.get("course_id")!="augusta-back-nine":
        raise ValueError("Grandstands require a full Augusta nine")
    base=(root/m["heightmap_raw"]).read_bytes()
    terrain=terrain_sampler(m,base)
    source=json.loads((FRONT_SOURCE if front else SOURCE).read_text())
    w,h=np.asarray(m["surface_extent_cm"])/100
    ex,ey=np.asarray(m["extent_cm"])/200
    with rasterio.open(root/m["surface_texture"]) as f: rgb=f.read().transpose(1,2,0)
    mask=np.all(rgb==PALETTE["rough"],axis=2)|np.all(rgb==PALETTE["woodland"],axis=2)
    records=[]
    for k in ("trees","planting"):
        if m.get(k):
            records.extend(json.loads((root/m[k]).read_text()))
    for k in (("front-nine-detail.json",) if front else ("camellia-detail.json","back-nine-detail.json")):
        if (root/k).exists():
            records.extend(json.loads((root/k).read_text())["plants"])
    trees=np.array([r["location_cm"][:2] for r in records],dtype=float).reshape(-1,2)/100
    def permitted(p):
        x,y=p.T
        col=np.clip(((x/w+.5)*mask.shape[1]).astype(int),0,mask.shape[1]-1)
        row=np.clip(((y/h+.5)*mask.shape[0]).astype(int),0,mask.shape[0]-1)
        return (np.abs(x)<ex-1.)&(np.abs(y)<ey-1.)&mask[row,col]
    stands,err=search_all(m,source,permitted,lambda p:terrain(100*p[:,0],100*p[:,1])/100.,trees)
    report=[{k:v for k,v in b.items() if k not in ("triangles","normals","vertices_cm","uv")} for b in stands]
    payload={"schema_version":1,"revision":"vintage_stands_v1",
             "layout_sha256":hashlib.sha256(manifest.read_bytes()).hexdigest(),
             "height_sha256":hashlib.sha256(base).hexdigest(),
             "frame_rgb":[.024,.081,.055],"tread_rgb":[.056,.104,.072],
             "stands":stands,"illustrated_map_rms_m":round(float(np.sqrt(np.mean(err**2))),2)}
    temp=root/"grandstands-detail.tmp"
    temp.write_text(json.dumps(payload,allow_nan=False,separators=(",",":"))+"\n")
    temp.replace(root/"grandstands-detail.json")
    return report


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("manifest",type=Path)
    args=p.parse_args()
    print(json.dumps(export_detail(args.manifest),indent=2))
