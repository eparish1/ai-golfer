"""Export only Hogan Bridge from the existing Unreal terrain (no terrain writes)."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import numpy as np
from bridge_geometry import build_bridge

def export(manifest_path, config_path):
    manifest_path=Path(manifest_path).resolve()
    manifest_bytes=manifest_path.read_bytes()
    m=json.loads(manifest_bytes)
    if m.get("schema_version")!=1 or m.get("units")!="cm":
        raise ValueError("Expected an existing Unreal landscape manifest in cm")
    size=int(m["size"])
    sx,sy,sz=map(float,m["scale"])
    ex,ey=map(float,m["extent_cm"])
    if size not in (253,505,1009,2017) or not all(math.isfinite(v) and v>0 for v in (sx,sy,sz,ex,ey)):
        raise ValueError("Invalid landscape dimensions")
    if not (math.isclose(ex,sx*(size-1),rel_tol=1e-8) and math.isclose(ey,sy*(size-1),rel_tol=1e-8)):
        raise ValueError("Landscape scale and extent disagree")
    raw=(manifest_path.parent/m["heightmap_raw"]).resolve()
    if not raw.is_relative_to(manifest_path.parent):
        raise ValueError("Heightfield must be next to manifest")
    payload=raw.read_bytes()
    if len(payload)!=2*size*size:
        raise ValueError("Unexpected heightfield byte count")
    heights=(np.frombuffer(payload,dtype="<u2").astype(float).reshape(size,size)-32768)*sz/128/100
    def terrain_height(x,y):
        gx,gy=100*x/sx+(size-1)/2,100*y/sy+(size-1)/2
        if not (0<=gx<=size-1 and 0<=gy<=size-1):
            raise ValueError("Bridge endpoint lies outside saved landscape")
        ix,iy=min(int(gx),size-2),min(int(gy),size-2)
        u,v=gx-ix,gy-iy
        return float((1-v)*((1-u)*heights[iy,ix]+u*heights[iy,ix+1])+v*((1-u)*heights[iy+1,ix]+u*heights[iy+1,ix+1]))
    config=json.loads(Path(config_path).read_text())
    bridge=build_bridge(config,m["georeference"],terrain_height)
    result={"schema_version":1,"manifest_sha256":hashlib.sha256(manifest_bytes).hexdigest(),
            "heightfield_sha256":hashlib.sha256(payload).hexdigest(),"bridge":bridge}
    target=manifest_path.parent/"bridge-install.json"
    tmp=target.with_suffix(".tmp")
    tmp.write_text(json.dumps(result,separators=(",",":")))
    tmp.replace(target)
    print(f"Hogan Bridge: {bridge['span_cm']/100:.2f} m span; {len(bridge['triangles'])//3:,} triangles; {target}")
    print("Source: "+bridge["source"])
    return result

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--manifest",type=Path,default=Path("data/unreal/hole12/landscape.json"))
    p.add_argument("--config",type=Path,default=Path("data/hole12/bridge-config.json"))
    a=p.parse_args()
    export(a.manifest,a.config)
