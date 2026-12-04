"""Replace preview trees in an existing Hole12 level with versioned textured meshes.

Back up Hole12.umap first. Terrain, lighting and other planting are untouched.
"""
import json
import os
from pathlib import Path
import runpy
import unreal

ROOT=Path(unreal.Paths.project_dir()).resolve().parent
manifest=Path(os.environ.get("AIGOLFER_LANDSCAPE_MANIFEST",str(ROOT/"data/unreal/hole12/landscape.json")))
assets=ROOT/"data/vegetation/realistic_v1/assets.json"
roles={"pine","broadleaf"}
if not manifest.is_file() or not assets.is_file():
    raise RuntimeError("Prepare tree models and landscape manifest before upgrading")
entries=json.loads(assets.read_text())["assets"]
if len(entries)!=2 or {e["role"] for e in entries}!=roles or any(e.get("asset_revision")!="realistic_v1" for e in entries):
    raise RuntimeError("Expected two versioned realistic tree meshes")
levels=unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
if not levels.load_level("/Game/Maps/Hole12"):
    raise RuntimeError("Could not load existing Hole12")
scene=actors.get_all_level_actors()
landscapes=[a for a in scene if isinstance(a,unreal.Landscape)]
if len(landscapes)!=1:
    raise RuntimeError("Expected exactly one landscape")
labels={"AI Golfer - "+r for r in roles}
old=[a for a in scene if a.get_actor_label() in labels]
for a in old:
    comp=a.get_component_by_class(unreal.HierarchicalInstancedStaticMeshComponent)
    mesh=comp.get_editor_property("static_mesh") if comp else None
    if not mesh or not mesh.get_path_name().startswith("/Game/AIGolfer/Vegetation/Preview/"):
        raise RuntimeError("Refusing to overwrite non-preview tree actor: "+a.get_actor_label())
os.environ["AIGOLFER_VEGETATION_MANIFEST"]=str(assets)
os.environ["AIGOLFER_SKIP_GENERATED_TURF"]="1"
folder=Path(__file__).parent
runpy.run_path(str(folder/"import_vegetation.py"),run_name="__main__")
for role in roles:
    if not unreal.EditorAssetLibrary.save_directory("/Game/AIGolfer/Vegetation/"+role+"/realistic_v1",only_if_is_dirty=True,recursive=True):
        raise RuntimeError("Could not save "+role+" assets")
module=runpy.run_path(str(folder/"place_hole12_vegetation.py"))
original=[(a,a.get_actor_label()) for a in old]
try:
    for a,label in original:
        a.set_actor_label(label+" - previous preview")
    module["place_vegetation"](landscapes[0],manifest,allowed_roles=roles)
    added=[a for a in actors.get_all_level_actors() if a.get_actor_label() in labels]
    if not added or not {label for _,label in original}.issubset({a.get_actor_label() for a in added}):
        raise RuntimeError("No trees or incomplete replacement; refusing to save")
except Exception:
    for a in actors.get_all_level_actors():
        if a not in old and a.get_actor_label() in labels:
            actors.destroy_actor(a)
    for a,label in original:
        a.set_actor_label(label)
    raise
for a,_ in original:
    if not actors.destroy_actor(a):
        raise RuntimeError("Could not remove preview tree actor; do not save the map")
if not levels.save_current_level():
    raise RuntimeError("Could not save upgraded Hole12; restore backup if necessary")
unreal.log("AI Golfer: realistic tree upgrade saved /Game/Maps/Hole12")
