"""Short-range, lower triangle turf tufts for the independent LiDAR benchmark."""
import hashlib
import json
from pathlib import Path
from build_turf_meshes import tuft,glb

OUT=Path("data/vegetation/benchmark_turf")
def build(out=OUT):
    out.mkdir(parents=True,exist_ok=True)
    entries=[]
    for role,seed,count,height,radius in (("rough",712,16,.065,.09),("fairway",713,20,.012,.065)):
        p=out/(role+"_turf_v2.glb")
        geo=tuft(seed,count,height,radius)
        glb(p,geo)
        entries.append({"role":role,"file":p.name,"sha256":hashlib.sha256(p.read_bytes()).hexdigest(),
                        "source_url":"https://github.com/eparish1/ai-golfer","license":"Original project-generated geometry",
                        "generated_turf":True,"asset_revision":"turf_v2","triangle_count":len(geo[-1])})
    target=out/"assets.json"
    target.write_text(json.dumps({"schema_version":1,"assets":entries},indent=2)+"\n")
    return entries
if __name__=="__main__":
    print(json.dumps(build(),indent=2))
