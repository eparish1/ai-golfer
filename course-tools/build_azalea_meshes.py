"""Original 3D azalea shrubs for the Hole 12 flower experiment (Y up, meters).

Five-lobed flowers and folded leaves are modeled, not photographic scans.
One opaque vertex-colored mesh per shrub; no external assets.
"""
import hashlib
import json
from pathlib import Path
import numpy as np
from build_turf_meshes import glb
from build_textured_turf import build as build_turf

OUT=Path("data/vegetation/flower_benchmark_v1")
COLORS={"azalea_pink":(.86,.22,.38),"azalea_white":(.90,.88,.80),"azalea_magenta":(.69,.055,.27)}
UP=np.array([0.,1.,0.])

def shrub(role):
    rng=np.random.default_rng(1200+list(COLORS).index(role))
    v=[]; n=[]; c=[]; i=[]
    def triangle(a,b,d,col):
        normal=np.cross(b-a,d-a)
        length=np.linalg.norm(normal)
        if length<1e-10:
            raise ValueError("Degenerate shrub triangle")
        normal/=length
        base=len(v)
        v.extend((a,b,d)); n.extend((normal,)*3)
        c.extend([(*np.clip(col,0,1),1.)]*3)
        i.append((base,base+1,base+2))
    def basis(axis):
        axis=axis/np.linalg.norm(axis)
        ref=UP if abs(axis[1])<.9 else np.array([1.,0.,0.])
        u=np.cross(ref,axis); u/=np.linalg.norm(u)
        return u,np.cross(axis,u)
    def branch(a,b,r):
        u,w=basis(b-a)
        ring=np.array([np.cos(t)*u+np.sin(t)*w for t in np.arange(6)*np.pi/3])
        lo=a+ring*r; hi=b+ring*r*.36
        col=np.array([.12,.075,.035])
        for k in range(6):
            j=(k+1)%6
            triangle(lo[k],lo[j],hi[k],col)
            triangle(lo[j],hi[j],hi[k],col)
    def leaf(center,axis,length):
        axis=axis/np.linalg.norm(axis)
        u,w=basis(axis)
        u=u*np.cos(rng.uniform(-.7,.7))+w*np.sin(rng.uniform(-.7,.7))
        u/=np.linalg.norm(u)
        ridge=np.cross(axis,u)
        a=center-axis*length*.5; b=center+axis*length*.5
        l=center+u*length*.19; r=center-u*length*.19
        mid=center+ridge*length*.065
        col=np.array([.038,.13,.028])*rng.uniform(.66,1.35)
        for q,t in ((a,l),(l,b),(b,r),(r,a)):
            triangle(q,t,mid,col)
    def flower(center,axis,radius):
        axis=axis/np.linalg.norm(axis)
        u,w=basis(axis)
        phase=rng.uniform(0,2*np.pi)
        col=np.array(COLORS[role])*rng.uniform(.82,1.12)
        for k in range(5):
            phi=phase+k*2*np.pi/5
            d=np.cos(phi)*u+np.sin(phi)*w
            side=-np.sin(phi)*u+np.cos(phi)*w
            # Shallow funnel: dark throat, wide curved lobes and scalloped tip.
            root=center+d*radius*.12
            mid=center+d*radius*.52+axis*radius*.24
            left=mid-side*radius*.40
            right=mid+side*radius*.40
            tip=center+d*radius+axis*radius*.12
            a=center+d*radius*.84-side*radius*.32+axis*radius*.15
            b=center+d*radius*.84+side*radius*.32+axis*radius*.15
            triangle(root,left,mid,col*.66)
            triangle(root,mid,right,col*.72)
            triangle(left,a,mid,col*.95)
            triangle(a,tip,mid,col)
            triangle(tip,b,mid,col)
            triangle(b,right,mid,col*.96)
    # Upright stems lead to a broad irregular dome of leafy growth tips.
    root=np.zeros(3)
    for k in range(13):
        phi=k*2.399963+rng.uniform(-.15,.15)
        radial=np.array([np.cos(phi),0.,np.sin(phi)])
        end=radial*rng.uniform(.22,.42)+UP*rng.uniform(.40,.67)
        mid=end*.55+UP*.04
        branch(root,mid,.018)
        branch(mid,end,.011)
    # 32 growth clusters; dense leaves at the tips, flowering clusters
    # concentrated on the exterior and upper canopy, with green gaps.
    for k in range(32):
        phi=k*2.399963+rng.uniform(-.18,.18)
        radial=np.array([np.cos(phi),0.,np.sin(phi)])
        t=(k+.5)/32
        polar=.25+1.22*t
        center=radial*(.45*np.sin(polar))+UP*(.36+.48*np.cos(polar))
        center+=rng.uniform(-.045,.045,3)
        outward=radial*np.sin(polar)+UP*np.cos(polar)
        branch(center*.55,center,.008)
        for j in range(22):
            pos=center+rng.uniform(-.12,.12,3)
            axis=outward*.45+rng.uniform(-1,1,3)
            leaf(pos,axis,rng.uniform(.055,.105))
        if k%7==0:
            continue
        for j in range(int(rng.integers(4,8))):
            pos=center+outward*.07+rng.uniform(-.085,.085,3)
            axis=outward*.8+rng.uniform(-.5,.5,3)
            flower(pos,axis,rng.uniform(.027,.043))
    if len(v)>=65536 or len(i)>12000:
        raise ValueError("Shrub exceeds mesh budget")
    return np.array(v,np.float32),np.array(n,np.float32),np.array(c,np.float32),np.zeros((len(v),2),np.float32),np.array(i,np.uint16)

def build(out=OUT):
    out.mkdir(parents=True,exist_ok=True)
    entries=build_turf(out)
    for role in COLORS:
        path=out/(role+"_bloom_v1.glb")
        geo=shrub(role)
        glb(path,geo)
        entries.append({"role":role,"file":path.name,"sha256":hashlib.sha256(path.read_bytes()).hexdigest(),
                        "source_url":"https://github.com/eparish1/ai-golfer",
                        "license":"Original project-generated geometry and colors",
                        "asset_revision":"bloom_v1","flower_mesh":True,"generate_lods":True,
                        "triangle_count":len(geo[-1])})
    tmp=out/"assets.tmp"
    tmp.write_text(json.dumps({"schema_version":1,"assets":entries},indent=2)+"\n")
    tmp.replace(out/"assets.json")
    return entries

if __name__=="__main__":
    print(json.dumps(build(),indent=2))
