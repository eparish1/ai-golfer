"""Solid faceted tree proxies, with original geometry and no texture downloads."""
import hashlib
import json
from pathlib import Path
import numpy as np
from build_turf_meshes import glb
from build_benchmark_turf import build as turf

OUT=Path("data/vegetation/polygon_v1")
UP=np.array([0.,1.,0.])

def tree(role):
    if role not in ("pine","broadleaf"):
        raise ValueError("Unknown role")
    pine=role=="pine"
    rng=np.random.default_rng(719 if pine else 720)
    v=[]; n=[]; c=[]; i=[]
    def face(a,b,d,center,color):
        normal=np.cross(b-a,d-a)
        if np.dot(normal,(a+b+d)/3-center)<0:
            b,d=d,b
            normal=-normal
        normal/=np.linalg.norm(normal)
        base=len(v)
        v.extend((a,b,d)); n.extend((normal,)*3)
        shade=np.clip(np.array(color)*rng.uniform(.92,1.08),0,1)
        c.extend([(*shade,1.)]*3)
        i.append((base,base+1,base+2))
    def tube(a,b,r0,r1,color,sides=8):
        axis=b-a; axis/=np.linalg.norm(axis)
        ref=UP if abs(axis[1])<.9 else np.array([1.,0.,0.])
        u=np.cross(axis,ref); u/=np.linalg.norm(u)
        w=np.cross(axis,u)
        ring=np.array([np.cos(t)*u+np.sin(t)*w for t in np.arange(sides)*2*np.pi/sides])
        lo=a+r0*ring; hi=b+r1*ring; center=(a+b)/2
        for j in range(sides):
            k=(j+1)%sides
            face(lo[j],lo[k],hi[j],center,color)
            face(lo[k],hi[k],hi[j],center,color)
            face(a,lo[k],lo[j],center,color)
            face(b,hi[j],hi[k],center,color)
    def crown(center,radii,color,sides=9):
        radii=np.array(radii)
        phase=rng.uniform(0,2*np.pi)
        rings=[]
        for lat in (-.85,0.,.85):
            ring=[]
            for j in range(sides):
                phi=phase+2*np.pi*j/sides
                r=rng.uniform(.87,1.13)
                ring.append(center+radii*np.array([np.cos(lat)*np.cos(phi)*r,np.sin(lat),np.cos(lat)*np.sin(phi)*r]))
            rings.append(ring)
        for j in range(sides):
            k=(j+1)%sides
            face(center-radii[1]*UP,rings[0][j],rings[0][k],center,color)
            face(center+radii[1]*UP,rings[2][j],rings[2][k],center,color)
            for lo,hi in zip(rings[:-1],rings[1:]):
                face(lo[j],hi[j],lo[k],center,color)
                face(lo[k],hi[j],hi[k],center,color)
    bark=(.15,.088,.048)
    # Straight ground-contact segment, then subtly crooked upper trunk.
    def stem(t):
        return np.array([.012*np.sin(4*t),t,.012*np.sin(5*t)])
    tube(np.zeros(3),np.array([0.,.15,0.]),.025,.019,bark)
    points=[np.array([0.,.15,0.])]+[stem(t) for t in np.linspace(.24,.94,8)]
    for a,b in zip(points[:-1],points[1:]):
        tube(a,b,.022*(1-a[1])**.8+.003,.022*(1-b[1])**.8+.003,bark)
    layers=7 if pine else 5
    branches=5 if pine else 6
    for k in range(layers):
        t=k/(layers-1)
        y=.43+.44*t if pine else .32+.48*t
        spread=.17*(1-.60*t) if pine else .25*(.75+.25*np.sin(np.pi*t))
        for j in range(branches):
            phi=k*2.39996+j*2*np.pi/branches+rng.uniform(-.22,.22)
            radial=np.array([np.cos(phi),0.,np.sin(phi)])
            lateral=np.array([-np.sin(phi),0.,np.cos(phi)])
            length=spread*rng.uniform(.75,1.15)
            root=stem(y)
            mid=root+radial*length*.56+UP*length*.12
            tip=root+radial*length+UP*length*(.23 if pine else .50)
            tube(root,mid,.008*(1-.5*t),.004,bark,6)
            tube(mid,tip,.004,.0018,bark,6)
            for q in (-1,0,1):
                center=tip+radial*length*.12+lateral*q*length*.31+UP*rng.uniform(-.015,.025)
                r=length*rng.uniform(.34,.48)
                crown(center,(r,r*(.50 if pine else .85),r*.80),(.048,.14,.031) if pine else (.075,.21,.047))
    crown(stem(.92),(.065,.08,.062) if pine else (.13,.08,.12),(.062,.17,.035) if pine else (.08,.23,.05))
    if len(v)>=65536:
        raise ValueError("16-bit index budget exceeded")
    return np.array(v,np.float32),np.array(n,np.float32),np.array(c,np.float32),np.zeros((len(v),2),np.float32),np.array(i,np.uint16)

def build(out=OUT):
    out.mkdir(parents=True,exist_ok=True)
    entries=[]
    for role in ("pine","broadleaf"):
        path=out/(role+"_polygon_v1.glb")
        geo=tree(role)
        glb(path,geo)
        entries.append({"role":role,"file":path.name,"sha256":hashlib.sha256(path.read_bytes()).hexdigest(),
                        "source_url":"https://github.com/eparish1/ai-golfer","license":"Original project-generated geometry",
                        "preview_tree":True,"polygon_tree":True,"asset_revision":"polygon_v1",
                        "triangle_count":len(geo[-1]),"generate_lods":True})
    entries+=turf(out)
    (out/"assets.json").write_text(json.dumps({"schema_version":1,"assets":entries},indent=2)+"\n")
    return entries

if __name__=="__main__":
    build()
