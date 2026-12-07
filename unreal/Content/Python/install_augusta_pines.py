"""Update Augusta pines and, when all are generated, woodland broadleaf groups."""
import os
from pathlib import Path
import runpy
import unreal

here=Path(__file__).parent
pine=runpy.run_path(str(here/"augusta_pines.py"))
native=runpy.run_path(str(here/"native_tree_assets.py"))
manifest=Path(os.environ["AIGOLFER_LANDSCAPE_MANIFEST"])
target=os.environ["AIGOLFER_MAP_TARGET"]
marker=Path(os.environ["AIGOLFER_SETUP_MARKER"])
levels=unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
def stage(note):
    path=os.environ.get("AIGOLFER_PINE_UPDATE_STAGE")
    if path:
        Path(path).write_text(note+"\n")
    unreal.log(note)

stage("Load map: "+target)
if not levels.load_level(target):
    raise RuntimeError("Cannot load "+target)
scene=actors.get_all_level_actors()
landscapes=[a for a in scene if isinstance(a,unreal.Landscape)]
if len(landscapes)!=1:
    raise RuntimeError("Expected one landscape in "+target)
old=[]
broadleaf=[]
broadleaf_is_managed=True
tags={}
paths=[]
for actor in scene:
    label=actor.get_actor_label()
    if label.startswith(pine["STAGED"]):
        raise RuntimeError("Found an unfinished pine update; restore the map backup first.")
    is_pine=label=="AI Golfer - pine" or label.startswith(native["PREFIX"]+"pine ")
    is_broadleaf=label=="AI Golfer - broadleaf" or label.startswith(native["PREFIX"]+"broadleaf ")
    if not (is_pine or is_broadleaf):
        continue
    comp=actor.get_component_by_class(unreal.HierarchicalInstancedStaticMeshComponent)
    mesh=comp.get_editor_property("static_mesh") if comp else None
    if is_broadleaf:
        if mesh and mesh.get_path_name().startswith((
            "/Game/AIGolfer/Vegetation/broadleaf/","/Game/AIGolfer/Vegetation/Preview/broadleaf/")) and (
                "/polygon_v1/" in mesh.get_path_name() or native["generated_old"](actor)):
            broadleaf.append((actor,mesh))
        else:
            broadleaf_is_managed=False
        continue
    if not mesh or ("/polygon_v1/" not in mesh.get_path_name() and not native["generated_old"](actor)):
        raise RuntimeError("Refusing to replace unrecognized pine group "+label)
    old.append(actor)
    paths.append(mesh)
    tags.update({str(tag):tag for tag in actor.get_editor_property("tags")})
if not old:
    raise RuntimeError("No existing managed pine groups in "+target)
if len(paths)==len(pine["FORMS"]) and all(pine["is_new_pine"](mesh) for mesh in paths) and len(set(mesh.get_path_name() for mesh in paths))==len(paths):
    marker.write_text(target+"\n")
    unreal.log("Augusta pines already installed: "+target)
else:
    meshes=pine["import_meshes"]()
    # Persist assets before going near the existing actor groups.
    for mesh in meshes:
        if not unreal.EditorAssetLibrary.save_loaded_asset(mesh,only_if_is_dirty=True):
            raise RuntimeError("Cannot save Augusta pine "+mesh.get_path_name())
    material=meshes[0].get_material(0)
    if not material or not unreal.EditorAssetLibrary.save_loaded_asset(material,only_if_is_dirty=True):
        raise RuntimeError("Cannot save the Augusta pine material")
    stage("Place replacement pine groups: "+target)
    selected={"pine":meshes}
    # If an artist installed third-party broadleaf meshes, keep that understory
    # as-is. Otherwise preserve the exact broadleaf assets, just use fewer of
    # them for synthetic woodland; mapped specimens keep their old roles.
    broadleaf_tags={}
    if broadleaf and broadleaf_is_managed:
        selected["broadleaf"]=[]
        for actor,mesh in sorted(broadleaf,key=lambda pair:pair[0].get_actor_label()):
            old.append(actor)
            broadleaf_tags.update({str(tag):tag for tag in actor.get_editor_property("tags")})
            if not any(m.get_path_name()==mesh.get_path_name() for m in selected["broadleaf"]):
                selected["broadleaf"].append(mesh)
    refresh_mix="broadleaf" in selected
    added=native["place"](landscapes[0],manifest,selected,label_prefix=pine["STAGED"],
                         pine_dominant=refresh_mix)
    for actor in added:
        inherited=tags if actor.get_actor_label().startswith(pine["STAGED"]+"pine ") else broadleaf_tags
        for tag in actor.get_editor_property("tags"):
            inherited[str(tag)]=tag
        actor.set_editor_property("tags",list(inherited.values()))
    for actor in old:
        if not actors.destroy_actor(actor):
            raise RuntimeError("Pine replacement did not complete; do not save this map.")
    for actor in added:
        actor.set_actor_label(native["PREFIX"]+actor.get_actor_label().removeprefix(pine["STAGED"]))
    stage("Save updated map: "+target)
    if not levels.save_current_level():
        raise RuntimeError("Cannot save updated Augusta map "+target)
    marker.write_text(target+"\n")
    unreal.log("Refreshed Augusta pines"+(" and generated woodland mix" if refresh_mix else "")+": "+target)
