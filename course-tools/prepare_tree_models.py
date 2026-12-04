"""Run in Blender background mode to prepare single-mesh textured tree GLBs."""
import hashlib
import json
from pathlib import Path
import os
import random
import struct
import bpy
import bmesh

ASSETS={"pine":"pine_tree_01","broadleaf":"tree_small_02"}
ROOT=Path.cwd()/ "data/vegetation"
BUDGET=24000

def count(obj):
    obj.data.calc_loop_triangles()
    return len(obj.data.loop_triangles)

def collapse(obj,target,max_passes=3):
    """Decimate against measured triangle counts, not Blender's requested ratio."""
    for attempt in range(1,max_passes+1):
        n=count(obj)
        if n<=target:
            break
        mod=obj.modifiers.new("Triangle budget","DECIMATE")
        mod.decimate_type="COLLAPSE"
        mod.use_collapse_triangulate=True
        mod.ratio=max(1./n,min(.95,target/n*.90))
        print(f"{obj.name}: collapse pass {attempt}, {n:,} triangles -> target {target:,}",flush=True)
        bpy.ops.object.modifier_apply(modifier=mod.name)
        reduced=count(obj)
        print(f"{obj.name}: collapse result {reduced:,} triangles",flush=True)
        if reduced<=0:
            raise RuntimeError("Decimation removed all geometry: "+obj.name)
        if reduced>=n:
            break

def prune_small_islands(obj,target):
    """Thin disconnected tiny foliage islands only after mesh collapse stalls.

    Keep connected trunk/branch geometry intact. Deterministic random order
    distributes thinning instead of stripping one contiguous region.
    """
    n=count(obj)
    if n<=target:
        return
    if n>300000:
        raise RuntimeError("Mesh still too large for bounded island thinning: "+str(n))
    bm=bmesh.new()
    try:
        bm.from_mesh(obj.data)
        bm.verts.ensure_lookup_table()
        seen=set()
        islands=[]
        for v in bm.verts:
            if v in seen:
                continue
            stack=[v]
            seen.add(v)
            component=[]
            faces=set()
            while stack:
                p=stack.pop()
                component.append(p)
                faces.update(p.link_faces)
                for e in p.link_edges:
                    q=e.other_vert(p)
                    if q not in seen:
                        seen.add(q)
                        stack.append(q)
            triangles=sum(len(face.verts)-2 for face in faces)
            # Keep larger connected structures; thin only tiny loose islands.
            if 0<triangles<=32:
                islands.append((component,triangles))
        random.Random(29).shuffle(islands)
        remove=[]
        remaining=n
        for verts,triangles in islands:
            if remaining<=target:
                break
            if remaining-triangles<=0:
                continue
            remove.extend(verts)
            remaining-=triangles
        if remaining>target:
            print(f"{obj.name}: small-island thinning cannot reach target; {remaining:,} triangles would remain",flush=True)
        if remove:
            bmesh.ops.delete(bm,geom=remove,context="VERTS")
            bm.to_mesh(obj.data)
            obj.data.update()
            print(f"{obj.name}: thinned disconnected small islands: {n:,} -> {count(obj):,} triangles",flush=True)
    finally:
        bm.free()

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
            collapse(obj,budget)
            if count(obj)>budget:
                prune_small_islands(obj,budget)
        reduced=count(obj)
        print(f"{role}: component {index} finished: {reduced:,} triangles",flush=True)
        if reduced==0:
            raise RuntimeError("Decimation removed component: "+obj.name)
        # Drop orphaned high-resolution mesh data before the next component.
        for mesh in list(bpy.data.meshes):
            if mesh.users==0:
                bpy.data.meshes.remove(mesh)
    total=sum(count(o) for o in meshes)
    if total>300000:
        raise RuntimeError(f"{role}: component reduction left too much geometry ({total:,})")
    print(f"{role}: joining {len(meshes)} reduced components ({total:,} triangles)",flush=True)
    bpy.ops.object.select_all(action="DESELECT")
    for obj in meshes:
        obj.select_set(True)
    bpy.context.view_layer.objects.active=meshes[0]
    if len(meshes)>1:
        bpy.ops.object.join()
    obj=bpy.context.object
    obj.name=role+"_realistic_v1"
    if count(obj)>BUDGET:
        collapse(obj,BUDGET)
        if count(obj)>BUDGET:
            prune_small_islands(obj,BUDGET)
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

def glb_triangles(path):
    """Verify a legacy prepared GLB's indexed triangle primitives."""
    with path.open("rb") as f:
        magic,version,length=struct.unpack("<4sII",f.read(12))
        size,kind=struct.unpack("<I4s",f.read(8))
        if magic!=b"glTF" or version!=2 or length!=path.stat().st_size or kind!=b"JSON" or size>16*1024*1024 or size>length-20:
            raise ValueError("Invalid GLB header")
        data=json.loads(f.read(size))
    if len(data["meshes"])!=1:
        raise ValueError("Expected one exported mesh")
    total=0
    for p in data["meshes"][0]["primitives"]:
        if p.get("mode",4)!=4 or "indices" not in p:
            raise ValueError("Expected indexed triangle list")
        n=data["accessors"][p["indices"]]["count"]
        if n<=0 or n%3:
            raise ValueError("Invalid triangle indices")
        total+=n//3
    if not 0<total<=30000:
        raise ValueError(f"Legacy GLB outside triangle budget: {total}")
    return total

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
    # A run predating per-role checkpoints may have exported a good pine
    # before failing on broadleaf. Adopt only on explicit user opt-in.
    p=out/(role+"_realistic_v1.glb")
    if os.environ.get("AIGOLFER_REUSE_LEGACY_TREE")=="1" and not record.exists() and p.is_file():
        try:
            triangles=glb_triangles(p)
        except (OSError,ValueError,KeyError,TypeError,IndexError,struct.error):
            e=prepare(role,slug)
        else:
            print(f"{role}: adopting existing legacy GLB ({triangles:,} triangles)",flush=True)
            e={"role":role,"file":p.name,"sha256":hashlib.sha256(p.read_bytes()).hexdigest(),
                "source_url":"https://polyhaven.com/a/"+slug,"license":"CC0","asset_revision":"realistic_v1",
                "generate_lods":True,"triangle_count":triangles,"legacy_reuse":True}
    else:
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
