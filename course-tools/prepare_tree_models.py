"""Run in Blender background mode to prepare single-mesh textured tree GLBs."""
import hashlib
import json
from pathlib import Path
import sys
import bpy

ASSETS={"pine":"pine_tree_01","broadleaf":"tree_small_02"}
ROOT=Path.cwd()/ "data/vegetation"
BUDGET=24000

def count(obj):
    obj.data.calc_loop_triangles()
    return len(obj.data.loop_triangles)

def prepare(role,slug):
    source=ROOT/"source"/role/(slug+".gltf")
    if not source.is_file():
        raise RuntimeError("Run fetch_tree_models.py first: "+str(source))
    print(f"{role}: importing {source}",flush=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(source))
    meshes=[o for o in bpy.context.scene.objects if o.type=="MESH"]
    if not meshes:
        raise RuntimeError("No geometry: "+slug)
    counts=[count(o) for o in meshes]
    before=sum(counts)
    print(f"{role}: imported {len(meshes)} mesh components, {before:,} triangles",flush=True)
    if any(n==0 for n in counts):
        raise RuntimeError("Empty mesh component: "+slug)
    # Allocate proportional triangle budgets, with a modest floor to retain
    # small components such as trunks. Reduce before joining to bound BMesh size.
    floor=min(512,BUDGET//(2*len(meshes)))
    budgets=[min(n,floor+int((BUDGET-floor*len(meshes))*n/before)) for n in counts]
    for index,(obj,n,budget) in enumerate(zip(meshes,counts,budgets),1):
        print(f"{role}: component {index}/{len(meshes)} {obj.name}: {n:,} triangles, target {budget:,}",flush=True)
        bpy.ops.object.select_all(action="DESELECT")
        world=obj.matrix_world.copy()
        obj.parent=None
        obj.matrix_world=world
        obj.select_set(True)
        bpy.context.view_layer.objects.active=obj
        bpy.ops.object.transform_apply(location=True,rotation=True,scale=True)
        if before>BUDGET and n>budget:
            print(f"{role}: starting collapse decimation (no planar pass)",flush=True)
            mod=obj.modifiers.new("Triangle budget","DECIMATE")
            mod.decimate_type="COLLAPSE"
            mod.ratio=max(1.0/n,min(1.,budget/n*.95))
            bpy.ops.object.modifier_apply(modifier=mod.name)
        reduced=count(obj)
        print(f"{role}: component {index} finished: {reduced:,} triangles",flush=True)
        if reduced==0:
            raise RuntimeError("Decimation removed component: "+obj.name)
        # Drop orphaned high-resolution mesh data before the next component.
        for mesh in list(bpy.data.meshes):
            if mesh.users==0:
                bpy.data.meshes.remove(mesh)
    total=sum(count(o) for o in meshes)
    if total>30000:
        raise RuntimeError(f"{role}: component reduction did not meet 30k budget ({total:,}); use a lower-poly source asset")
    print(f"{role}: joining {len(meshes)} reduced components ({total:,} triangles)",flush=True)
    bpy.ops.object.select_all(action="DESELECT")
    for obj in meshes:
        obj.select_set(True)
    bpy.context.view_layer.objects.active=meshes[0]
    if len(meshes)>1:
        bpy.ops.object.join()
    obj=bpy.context.object
    obj.name=role+"_realistic_v1"
    after=count(obj)
    if not 0<after<=30000:
        raise RuntimeError(f"{role}: geometry budget not met ({after})")
    out=ROOT/"realistic_v1"
    out.mkdir(parents=True,exist_ok=True)
    path=out/(role+"_realistic_v1.glb")
    print(f"{role}: exporting GLB ({after:,} triangles)",flush=True)
    bpy.ops.export_scene.gltf(filepath=str(path),export_format="GLB",use_selection=True)
    print(f"{role}: {before} -> {after} triangles; {path}",flush=True)
    return {"role":role,"file":path.name,"sha256":hashlib.sha256(path.read_bytes()).hexdigest(),
            "source_url":"https://polyhaven.com/a/"+slug,"license":"CC0",
            "asset_revision":"realistic_v1","generate_lods":True,"triangle_count":after}

def cached_role(role,slug):
    out=ROOT/"realistic_v1"
    record=out/(role+".prepared.json")
    try:
        e=json.loads(record.read_text())
        p=out/e["file"]
        source=ROOT/"source"/role/(slug+".gltf")
        if (e["role"]==role and e["file"]==role+"_realistic_v1.glb"
                and e["asset_revision"]=="realistic_v1" and 0<e["triangle_count"]<=30000
                and e["source_gltf_sha256"]==hashlib.sha256(source.read_bytes()).hexdigest()
                and e["preparer_sha256"]==hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
                and e["sha256"]==hashlib.sha256(p.read_bytes()).hexdigest()):
            print(f"{role}: reusing completed prepared mesh",flush=True)
            return e
    except (OSError,ValueError,KeyError,TypeError):
        pass
    e=prepare(role,slug)
    e["source_gltf_sha256"]=hashlib.sha256((ROOT/"source"/role/(slug+".gltf")).read_bytes()).hexdigest()
    e["preparer_sha256"]=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    temp=record.with_suffix(".tmp")
    temp.write_text(json.dumps(e,indent=2)+"\n")
    temp.replace(record)
    return e

if __name__=="__main__":
    entries=[cached_role(role,slug) for role,slug in ASSETS.items()]
    target=ROOT/"realistic_v1"/"assets.json"
    temp=target.with_suffix(".tmp")
    temp.write_text(json.dumps({"schema_version":1,"assets":entries},indent=2)+"\n")
    temp.replace(target)
