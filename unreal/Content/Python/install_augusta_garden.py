"""Swap only matching project-built plant meshes in existing Augusta maps."""
import json
import os
from pathlib import Path
import runpy

import unreal

TARGETS={
    "/Game/Maps/AugustaFrontNine":"Front",
    "/Game/Maps/AugustaBackNine":"Back",
    "/Game/Maps/AugustaBackNineSmooth":"Back",
}
ROOT="/Game/AIGolfer/Vegetation"
REVISION="augusta_garden_v1"


def expected_label(side,role):
    if role=="camellia_rose":
        return ("AI Golfer - No. 10 Camellia shrubs",) if side=="Back" else ()
    detail="AI Golfer - "+side+" Nine Detail - "+role
    if role.startswith("azalea_"):
        return (detail,"AI Golfer - "+role)
    return (detail,)


def legacy_revisions(role):
    # Earlier benchmark v1 flowers don't share the same bounds and placement.
    if role.startswith("azalea_"):
        return ("bloom_v2",)
    return ("camellia_v1",) if role=="camellia_rose" else ("hole_botany_v1",)


def install(target,asset_manifest):
    if target not in TARGETS:
        raise RuntimeError("Garden updater only supports the three Augusta maps")
    entries=json.loads(Path(asset_manifest).read_text()).get("assets",[])
    if not entries or any(a.get("asset_revision")!=REVISION for a in entries):
        raise RuntimeError("This update needs the generated Augusta garden manifest")
    by_role={a["role"]:a for a in entries}
    labels={label:role for role in by_role for label in expected_label(TARGETS[target],role)}
    levels=unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    library=unreal.EditorAssetLibrary
    if not levels.load_level(target):
        raise RuntimeError("Cannot open "+target)
    pending=[]
    matched=0
    for actor in actors.get_all_level_actors():
        role=labels.get(actor.get_actor_label())
        if not role:
            continue
        for component in actor.get_components_by_class(unreal.HierarchicalInstancedStaticMeshComponent):
            old=component.get_editor_property("static_mesh")
            if not isinstance(old,unreal.StaticMesh) or component.get_instance_count()<1:
                continue
            path=old.get_path_name()
            root=ROOT+"/"+role+"/"
            if path.startswith(root+REVISION+"/"):
                matched+=component.get_instance_count()
            elif path.startswith(tuple(root+rev+"/" for rev in legacy_revisions(role))):
                pending.append((role,component,old,component.get_instance_count()))
    if not pending:
        if not matched:
            raise RuntimeError("No known Augusta planting groups were found. No map changes were made.")
        return matched,0

    opts={"AIGOLFER_VEGETATION_MANIFEST":str(Path(asset_manifest).resolve()),
          "AIGOLFER_SKIP_GENERATED_TURF":"1",
          "AIGOLFER_VEGETATION_ROLES":",".join(sorted({p[0] for p in pending}))}
    prior={k:os.environ.get(k) for k in opts}
    try:
        os.environ.update(opts)
        runpy.run_path(str(Path(__file__).with_name("import_vegetation.py")),run_name="__main__")
    finally:
        for k,value in prior.items():
            if value is None: os.environ.pop(k,None)
            else: os.environ[k]=value
    meshes={}
    for role,_,_,_ in pending:
        if role in meshes:
            continue
        key="AIGOLFER_"+("" if role.startswith(("azalea_","camellia_")) else "HOLE_")+role.upper()+"_MESH"
        path=os.environ.get(key,"")
        if not path.startswith(ROOT+"/"+role+"/"+REVISION+"/"):
            raise RuntimeError("Did not import the expected garden revision for "+role)
        mesh=library.load_asset(path)
        if not isinstance(mesh,unreal.StaticMesh):
            raise RuntimeError("Did not import a static mesh for "+role)
        if unreal.GolfLandscapeLibrary.count_mesh_triangles(mesh,0)!=by_role[role]["triangle_count"]:
            raise RuntimeError("Imported mesh triangle count differs for "+role)
        meshes[role]=mesh
    if not library.save_directory(ROOT,only_if_is_dirty=True,recursive=True):
        raise RuntimeError("Could not save replacement assets")

    changed=[]
    try:
        for role,component,old,count in pending:
            # Swap mesh in-place; the authored instance placement, transforms,
            # culling and collision settings are not reconstructed.
            component.modify()
            if not component.set_static_mesh(meshes[role]):
                raise RuntimeError("Unable to replace garden mesh for "+role)
            changed.append((component,old))
            if component.get_instance_count()!=count:
                raise RuntimeError("Garden replacement changed an instance count")
        if not levels.save_current_level():
            raise RuntimeError("Could not save Augusta garden update")
    except Exception:
        for component,old in reversed(changed):
            component.set_static_mesh(old)
        raise
    total=sum(count for _,_,_,count in pending)
    return matched+total,total


if __name__=="__main__":
    target=os.environ["AIGOLFER_MAP_TARGET"]
    count,changed=install(target,os.environ["AIGOLFER_GARDEN_ASSETS"])
    unreal.log(f"Augusta garden: {count} instances with new assets ({changed} swapped in place)")
    Path(os.environ["AIGOLFER_SETUP_MARKER"]).write_text(target+"\n")
