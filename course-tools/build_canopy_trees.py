"""Create bounded, textured branch/card trees directly at their runtime budget.

No Blender or geometry decimation. Leaf textures: EZ-Tree, Daniel Greenheck,
MIT; bark: ambientCG, CC0. Original branch geometry is generated here.
These are art-directed stand-ins, not surveyed species or photogrammetry.
"""
import hashlib
import json
import math
from pathlib import Path
import struct
from urllib.request import Request,urlopen
import numpy as np

REV="dcf309bd86bd521083d9c70f01f2de45fdc7c457"
BASE="https://raw.githubusercontent.com/dgreenheck/ez-tree/"+REV+"/"
MEDIA="https://media.githubusercontent.com/media/dgreenheck/ez-tree/"+REV+"/"
LFS={
    "src/app/public/textures/leaves/pine.png":("88be36a2387554ac4b7c7d1549eae454a37ad896e8e33a7d6ae5956bd169ab08",303684),
    "src/app/public/textures/leaves/oak.png":("24451223cf396d22910a4932b8bb996a7274e63d81e24128c96a430ab67822b1",238115),
    "src/app/public/textures/bark/Bark001_1K-JPG/Bark001_1K-JPG_Color.jpg":("2a7e8c742aa0110057d7a3ff0e8ec193c26ef23b77bc778fb9258c0e41b29474",831490),
}
OUT=Path("data/vegetation/canopy_v2")
UP=np.array([0.,1.,0.])

def fetch(rel,out):
    expected=LFS.get(rel)
    def valid(raw):
        return bool(raw) and (not expected or (len(raw)==expected[1] and hashlib.sha256(raw).hexdigest()==expected[0]))
    if out.is_file() and valid(out.read_bytes()):
        return out.read_bytes()
    print("Fetching foliage input: "+rel,flush=True)
    with urlopen(Request((MEDIA if expected else BASE)+rel,headers={"User-Agent":"AI-Golfer foliage setup"}),timeout=60) as r:
        raw=r.read(16*1024*1024+1)
    if not valid(raw) or len(raw)>16*1024*1024:
        raise ValueError("Unexpected texture size: "+rel)
    tmp=out.with_suffix(".part")
    tmp.write_bytes(raw)
    tmp.replace(out)
    return raw

class Mesh:
    def __init__(self):
        self.v=[]; self.n=[]; self.uv=[]; self.c=[]; self.i=[]
    def vertex(self,p,n,uv,color):
        self.v.append(p); self.n.append(n); self.uv.append(uv); self.c.append([*color,1.])
    def tube(self,a,b,r0,r1,color,sides=8):
        a,b=np.asarray(a),np.asarray(b)
        d=b-a; length=np.linalg.norm(d)
        if length<1e-6: return
        d/=length
        axis=np.array([1.,0.,0.]) if abs(d[0])<.9 else np.array([0.,0.,1.])
        u=np.cross(d,axis); u/=np.linalg.norm(u); v=np.cross(d,u)
        start=len(self.v)
        for p,r,t in ((a,r0,0.),(b,r1,length/1.4)):
            for j in range(sides+1):
                angle=2*math.pi*j/sides
                n=u*math.cos(angle)+v*math.sin(angle)
                self.vertex(p+r*n,n,(j/sides,t),color)
        for j in range(sides):
            i=start+j; k=i+sides+1
            self.i.extend([i,i+1,k,k,i+1,k+1])
    def card(self,center,axis,side,length,width,color):
        axis=np.asarray(axis); axis=axis/np.linalg.norm(axis)
        side=np.asarray(side); side=side-axis*np.dot(side,axis)
        if np.linalg.norm(side)<1e-6: return
        side/=np.linalg.norm(side)
        normal=np.cross(side,axis)
        c=np.asarray(center); a=axis*length/2; b=side*width/2
        start=len(self.v)
        for p,uv in ((c-a-b,(0,1)),(c-a+b,(1,1)),(c+a+b,(1,0)),(c+a-b,(0,0))):
            self.vertex(p,normal,uv,color)
        self.i.extend([start,start+1,start+2,start,start+2,start+3])

def build_tree(role,seed):
    rng=np.random.default_rng(seed)
    wood,leaves=Mesh(),Mesh()
    pine=role=="pine"
    h=18. if pine else 12.
    def pos(y):
        return np.array([.16*math.sin(y/h*3.8),y,.13*math.sin(y/h*5.)])
    ys=np.linspace(0,h,19)
    for a,b in zip(ys[:-1],ys[1:]):
        wood.tube(pos(a),pos(b),.24*(1-a/h)**.8+.008,.24*(1-b/h)**.8+.008,(.8,.79,.76),10)
    # Pine: open lower trunk, irregular mature crown, not a Christmas-tree cone.
    # Broadleaf: spreading scaffold branches and a round crown.
    layers=13 if pine else 10
    branch_n=6 if pine else 7
    for k in range(layers):
        t=(k+.25)/layers
        y=h*((.38+.58*t) if pine else (.28+.62*t))
        radius=(3.2*(math.sin(math.pi*(.17+.83*t))**.65)+.25 if pine else
                4.1*(math.sin(math.pi*(.12+.88*t))**.65)+.3)
        phase=k*2.39996
        for j in range(branch_n):
            phi=phase+2*math.pi*j/branch_n+rng.uniform(-.22,.22)
            radial=np.array([math.cos(phi),0.,math.sin(phi)])
            lateral=np.array([-math.sin(phi),0.,math.cos(phi)])
            length=radius*rng.uniform(.76,1.15)
            root=pos(y)
            mid=root+radial*length*.52+UP*length*(.04 if pine else .20)
            end=root+radial*length+UP*length*(.19 if pine else .38)
            r=.075*(1-.65*t)
            wood.tube(root,mid,r,r*.55,(.83,.8,.77),7)
            wood.tube(mid,end,r*.55,.009,(.83,.8,.77),6)
            # Dense arrays of branch sprays, each with a textured silhouette;
            # cards have several orientations and are never decimated away.
            for q in range(8 if pine else 10):
                u=.25+.72*(q+1)/(8 if pine else 10)
                anchor=mid+(end-mid)*((u-.25)/.75)
                sign=-1 if q%2 else 1
                spread=length*rng.uniform(.18,.38)
                tip=anchor+lateral*sign*spread+radial*spread*.22+UP*spread*rng.uniform(.2,.65)
                wood.tube(anchor,tip,.022,.005,(.8,.8,.76),5)
                for c in range(4):
                    center=tip+radial*rng.uniform(-.18,.30)*length+lateral*rng.uniform(-.18,.18)*length+UP*rng.uniform(-.08,.22)*length
                    size=(1.15 if pine else 1.35)*max(.55,length/2.8)*rng.uniform(.8,1.2)
                    angle=phi+c*math.pi/2+rng.uniform(-.5,.5)
                    side=np.array([math.cos(angle),rng.uniform(-.24,.24),math.sin(angle)])
                    axis=np.array([radial[0]*.55,rng.uniform(.55,1),radial[2]*.55])
                    shade=rng.uniform(.70,1.0)
                    leaves.card(center,axis,side,size,size*.85,(shade,shade,shade*.9))
    # A small dense terminal crown avoids a bare spike at the top.
    for j in range(36):
        phi=j*2.39996
        d=np.array([math.cos(phi),0.,math.sin(phi)])
        center=pos(h*.91)+d*rng.uniform(.15,.9)+UP*rng.uniform(-.25,.65)
        leaves.card(center,UP,d,1.0,.8,(.88,.93,.82))
    return wood,leaves

def write_glb(path,meshes,bark,foliage):
    payload=bytearray();views=[];accessors=[]
    def data(raw,target=None):
        payload.extend(b"\0"*((-len(payload))%4))
        v={"buffer":0,"byteOffset":len(payload),"byteLength":len(raw)}
        if target: v["target"]=target
        views.append(v); payload.extend(raw); return len(views)-1
    def acc(arr,kind,component,target,bounds=False):
        a={"bufferView":data(arr.tobytes(),target),"componentType":component,"count":len(arr),"type":kind}
        if bounds: a.update(min=arr.min(axis=0).tolist(),max=arr.max(axis=0).tolist())
        accessors.append(a);return len(accessors)-1
    primitives=[]
    for i,m in enumerate(meshes):
        attrs={}
        for key,arr,kind in (("POSITION",m.v,"VEC3"),("NORMAL",m.n,"VEC3"),("TEXCOORD_0",m.uv,"VEC2"),("COLOR_0",m.c,"VEC4")):
            attrs[key]=acc(np.asarray(arr,dtype="<f4"),kind,5126,34962,key=="POSITION")
        idx=acc(np.asarray(m.i,dtype="<u4"),"SCALAR",5125,34963)
        primitives.append({"attributes":attrs,"indices":idx,"material":i})
    images=[{"bufferView":data(bark),"mimeType":"image/jpeg"},{"bufferView":data(foliage),"mimeType":"image/png"}]
    materials=[{"name":"Bark","pbrMetallicRoughness":{"baseColorTexture":{"index":0},"metallicFactor":0,"roughnessFactor":.94}},
               {"name":"Canopy","doubleSided":True,"alphaMode":"MASK","alphaCutoff":.35,
                "pbrMetallicRoughness":{"baseColorTexture":{"index":1},"metallicFactor":0,"roughnessFactor":.89}}]
    doc={"asset":{"version":"2.0","generator":"AI Golfer canopy_v2"},"scene":0,"scenes":[{"nodes":[0]}],"nodes":[{"mesh":0}],
         "meshes":[{"primitives":primitives}],"materials":materials,"textures":[{"source":0},{"source":1}],"images":images,
         "buffers":[{"byteLength":len(payload)}],"bufferViews":views,"accessors":accessors}
    j=json.dumps(doc,separators=(",",":")).encode()
    j+=b" "*((-len(j))%4); payload.extend(b"\0"*((-len(payload))%4))
    path.write_bytes(struct.pack("<4sII",b"glTF",2,28+len(j)+len(payload))+struct.pack("<I4s",len(j),b"JSON")+j+struct.pack("<I4s",len(payload),b"BIN\0")+payload)

def main():
    OUT.mkdir(parents=True,exist_ok=True)
    tex=OUT/"textures";tex.mkdir(exist_ok=True)
    fetch("LICENSE",tex/"EZ-TREE-LICENSE.txt")
    fetch("src/app/public/textures/LICENSE.md",tex/"TEXTURE-ATTRIBUTION.md")
    bark=fetch("src/app/public/textures/bark/Bark001_1K-JPG/Bark001_1K-JPG_Color.jpg",tex/"bark.jpg")
    if not bark.startswith(b"\xff\xd8"):
        raise RuntimeError("Invalid bark JPEG")
    entries=[]
    for role,leaf,seed in (("pine","pine",71),("broadleaf","oak",72)):
        foliage=fetch("src/app/public/textures/leaves/"+leaf+".png",tex/(leaf+".png"))
        if not foliage.startswith(b"\x89PNG\r\n\x1a\n") or (foliage[25] not in (4,6) and b"tRNS" not in foliage):
            raise RuntimeError("Invalid foliage PNG")
        meshes=build_tree(role,seed)
        triangles=sum(len(m.i)//3 for m in meshes)
        if not 0<triangles<=30000 or len(meshes[1].i)<1000:
            raise RuntimeError("Invalid foliage geometry budget")
        path=OUT/(role+"_canopy_v2.glb")
        write_glb(path,meshes,bark,foliage)
        entries.append({"role":role,"file":path.name,"sha256":hashlib.sha256(path.read_bytes()).hexdigest(),
                        "dependencies":{"textures/"+leaf+".png":hashlib.sha256(foliage).hexdigest()},
                        "source_url":"https://github.com/dgreenheck/ez-tree/tree/"+REV,
                        "license":"Original geometry; EZ-Tree leaf textures MIT (Daniel Greenheck); ambientCG bark CC0",
                        "asset_revision":"canopy_v2","triangle_count":triangles,
                        "foliage_card_mesh":True})
        print(f"{role}: {triangles:,} triangles; {len(meshes[1].i)//3:,} canopy triangles; {path}",flush=True)
    tmp=OUT/"assets.tmp"
    tmp.write_text(json.dumps({"schema_version":1,"assets":entries},indent=2)+"\n")
    tmp.replace(OUT/"assets.json")

if __name__=="__main__":
    main()
