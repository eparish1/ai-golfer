"""Install only versioned coastal tree groups on a validated Pebble landscape."""
import hashlib
import json
import math
import os
from pathlib import Path
import runpy

import unreal

FORMS=("swept","spreading","upright")
PREFIX="AI Golfer - Pebble coastal v1 "
TAG="AIGolferPebbleCoastalV1"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def install(landscape,manifest):
    api=unreal.GolfLandscapeLibrary
    m=json.loads(manifest.read_text())
    if m.get("course_id") not in ("pebble-front-nine","pebble-back-nine"):
        raise RuntimeError("Refusing to install coastal trees on a non-Pebble course")
    data=json.loads((manifest.parent/"pebble-coastal-trees.json").read_text())
    if (data["schema_version"]!=1 or data["manifest_sha256"]!=digest(manifest) or
            data["terrain_sha256"]!=digest(manifest.parent/m["heightmap_raw"])):
        raise RuntimeError("Pebble tree placements do not match this landscape")
    records=data["placements"]
    if not 1<=len(records)<=500: raise RuntimeError("Invalid Pebble tree budget")
    center,extent=landscape.get_actor_bounds(False)
    expected=m["extent_cm"]
    if any(abs(2*a-b)>max(200,b*.01) for a,b in zip((extent.x,extent.y),expected)):
        raise RuntimeError("Pebble landscape bounds do not match the export")
    groups={form:[] for form in FORMS}
    for r in records:
        loc=r["location_cm"]
        if (r["form"] not in groups or len(loc)!=3 or not all(math.isfinite(v) for v in loc)
            or abs(loc[0])>expected[0]/2 or abs(loc[1])>expected[1]/2
            or not 650<=r["height_cm"]<=1800):
            raise RuntimeError("Invalid Pebble tree position or model")
        groups[r["form"]].append(r)

    actor_system=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    old={}
    for actor in actor_system.get_all_level_actors():
        label=actor.get_actor_label()
        if label.startswith(PREFIX):
            form=label.removeprefix(PREFIX)
            if (form not in groups or form in old
                or not any(str(tag)==TAG for tag in actor.get_editor_property("tags"))):
                raise RuntimeError("Unrecognized Pebble tree group; original map not changed")
            comp=actor.get_component_by_class(unreal.HierarchicalInstancedStaticMeshComponent)
            if (not comp or comp.get_instance_count()!=len(groups[form])
                or not comp.get_editor_property("static_mesh")
                or f"/pebble_cypress_v1_{form}/" not in comp.get_editor_property("static_mesh").get_path_name()):
                raise RuntimeError("Pebble tree group differs from the current bake")
            old[form]=actor
    if old:
        if set(old)!={k for k,v in groups.items() if v}:
            raise RuntimeError("Found a partial coastal tree setup; refusing to save duplicates")
        unreal.log(f"Pebble coastal trees already installed: {len(records)}")
        return

    here=Path(__file__).parent
    root=Path(unreal.Paths.project_dir()).resolve().parent
    assets=root/"data/vegetation/pebble-coastal-v1"
    keys=("AIGOLFER_VEGETATION_MANIFEST","AIGOLFER_VEGETATION_ROLES",
          "AIGOLFER_TREE_MESH","AIGOLFER_SKIP_GENERATED_TURF")
    prior={k:os.environ.get(k) for k in keys}
    meshes={}
    lib=unreal.EditorAssetLibrary
    try:
        os.environ["AIGOLFER_VEGETATION_ROLES"]="pine"
        os.environ["AIGOLFER_SKIP_GENERATED_TURF"]="1"
        for form,items in groups.items():
            if not items:continue
            os.environ["AIGOLFER_VEGETATION_MANIFEST"]=str(assets/(form+".json"))
            os.environ.pop("AIGOLFER_TREE_MESH",None)
            runpy.run_path(str(here/"import_vegetation.py"),run_name="__main__")
            mesh=lib.load_asset(os.environ["AIGOLFER_TREE_MESH"])
            if (not isinstance(mesh,unreal.StaticMesh) or f"/pebble_cypress_v1_{form}/" not in mesh.get_path_name()
                or api.count_mesh_triangles(mesh,0)>3000 or not lib.save_loaded_asset(mesh,only_if_is_dirty=True)):
                raise RuntimeError("Invalid saved coastal tree mesh: "+form)
            meshes[form]=mesh
    finally:
        for key,value in prior.items():
            if value is None:os.environ.pop(key,None)
            else:os.environ[key]=value

    added=[]
    origin_z=landscape.get_actor_location().z
    try:
        for form,mesh in meshes.items():
            items=groups[form]
            positions=[unreal.Vector(run["location_cm"][0]+center.x,run["location_cm"][1]+center.y,
                       run["location_cm"][2]+origin_z) for run in items]
            actor=api.place_trees(mesh,positions,[r["height_cm"] for r in items],PREFIX+form,47000.,True)
            if not actor:raise RuntimeError("Could not place coastal trees: "+form)
            added.append(actor)
            actor.set_editor_property("tags",[unreal.Name("AIGolferNativeTree"),unreal.Name(TAG)])
    except Exception:
        for actor in added: actor_system.destroy_actor(actor)
        raise
    unreal.log(f"Pebble coastal trees installed: {len(records)} in {len(added)} instanced groups")
