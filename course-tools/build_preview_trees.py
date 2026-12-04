"""Original low-poly preview trees, not photorealistic production assets."""
import hashlib
import json
from pathlib import Path
import numpy as np
from build_turf_meshes import glb


def tree(role):
    rng = np.random.default_rng(71 if role == "pine" else 72)
    verts, colors, uv, triangles = [], [], [], []

    def tier(y0, y1, r0, r1, color, n=10, cx=0., cz=0.):
        # Y-up glTF geometry; bottom of trunk is at ground level.
        base = len(verts)
        phase = rng.uniform(0, 2*np.pi)
        for y, radius in ((y0, r0), (y1, r1)):
            for k in range(n):
                a = phase + 2*np.pi*k/n
                verts.append([cx+radius*np.cos(a), y, cz+radius*np.sin(a)])
                shade = rng.uniform(.82, 1.12)
                colors.append([*(np.array(color)*shade), 1.])
                uv.append([k/n, float(y == y1)])
        for k in range(n):
            a, b = base+k, base+(k+1)%n
            c, d = a+n, b+n
            triangles.extend([[a,c,b],[b,c,d]])
        # Close both ends. No coincident zero-radius tips.
        for k in range(1,n-1):
            triangles.extend([[base,base+k,base+k+1],
                              [base+n,base+n+k+1,base+n+k]])

    tier(0, .89, .022, .006, (.12,.066,.033), n=8)
    if role == "pine":
        for k in range(7):
            y = .24+.085*k
            r = .145*(1-.105*k)
            tier(y,y+.035,r*.62,r,(.035,.115,.023))
            tier(y+.035,min(.995,y+.25),r,.006,(.045,.16,.028))
    else:
        for k in range(9):
            a = k*2.39996
            y = .46+.036*k
            x,z = .11*np.cos(a),.11*np.sin(a)
            tier(y,y+.10,.035,.14,(.05,.17,.035),cx=x,cz=z)
            tier(y+.10,min(.995,y+.27),.14,.025,(.065,.22,.042),cx=x,cz=z)
        tier(.72,1.,.13,.012,(.07,.22,.04))
    v = np.asarray(verts,dtype=np.float32)
    i = np.asarray(triangles,dtype=np.uint16)
    normals=np.zeros_like(v)
    face=np.cross(v[i[:,1]]-v[i[:,0]],v[i[:,2]]-v[i[:,0]])
    for k in range(3):
        np.add.at(normals,i[:,k],face)
    normals/=np.maximum(np.linalg.norm(normals,axis=1,keepdims=True),1e-12)
    return v,normals,np.asarray(colors,dtype=np.float32),np.asarray(uv,dtype=np.float32),i


def build(out=Path("data/vegetation/preview")):
    out.mkdir(parents=True,exist_ok=True)
    entries=[]
    for role in ("pine","broadleaf"):
        p=out/(role+"_preview.glb")
        geo=tree(role)
        glb(p,geo)
        entries.append({"role":role,"file":p.name,
            "sha256":hashlib.sha256(p.read_bytes()).hexdigest(),
            "source_url":"https://github.com/eparish1/ai-golfer",
            "license":"Original project-generated preview geometry",
            "preview_tree":True,"triangle_count":len(geo[-1])})
    (out/"assets.json").write_text(json.dumps({"schema_version":1,"assets":entries},indent=2)+"\n")
    return entries


if __name__=="__main__":
    print(json.dumps(build(),indent=2))
