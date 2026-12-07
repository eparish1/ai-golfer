"""Bake a reversible, hole-one-only albedo variant for the existing landscape."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image


VERSION=1
HERE="tea-olive-turf"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def ease(x):
    t=np.clip(x,0,1)
    return t*t*(3-2*t)


def project_route(x,y,points):
    """Nearest segment cross-track and cumulative along-track distance, in meters."""
    best=np.full(x.shape,np.inf,np.float32)
    along=np.zeros_like(best)
    lateral=np.zeros_like(best)
    start=0.
    for p,q in zip(points,points[1:]):
        dx,dy=q-p
        length=float(np.hypot(dx,dy))
        if length<.1:
            continue
        tx,ty=dx/length,dy/length
        px,py=x-p[0],y-p[1]
        t=np.clip(px*tx+py*ty,0,length)
        sq=(px-t*tx)**2+(py-t*ty)**2
        use=sq<best
        best[use]=sq[use]
        along[use]=(start+t)[use]
        lateral[use]=(py*tx-px*ty)[use]
        start+=length
    if start<4:
        raise ValueError("Course route is missing or degenerate")
    return np.sqrt(best),along,lateral


def coordinates(holes):
    result=[]
    for h in holes:
        pts=np.asarray(h["centerline_cm"],dtype=np.float32)
        if pts.ndim!=2 or pts.shape[1]!=3 or len(pts)<2 or not np.isfinite(pts).all():
            raise ValueError("Invalid course centerline")
        result.append(pts[:,:2]/100)
    return result


def texture_noise(shape,mpp,wavelength,seed):
    h,w=shape
    nr,nc=max(3,int(h*mpp/wavelength)+3),max(3,int(w*mpp/wavelength)+3)
    rng=np.random.default_rng(seed)
    grid=Image.fromarray(rng.integers(0,256,(nr,nc),dtype=np.uint8))
    return np.asarray(grid.resize((w,h),Image.Resampling.BICUBIC),dtype=np.float32)/127.5-1


def bake(manifest,out):
    original=manifest.parent
    meta=json.loads(manifest.read_text())
    records=meta.get("holes",[])
    if meta.get("course_id")!="augusta-front-nine" or [h["number"] for h in records]!=list(range(1,10)):
        raise ValueError("This preview needs the Augusta front-nine export")
    width,height=np.asarray(meta["surface_extent_cm"],dtype=np.float32)/100
    if not (np.isfinite(width+height) and 20<width<6000 and 20<height<6000):
        raise ValueError("Invalid surface extent")
    surface=original/meta["surface_texture"]
    mask_names=("mask_turf.png","mask_non_turf.png","mask_detail.png")
    colors=np.asarray(Image.open(surface).convert("RGB"))
    h,w=colors.shape[:2]
    masks=[np.asarray(Image.open(original/name).convert("RGB")) for name in mask_names]
    if any(a.shape!=colors.shape for a in masks):
        raise ValueError("Course masks must match the albedo dimensions")
    exact=[{"path":f.name,"sha256":digest(f)} for f in (surface,*(original/n for n in mask_names))]
    routes=coordinates(records)
    line=routes[0]
    xx=(np.arange(w,dtype=np.float32)+.5)*width/w-width*.5
    yy=(np.arange(h,dtype=np.float32)+.5)*height/h-height*.5
    ix=np.flatnonzero((xx>=line[:,0].min()-85)&(xx<=line[:,0].max()+85))
    iy=np.flatnonzero((yy>=line[:,1].min()-85)&(yy<=line[:,1].max()+85))
    if len(ix)<3 or len(iy)<3:
        raise ValueError("Tea Olive is outside the landscape texture")
    sl=(slice(iy[0],iy[-1]+1),slice(ix[0],ix[-1]+1))
    x,y=np.meshgrid(xx[ix],yy[iy])
    distance,s,cross=project_route(x,y,line)
    other=np.minimum.reduce([project_route(x,y,pts)[0] for pts in routes[1:]])
    zone=ease((82-distance)/23)*ease((other-distance-1)/16)
    turf,non,details=(m[sl].astype(np.float32)/255 for m in masks)
    fair,green,path=np.moveaxis(turf,-1,0)
    sand,woods,water=np.moveaxis(non,-1,0)
    wet,collar,lip=np.moveaxis(details,-1,0)
    allowed=(sand==0)&(water==0)&(woods==0)&(path==0)&(wet==0)&(lip==0)
    # A practice or neighboring green can be closer to this fairway than
    # to any hole centerline. Do not touch green texels away from our pin.
    own_green=np.hypot(x-line[-1,0],y-line[-1,1])<=45.
    zone*=allowed & ((green==0)|own_green)
    # A soft ownership falloff keeps No. 2, the practice area and adjoining
    # holes out of the experiment. The four existing layer masks still rule.
    fair*=1-green
    rough=np.clip(1-fair-green-collar,0,1)
    fair*=1-collar
    collar*=1-green
    mpp=float(((width/w)+(height/h))*.5)
    broad=texture_noise(x.shape,mpp,28.,1701)
    patch=texture_noise(x.shape,mpp,5.0,1702)
    fibril=texture_noise(x.shape,mpp,.80,1703)
    phase=s+.20*cross+1.25*broad
    rows=np.tanh(2.4*np.sin(2*np.pi*phase/19.))
    fair_gain=1+.112*rows+.055*broad+.018*patch+.016*fibril
    green_gain=1+.024*broad+.012*patch+.010*fibril
    collar_gain=1+.045*patch+.024*fibril
    rough_gain=1+.085*broad+.060*patch+.040*fibril

    rgb=colors[sl].astype(np.float32)
    authored=rgb*(1-zone[...,None]*(fair+green+collar+rough)[...,None])
    for weight,gain,tint in (
        (fair,fair_gain,(.98,1.03,.92)),(green,green_gain,(.99,1.045,.94)),
        (collar,collar_gain,(.88,.96,.83)),(rough,rough_gain,(.94,.92,.84)),
    ):
        authored+=rgb*np.asarray(tint,dtype=np.float32)*gain[...,None]*(weight*zone)[...,None]
    output=colors.copy()
    output[sl]=np.rint(np.clip(authored,0,255)).astype(np.uint8)
    changed=np.any(output!=colors,axis=-1)
    if not np.any(changed):
        raise ValueError("No Tea Olive turf pixels were found")
    out.mkdir(parents=True,exist_ok=True)
    dest=out/"surface.png"
    Image.fromarray(output).save(dest,optimize=True)
    (out/"preview.json").write_text(json.dumps({
        "version":VERSION,"manifest_sha256":digest(manifest),"inputs":exact,
        "texture_sha256":digest(dest),"dimensions":[w,h],"changed_pixels":int(changed.sum()),
    },indent=2)+"\n")
    return output,changed


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest",type=Path)
    parser.add_argument("--out",type=Path)
    args=parser.parse_args()
    out=args.out or args.manifest.parent/HERE
    _,changed=bake(args.manifest,out)
    print(f"Tea Olive albedo baked: {changed.sum():,} changed pixels, original resolution, no new material samples")
