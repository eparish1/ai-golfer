"""Export compact runtime classification from the existing terrain bundle."""
import json
import struct
import sys
from pathlib import Path
import numpy as np
import rasterio
from surface_map import PALETTE

ORDER=("rough","fairway","tee","green","bunker","water","path","woodland")
def export(manifest):
    path=Path(manifest)
    m=json.loads(path.read_text())
    with rasterio.open(path.parent/m["surface_texture"]) as ds:
        rgb=ds.read().transpose(1,2,0)
    rows,cols=rgb.shape[:2]
    labels=np.full((rows,cols),255,np.uint8)
    for k,name in enumerate(ORDER):
        labels[np.all(rgb==PALETTE[name],axis=2)]=k
    if np.any(labels==255):
        raise ValueError("Unclassified surface pixels")
    width,depth=m["surface_extent_cm"]
    data=struct.pack("<4sIIdd",b"GLF1",cols,rows,width,depth)+labels.tobytes()
    target=path.parent/"play_surface.bin"
    tmp=target.with_suffix(".tmp")
    tmp.write_bytes(data)
    tmp.replace(target)
    print("Golf surface:",target,cols,rows)
if __name__=="__main__":
    export(sys.argv[1])
