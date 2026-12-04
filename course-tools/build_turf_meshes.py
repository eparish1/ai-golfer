"""Original near-camera grass blades in glTF meters (Y up), no downloaded assets."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import numpy as np


def tuft(seed, blades, height, radius):
    rng=np.random.default_rng(seed)
    vertices=[]; colors=[]; uv=[]; triangles=[]
    for _ in range(blades):
        phi=rng.uniform(0,2*np.pi)
        angle=rng.uniform(0,2*np.pi)
        r=radius*np.sqrt(rng.random())
        root=np.array([r*np.cos(phi),0,r*np.sin(phi)])
        direction=np.array([np.cos(angle),0,np.sin(angle)])
        width_axis=np.array([-np.sin(angle),0,np.cos(angle)])
        h=height*rng.uniform(.65,1.35)
        bend=h*rng.uniform(.16,.55)
        width=rng.uniform(.0017,.0035)
        shade=rng.uniform(.82,1.13)
        base=len(vertices)
        # Four stations, with a single tapered tip. Curvature grows upward.
        for t in (0.,.33,.67):
            center=root+np.array([0,h*t,0])+direction*bend*t*t
            half=width*(1-.72*t)/2
            for u,sign in ((0.,-1),(1.,1)):
                vertices.append(center+width_axis*half*sign)
                colors.append([.045*shade*(.65+.35*t),.19*shade*(.65+.35*t),.027*shade,1.])
                uv.append([u,t])
        vertices.append(root+np.array([0,h,0])+direction*bend)
        colors.append([.045*shade,.19*shade,.027*shade,1.])
        uv.append([.5,1.])
        for k in (0,2):
            a=base+k
            triangles.extend([[a,a+1,a+2],[a+1,a+3,a+2]])
        triangles.append([base+4,base+5,base+6])
    v=np.asarray(vertices,dtype=np.float32)
    i=np.asarray(triangles,dtype=np.uint16)
    normals=np.zeros_like(v)
    face=np.cross(v[i[:,1]]-v[i[:,0]],v[i[:,2]]-v[i[:,0]])
    for k in range(3):
        np.add.at(normals,i[:,k],face)
    normals/=np.maximum(np.linalg.norm(normals,axis=1,keepdims=True),1e-12)
    return v,normals,np.asarray(colors,dtype=np.float32),np.asarray(uv,dtype=np.float32),i


def glb(path,geometry):
    v,n,c,uv,i=geometry
    payload=bytearray(); views=[]; accessors=[]
    def append(data,component,kind,target,limits=False):
        while len(payload)%4: payload.append(0)
        raw=data.tobytes()
        index=len(views)
        views.append({"buffer":0,"byteOffset":len(payload),"byteLength":len(raw),"target":target})
        payload.extend(raw)
        a={"bufferView":index,"componentType":component,"count":len(data),"type":kind}
        if limits:
            a.update(min=data.min(axis=0).tolist(),max=data.max(axis=0).tolist())
        accessors.append(a)
        return index
    pos=append(v.astype("<f4"),5126,"VEC3",34962,True)
    normal=append(n.astype("<f4"),5126,"VEC3",34962)
    color=append(c.astype("<f4"),5126,"VEC4",34962)
    tex=append(uv.astype("<f4"),5126,"VEC2",34962)
    inds=append(i.astype("<u2").reshape(-1),5123,"SCALAR",34963)
    doc={"asset":{"version":"2.0","generator":"AI Golfer original turf"},"scene":0,
         "scenes":[{"nodes":[0]}],"nodes":[{"mesh":0}],"meshes":[{"primitives":[
             {"attributes":{"POSITION":pos,"NORMAL":normal,"COLOR_0":color,"TEXCOORD_0":tex},
              "indices":inds,"material":0}]}],
         "materials":[{"name":"Turf","doubleSided":True,
             "pbrMetallicRoughness":{"baseColorFactor":[1,1,1,1],"metallicFactor":0,"roughnessFactor":.88}}],
         "buffers":[{"byteLength":len(payload)}],"bufferViews":views,"accessors":accessors}
    j=json.dumps(doc,separators=(",",":")).encode()
    j+=b" "*((-len(j))%4)
    payload.extend(b"\0"*((-len(payload))%4))
    path.write_bytes(struct.pack("<4sII",b"glTF",2,12+8+len(j)+8+len(payload))+
                     struct.pack("<I4s",len(j),b"JSON")+j+
                     struct.pack("<I4s",len(payload),b"BIN\0")+payload)


def build(out):
    out.mkdir(parents=True,exist_ok=True)
    entries=[]
    for role,seed,count,height,radius in (("rough",712,28,.09,.065),("fairway",713,36,.018,.055)):
        p=out/(role+"_original.glb")
        geometry=tuft(seed,count,height,radius)
        glb(p,geometry)
        entries.append({"role":role,"file":p.name,"sha256":hashlib.sha256(p.read_bytes()).hexdigest(),
            "source_url":"https://github.com/eparish1/ai-golfer",
            "license":"Original project-generated mesh; no third-party inputs",
            "generated_turf":True,"triangle_count":len(geometry[-1])})
    (out/"assets.generated.json").write_text(json.dumps({"schema_version":1,"assets":entries},indent=2)+"\n")
    return entries


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output-dir",type=Path,default=Path("data/vegetation"))
    a=p.parse_args()
    print(json.dumps(build(a.output_dir),indent=2))
