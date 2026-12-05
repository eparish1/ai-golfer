"""Original textured grass geometry; no third-party blade photographs."""
import hashlib
import json
from pathlib import Path
import numpy as np
import rasterio
from build_turf_meshes import tuft,glb

OUT=Path("data/vegetation/textured_turf_v1")
SPECS={"rough":(32,.055,.16,1.15),"fairway":(32,.013,.12,.85),"fringe":(28,.022,.12,.95)}

def geometry(role):
    count,height,radius,width=SPECS[role]
    seed=821+list(SPECS).index(role)
    v,n,c,uv,i=tuft(seed,count,height,radius)
    rng=np.random.default_rng(seed+100)
    # Stratified disk roots avoid the arbitrary clumps of the previous meshes.
    for k in range(count):
        sl=slice(7*k,7*k+7)
        root=(v[7*k]+v[7*k+1])/2
        r=radius*np.sqrt((k+.5)/count)
        phi=k*np.pi*(3-np.sqrt(5))+rng.uniform(-.13,.13)
        v[sl,0]=(v[sl,0]-root[0])*width+r*np.cos(phi)
        v[sl,2]=(v[sl,2]-root[2])*width+r*np.sin(phi)
    n=np.zeros_like(v)
    f=np.cross(v[i[:,1]]-v[i[:,0]],v[i[:,2]]-v[i[:,0]])
    for k in range(3):
        np.add.at(n,i[:,k],f)
    n/=np.maximum(np.linalg.norm(n,axis=1,keepdims=True),1e-12)
    return v,n,c,uv,i

def blade_texture():
    """Linear RGB modulation with fine longitudinal veins and midrib."""
    u=np.linspace(0,1,64)[None,:]
    v=np.linspace(0,1,256)[:,None]
    veins=np.cos(2*np.pi*(u*7+.10*np.sin(v*14)))
    mid=np.exp(-((u-.5)/.045)**2)
    edges=np.exp(-u*24)+np.exp(-(1-u)*24)
    grain=np.random.default_rng(918).normal(0,.015,(256,64))
    shade=np.clip(.84+.07*veins+.07*mid-.10*edges+grain,.58,1)
    return np.rint(np.stack([shade,shade,np.clip(shade*.96,0,1)])*255).astype(np.uint8)

def build(out=OUT):
    out.mkdir(parents=True,exist_ok=True)
    texture=out/"blade_veins_v1.png"
    with rasterio.open(texture,"w",driver="PNG",width=64,height=256,count=3,dtype="uint8") as ds:
        ds.write(blade_texture())
    digest=hashlib.sha256(texture.read_bytes()).hexdigest()
    entries=[]
    for role in SPECS:
        path=out/(role+"_textured_v1.glb")
        geo=geometry(role)
        glb(path,geo)
        entries.append({"role":role,"file":path.name,"sha256":hashlib.sha256(path.read_bytes()).hexdigest(),
            "source_url":"https://github.com/eparish1/ai-golfer","license":"Original generated geometry and blade texture",
            "generated_turf":True,"asset_revision":"textured_v1","triangle_count":len(geo[-1]),
            "blade_texture":texture.name,"dependencies":{texture.name:digest}})
    (out/"assets.json").write_text(json.dumps({"schema_version":1,"assets":entries},indent=2)+"\n")
    return entries

if __name__=="__main__":
    print(json.dumps(build(),indent=2))
