"""Replant a copy of the flower layout without rewriting the reference terrain."""
import argparse
import hashlib
import json
from pathlib import Path

import rasterio
from export_smooth_water import terrain_sampler
from hole12_landscape_design import planting


def export(manifest, viewpoint, output):
    manifest = Path(manifest).resolve()
    output = Path(output)
    raw = manifest.read_bytes()
    m = json.loads(raw)
    for key in ("heightmap_raw", "surface_texture"):
        if not isinstance(m.get(key), str) or Path(m[key]).name != m[key]:
            raise ValueError(f"Invalid local export path {key}")
    payload = (manifest.parent/m["heightmap_raw"]).read_bytes()
    sampler = terrain_sampler(m,payload)
    with rasterio.open(manifest.parent/m["surface_texture"]) as f:
        rgb=f.read().transpose(1,2,0)
    extent=tuple(v/100 for v in m["surface_extent_cm"])
    v=json.loads(Path(viewpoint).read_text())
    for point in ((v["x"],v["z"]),(v["target_x"],v["target_z"])):
        if any(abs(c*100)>=e/2 for c,e in zip(point,m["extent_cm"])):
            raise ValueError("Planting viewpoint does not belong to this landscape")
    plants=planting(rgb,extent,v,lambda x,y:float(sampler(100*x,100*y))/100)
    if not plants:
        raise ValueError("No terrain available for the new azalea beds")
    record=dict(schema_version=1,revision="bloom_v2",
                manifest_sha256=hashlib.sha256(raw).hexdigest(),
                heightfield_sha256=hashlib.sha256(payload).hexdigest(),plants=plants)
    output.parent.mkdir(parents=True,exist_ok=True)
    tmp=output.with_suffix(".tmp")
    tmp.write_text(json.dumps(record,separators=(",",":"),allow_nan=False))
    tmp.replace(output)
    print(f"{len(plants)} azaleas in {len({p['bed'] for p in plants})} patchy beds")
    return record


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--manifest",type=Path,required=True)
    p.add_argument("--viewpoint",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    export(a.manifest,a.viewpoint,a.output)
