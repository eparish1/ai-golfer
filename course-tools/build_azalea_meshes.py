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

OUT=Path("data/vegetation/flower_benchmark_v2")
REVISION = "bloom_v2"
# Linear vertex colors. Keep the pinks muted and avoid pure white highlights.
COLORS = {"azalea_pink": (.61, .145, .205),
          "azalea_white": (.72, .65, .53),
          "azalea_magenta": (.42, .074, .125)}
CAMELLIA_ROLE = "camellia_rose"
CAMELLIA_REVISION = "camellia_v1"
UP=np.array([0.,1.,0.])

def shrub(role):
    camellia=role==CAMELLIA_ROLE
    rng=np.random.default_rng(1710 if camellia else 1200+list(COLORS).index(role))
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
        u, w = basis(axis)
        roll = rng.uniform(-1.15, 1.15)
        u = u*np.cos(roll) + w*np.sin(roll)
        ridge = np.cross(axis,u)
        color = np.array([.025,.082,.022] if camellia else [.045,.121,.026])*rng.uniform(.65,1.6)
        color += rng.uniform(0,.014)*np.array([1.,.8,0.])
        stem = center-axis*length*.47
        tip = center+axis*length*.53-ridge*length*.025
        # Narrow at both ends, broader toward the middle. Fold the midrib
        # slightly to break specular highlights across the waxy leaf.
        near=center-axis*length*.17
        far=center+axis*length*.24
        mid = center+ridge*length*.067
        wide=.27 if camellia else .20
        rim=(stem,near+u*length*wide,far+u*length*(wide-.03),tip,
             far-u*length*(wide-.03),near-u*length*wide)
        for j,shade in enumerate((.94,1.02,1.08,1.0,.94,.88)):
            triangle(rim[j],rim[(j+1)%6],mid,color*shade)
    def flower(center,axis,radius,inner=False):
        axis=axis/np.linalg.norm(axis)
        u,w=basis(axis)
        phase=rng.uniform(0,2*np.pi)
        col=np.array((.56,.118,.178) if camellia else COLORS[role])*rng.uniform(.82,1.12)
        if inner: col*=.81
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
    # Low arching branches and uneven overlapping leaf pads, not a
    # single spherical shell. All assets sit on the trunk base at y=0.
    root=np.zeros(3)
    for k in range(11):
        phi=k*2.399963+rng.uniform(-.16,.16)
        radial=np.array([np.cos(phi),0.,np.sin(phi)])
        end=radial*rng.uniform(.27,.55)+UP*rng.uniform(.38,.64)
        mid=end*.51+UP*.06
        branch(root,mid,.015)
        branch(mid,end,.010)
    pads=[]
    for k in range(36):
        phi=k*2.399963+rng.uniform(-.27,.27)
        radial=np.array([np.cos(phi),0.,np.sin(phi)])
        polar=.16+1.33*(k+.5)/36
        # Two dominant lobes and modest seed-dependent asymmetry.
        profile=1+.105*np.cos(3*phi+.35)+.09*np.sin(2*phi)
        u = radial*(.62*np.sin(polar)*profile)+UP*(.36+.50*np.cos(polar))
        if camellia:
            u*=np.array([.78,1.19,.78])
        u += rng.uniform(-.052,.052,3)
        outward=radial*np.sin(polar)+UP*np.cos(polar)
        pads.append((u,outward))
        branch(u*.58,u,.006)
        for j in range(30):
            offset=rng.uniform(-1,1,3)*np.array([.145,.104,.145])
            scale=1.0 if j<21 else .70
            pos=u+offset*scale-outward*(.05 if j>=21 else 0.)
            axis=outward*.21+rng.uniform(-1,1,3)+UP*.16
            leaf(pos,axis,rng.uniform(.072,.135))
    flower_rng_state = rng.bit_generator.state
    # Near-ground growth softens the central stem silhouette and closes the
    # large holes between the higher pads, without adding solid filler geometry.
    for k in range(12):
        phi=k*2.399963+rng.uniform(-.28,.28)
        radial=np.array([np.cos(phi),0.,np.sin(phi)])
        center=radial*rng.uniform(.16,.48)+UP*rng.uniform(.19,.39)
        branch(root,center,.007)
        for _ in range(18):
            pos=center+rng.uniform(-1,1,3)*np.array([.12,.082,.12])
            direction=radial*.26+rng.uniform(-1,1,3)+UP*.16
            leaf(pos,direction,rng.uniform(.085,.145))
    # Small blossom groups occur on roughly one third of the branch pads.
    # Leave foliage between groups: no continuous ring, confetti or giant stars.
    rng.bit_generator.state = flower_rng_state
    for k in sorted(rng.choice(len(pads),size=8 if camellia else 12,replace=False)):
        u,outward=pads[k]
        for _ in range(int(rng.integers(3,6))):
            pos=u+outward*.115+rng.uniform(-.045,.045,3)
            axis=outward+UP*.23+rng.uniform(-.43,.43,3)
            radius=rng.uniform(.023,.033) if camellia else rng.uniform(.018,.026)
            flower(pos,axis,radius)
            if camellia: flower(pos+axis*.007,axis,radius*.65,inner=True)
    if len(v)>=65536 or len(i)>12000:
        raise ValueError("Shrub exceeds mesh budget")
    return np.array(v,np.float32),np.array(n,np.float32),np.array(c,np.float32),np.zeros((len(v),2),np.float32),np.array(i,np.uint16)

def build(out=OUT):
    out.mkdir(parents=True,exist_ok=True)
    entries=build_turf(out)
    for role in COLORS:
        path=out/(role+"_"+REVISION+".glb")
        geo=shrub(role)
        glb(path,geo)
        entries.append({"role":role,"file":path.name,"sha256":hashlib.sha256(path.read_bytes()).hexdigest(),
                        "source_url":"https://github.com/eparish1/ai-golfer",
                        "license":"Original project-generated geometry and colors",
                        "asset_revision":REVISION,"flower_mesh":True,"generate_lods":True,
                        "triangle_count":len(geo[-1])})
    tmp=out/"assets.tmp"
    tmp.write_text(json.dumps({"schema_version":1,"assets":entries},indent=2)+"\n")
    tmp.replace(out/"assets.json")
    return entries

if __name__=="__main__":
    print(json.dumps(build(),indent=2))


def camellia_asset(out):
    path=out/(CAMELLIA_ROLE+"_"+CAMELLIA_REVISION+".glb")
    geo=shrub(CAMELLIA_ROLE)
    glb(path,geo)
    return {"role":CAMELLIA_ROLE,"file":path.name,
            "sha256":hashlib.sha256(path.read_bytes()).hexdigest(),
            "source_url":"https://github.com/eparish1/ai-golfer",
            "license":"Original project-generated geometry and colors",
            "asset_revision":CAMELLIA_REVISION,"flower_mesh":True,
            "generate_lods":True,"triangle_count":len(geo[-1])}
