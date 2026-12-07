"""Fast preflight so a missing or mismatched back-nine export cannot trap a round."""
import json
import math
from pathlib import Path
import struct
import sys

HEADER=struct.Struct("<4sIIdd")


def validate(path,first,course="augusta"):
    path=Path(path)
    manifest=json.loads((path/"landscape.json").read_text())
    matching=f"{course}-front-nine" if first==1 else f"{course}-back-nine"
    if (manifest.get("course_id")!=matching or manifest.get("schema_version")!=1
            or [h.get("number") for h in manifest.get("holes",[])]!=list(range(first,first+9))):
        raise ValueError(f"{path} does not contain the required nine-hole layout")
    cache=path/"play_surface.bin"
    with cache.open("rb") as stream:
        magic,columns,rows,width,depth=HEADER.unpack(stream.read(HEADER.size))
    size=cache.stat().st_size
    ext=manifest.get("surface_extent_cm",[])
    if (magic!=b"GLF1" or not 1<=columns<=8192 or not 1<=rows<=8192
            or size!=HEADER.size+columns*rows or len(ext)!=2
            or not all(math.isfinite(x) and x>0 for x in (width,depth))
            or not all(math.isclose(x,y,rel_tol=1e-8,abs_tol=.001) for x,y in zip((width,depth),ext))):
        raise ValueError(f"{path} has a mismatched or invalid play surface")


if __name__=="__main__":
    try:
        if len(sys.argv)!=3:
            raise ValueError("Expected front-nine and back-nine export directories")
        validate(sys.argv[1],1)
        validate(sys.argv[2],10)
    except (OSError,ValueError,TypeError,KeyError,struct.error) as error:
        sys.exit("Can't start a full round: "+str(error))
