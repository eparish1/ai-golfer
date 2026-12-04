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
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(source))
    meshes=[o for o in bpy.context.scene.objects if o.type=="MESH"]
    if not meshes:
        raise RuntimeError("No geometry: "+slug)
    bpy.ops.object.select_all(action="DESELECT")
    for obj in meshes:
        # Preserve placement even for nested glTF nodes.
        world=obj.matrix_world.copy()
        obj.parent=None
        obj.matrix_world=world
        obj.select_set(True)
    bpy.context.view_layer.objects.active=meshes[0]
    bpy.ops.object.transform_apply(location=True,rotation=True,scale=True)
    if len(meshes)>1:
        bpy.ops.object.join()
    obj=bpy.context.object
    obj.name=role+"_realistic_v1"
    before=count(obj)
    if before>BUDGET:
        # Planar reduction first retains many foliage cards and UV seams.
        mod=obj.modifiers.new("Planar simplification","DECIMATE")
        mod.decimate_type="DISSOLVE"
        mod.angle_limit=0.035
        mod.delimit={"MATERIAL","UV","SEAM"}
        bpy.ops.object.modifier_apply(modifier=mod.name)
    if count(obj)>BUDGET:
        mod=obj.modifiers.new("Triangle budget","DECIMATE")
        mod.ratio=min(1.,BUDGET/count(obj)*.95)
        bpy.ops.object.modifier_apply(modifier=mod.name)
    after=count(obj)
    if not 0<after<=30000:
        raise RuntimeError(f"{role}: geometry budget not met ({after})")
    out=ROOT/"realistic_v1"
    out.mkdir(parents=True,exist_ok=True)
    path=out/(role+"_realistic_v1.glb")
    bpy.ops.export_scene.gltf(filepath=str(path),export_format="GLB",use_selection=True)
    print(f"{role}: {before} -> {after} triangles; {path}",flush=True)
    return {"role":role,"file":path.name,"sha256":hashlib.sha256(path.read_bytes()).hexdigest(),
            "source_url":"https://polyhaven.com/a/"+slug,"license":"CC0",
            "asset_revision":"realistic_v1","generate_lods":True,"triangle_count":after}

if __name__=="__main__":
    entries=[prepare(role,slug) for role,slug in ASSETS.items()]
    (ROOT/"realistic_v1"/"assets.json").write_text(json.dumps({"schema_version":1,"assets":entries},indent=2)+"\n")
