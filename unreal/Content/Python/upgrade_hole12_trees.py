"""Replace project-generated preview/decimated trees with textured canopy meshes.

Back up Hole12.umap first. Terrain, lighting and other planting are untouched.
"""
import json
import os
from pathlib import Path
import runpy
import unreal

ROOT=Path(unreal.Paths.project_dir()).resolve().parent
manifest=Path(os.environ.get("AIGOLFER_LANDSCAPE_MANIFEST",str(ROOT/"data/unreal/hole12/landscape.json")))
assets=Path(os.environ.get("AIGOLFER_VEGETATION_MANIFEST",str(ROOT/"data/vegetation/canopy_v2/assets.json")))
revision="canopy_v2"
roles={"pine","broadleaf"}
if not manifest.is_file() or not assets.is_file():
    raise RuntimeError("Prepare tree models and landscape manifest before upgrading")
entries=json.loads(assets.read_text())["assets"]
if len(entries)!=2 or {e["role"] for e in entries}!=roles or any(e.get("asset_revision")!=revision or not e.get("foliage_card_mesh") for e in entries):
    raise RuntimeError("Expected two canopy_v2 tree meshes")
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
    role=a.get_actor_label().removeprefix("AI Golfer - ")
    path=mesh.get_path_name() if mesh else ""
    if not path.startswith(("/Game/AIGolfer/Vegetation/Preview/"+role+"/","/Game/AIGolfer/Vegetation/"+role+"/realistic_v1/","/Game/AIGolfer/Vegetation/"+role+"/canopy_v2/")):
        raise RuntimeError("Refusing to overwrite custom tree actor: "+a.get_actor_label())
os.environ["AIGOLFER_VEGETATION_MANIFEST"]=str(assets)
os.environ["AIGOLFER_SKIP_GENERATED_TURF"]="1"
folder=Path(__file__).parent
runpy.run_path(str(folder/"import_vegetation.py"),run_name="__main__")
for role in roles:
    if not unreal.EditorAssetLibrary.save_directory("/Game/AIGolfer/Vegetation/"+role+"/"+revision,only_if_is_dirty=True,recursive=True):
        raise RuntimeError("Could not save "+role+" assets")
if not unreal.EditorAssetLibrary.save_directory("/Game/AIGolfer/Generated/Hole12",only_if_is_dirty=True,recursive=True):
    raise RuntimeError("Could not save canopy materials")
module=runpy.run_path(str(folder/"place_hole12_vegetation.py"))
original=[(a,a.get_actor_label()) for a in old]
try:
    for a,label in original:
        a.set_actor_label(label+" - previous trees")
    module["place_vegetation"](landscapes[0],manifest,allowed_roles=roles)
    added=[a for a in actors.get_all_level_actors() if a.get_actor_label() in labels]
    if {a.get_actor_label() for a in added}!=labels or len(added)!=2:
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
        raise RuntimeError("Could not remove old tree actor; do not save the map")
if not levels.save_current_level():
    raise RuntimeError("Could not save upgraded Hole12; restore backup if necessary")
unreal.log("AI Golfer: canopy tree upgrade saved /Game/Maps/Hole12")
