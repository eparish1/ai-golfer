"""Generate light coastal trees and conservative, illustrative Pebble placements."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import shutil

import numpy as np
from PIL import Image

from build_augusta_textured_pines import TEXTURES, cutout
from build_canopy_trees import Mesh, write_glb
from landscape_height import terrain_sampler

FORMS=("swept","spreading","upright")
UP=np.array((0.,1.,0.))
ROOT=Path(__file__).resolve().parents[1]
ASSETS=ROOT/"data/vegetation/pebble-coastal-v1"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def tree(form):
    n=FORMS.index(form)
    rng=np.random.default_rng(97+31*n)
    wood,leaf=Mesh(),Mesh()
    h=(11.,12.,17.)[n]
    spread=(5.4,5.6,3.0)[n]
    lean=(2.6,1.6,.7)[n]
    sweep=np.array((1.,0.,.12))
    def stem(y):
        return y*UP+lean*(y/h)**1.65*sweep
    radii=(.38,.29,.25,.19,.13,.09,.035,.006)
    ys=np.array((0,.08,.23,.39,.55,.72,.89,1.))*h
    for i,(lo,hi) in enumerate(zip(ys,ys[1:])):
        wood.tube(stem(lo),stem(hi),radii[i],radii[i+1],(.68,.65,.59),8)
    for k in range(15):
        t=k/14
        y=h*(.39+.53*t)
        angle=2.39996*k+rng.uniform(-.26,.26)
        radial=np.array((math.cos(angle),0.,math.sin(angle)))
        side=np.array((-radial[2],0.,radial[0]))
        length=spread*(.84-.52*t)*rng.uniform(.73,1.18)
        root=stem(y)
        arm=radial*length+sweep*(.20*length*(2-n))+UP*length*rng.uniform(.17,.52)
        elbow=root+.47*arm-UP*.18
        end=root+arm
        r=.105*(1.-.74*t)
        wood.tube(root,elbow,r,r*.47,(.78,.75,.67),7)
        wood.tube(elbow,end,r*.47,.017,(.77,.74,.64),6)
        for j in range(5):
            u=.33+.15*j
            branch=elbow+(end-elbow)*u
            tip=branch+side*((-1)**j)*length*.32+UP*length*.13
            wood.tube(branch,tip,r*.23,.008,(.77,.73,.64),5)
            for m in range(4):
                axis=radial*rng.uniform(.28,.77)+UP*rng.uniform(.25,.95)+side*(m-1.5)*.28+sweep*.22
                plane=(side if m%2 else UP)+radial*.38+UP*rng.uniform(-.5,.5)
                size=np.clip(length*rng.uniform(.43,.81),.65,2.8)
                at=tip+side*rng.uniform(-.40,.40)+UP*rng.uniform(-.10,.34)
                v=rng.uniform(.64,.94)
                cutout(leaf,at,axis,plane,size,size*rng.uniform(.85,1.22),(v*.89,v,v*.96),(j+m)%2)
    for j in range(16):
        angle=j*2.39996
        radial=np.array((math.cos(angle),0.,math.sin(angle)))
        cutout(leaf,stem(h*.94)+radial*rng.uniform(.22,.91),radial*.58+UP*.7,
               np.array((-radial[2],.2,radial[0])),1.25,1.4,(.76,.87,.79),j%2)
    return wood,leaf


def build_meshes(out=ASSETS):
    tex=out/"textures"
    tex.mkdir(parents=True,exist_ok=True)
    for n in ("bark.jpg","pine.png"):
        shutil.copyfile(TEXTURES/n,tex/n)
    bark,leaves=((tex/n).read_bytes() for n in ("bark.jpg","pine.png"))
    entries=[]
    for form in FORMS:
        filename=f"{form}.glb"
        meshes=tree(form)
        write_glb(out/filename,meshes,bark,leaves)
        triangles=sum(len(m.i)//3 for m in meshes)
        if triangles>3000: raise ValueError("Coastal tree exceeds triangle budget")
        entry=dict(role="pine",file=filename,sha256=digest(out/filename),triangle_count=triangles,
                   asset_revision=f"pebble_cypress_v1_{form}",pebble_cypress=True,generate_lods=True,
                   source_url="https://polyhaven.com/a/pine_tree_01",
                   license="Original meshes and placement; CC0 Poly Haven bark and needle textures.")
        (out/(form+".json")).write_text(json.dumps(dict(schema_version=1,assets=[entry]),indent=2)+"\n")
        entries.append(entry)
    return entries


def nearest_distance(x,y,routes):
    best=np.full(x.shape,np.inf,dtype=np.float32)
    for pts in routes:
        for a,b in zip(pts,pts[1:]):
            d=b-a
            ll=float(d@d)
            if ll<1.: continue
            t=np.clip(((x-a[0])*d[0]+(y-a[1])*d[1])/ll,0,1)
            best=np.minimum(best,(x-a[0]-t*d[0])**2+(y-a[1]-t*d[1])**2)
    return np.sqrt(best)


def build_placements(manifest, output=None):
    data=json.loads(manifest.read_text())
    cid=data.get("course_id")
    if cid not in ("pebble-front-nine","pebble-back-nine"):
        raise ValueError("Coastal tree bake requires a Pebble nine")
    start=1 if cid=="pebble-front-nine" else 10
    if [h["number"] for h in data["holes"]]!=list(range(start,start+9)):
        raise ValueError("Incomplete Pebble hole routing")
    base=manifest.parent
    turf,non=(np.array(Image.open(base/n).convert("RGB")) for n in ("mask_turf.png","mask_non_turf.png"))
    if turf.shape!=non.shape: raise ValueError("Pebble masks disagree")
    width,depth=np.asarray(data["surface_extent_cm"],dtype=float)
    rows,cols=turf.shape[:2]
    xx,yy=np.meshgrid(np.arange(-width*.5+1200,width*.5-1200,1000),
                      np.arange(-depth*.5+1200,depth*.5-1200,1000))
    rng=np.random.default_rng(969300+start)
    x=(xx+rng.uniform(-325,325,xx.shape)).reshape(-1)
    y=(yy+rng.uniform(-325,325,yy.shape)).reshape(-1)
    col=((x+width/2)*cols/width).astype(int)
    row=((y+depth/2)*rows/depth).astype(int)
    tee_name=data.get("layers",{}).get("tee","layer_tee.png")
    if not isinstance(tee_name,str): tee_name="layer_tee.png"
    tee_file=base/tee_name
    if not tee_file.is_file(): raise ValueError("Missing Pebble tee mask")
    tee=np.asarray(Image.open(tee_file).convert("L").resize((cols,rows),Image.Resampling.NEAREST))
    if tee.shape!=turf.shape[:2]: raise ValueError("Pebble tee mask disagrees")
    # Reserve playable surfaces, paths, and a dry buffer from the cliff edge.
    def nearby(mask,cm):
        summed=np.pad(mask,((1,0),(1,0))).cumsum(0,dtype=np.int32).cumsum(1,dtype=np.int32)
        rc=max(1,int(round(cm/(width/cols))))
        rr=max(1,int(round(cm/(depth/rows))))
        x0,x1=np.maximum(col-rc,0),np.minimum(col+rc+1,cols)
        y0,y1=np.maximum(row-rr,0),np.minimum(row+rr+1,rows)
        return (summed[y1,x1]-summed[y0,x1]-summed[y1,x0]+summed[y0,x0])>0
    avoid=nearby((np.max(turf,axis=-1)>32)|(non[:,:,0]>32)|(tee>32),350)
    near_water=nearby(non[:,:,2]>32,850)
    paths=[np.asarray(h["centerline_cm"],dtype=np.float32)[:,:2] for h in data["holes"]]
    distance=nearest_distance(x,y,paths)
    center_distance=np.min([(x-p[0])**2+(y-p[1])**2 for route in paths for p in (route[0],route[-1])],axis=0)**.5
    woods=non[row,col,1]>127
    draw=rng.random(len(x))
    keep=~near_water & ~avoid & (distance>1600) & (distance<13000) & (center_distance>2150)
    # Scatter fewer trees on unmapped rough than in mapped groves. This is
    # scenery, not a survey of individual cypresses or current placements.
    keep&=np.where(woods,(draw<.81),(distance>2700)&(draw<.085))
    sample=terrain_sampler(data,(base/data["heightmap_raw"]).read_bytes())
    placements=[]
    for i in np.flatnonzero(keep):
        px,py=float(x[i]),float(y[i])
        z=sample(px,py)
        dx=(sample(px+200,py)-sample(px-200,py))/400
        dy=(sample(px,py+200)-sample(px,py-200))/400
        if not np.isfinite(z) or math.hypot(dx,dy)>.44: continue
        form=(FORMS[2] if rng.random()<.32 else FORMS[rng.integers(0,2)]) if woods[i] else FORMS[rng.integers(0,2)]
        height=rng.uniform(1050,1740) if form=="upright" else rng.uniform(680,1220)
        placements.append(dict(location_cm=[round(v,2) for v in (px,py,z-12)],form=form,
                               height_cm=round(float(height),2),source="woodland" if woods[i] else "rough"))
    if not placements: raise ValueError("No valid coastal tree positions")
    out=output or base/"pebble-coastal-trees.json"
    out.write_text(json.dumps(dict(schema_version=1,manifest_sha256=digest(manifest),
        terrain_sha256=digest(base/data["heightmap_raw"]),placements=placements[:500]),separators=(",",":")))
    return placements[:500]


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("manifest",type=Path)
    a=p.parse_args()
    meshes=build_meshes()
    records=build_placements(a.manifest)
    print(f"Pebble coastal trees: {len(records)} placements; mesh triangles {[m['triangle_count'] for m in meshes]}")
