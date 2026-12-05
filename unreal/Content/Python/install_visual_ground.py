"""Install the V9 ground on an existing generated back-nine level."""
import json
import os
from pathlib import Path
import runpy
import unreal

target=os.environ["AIGOLFER_MAP_TARGET"]
if target not in ("/Game/Maps/AugustaBackNine","/Game/Maps/AugustaBackNineSmooth"):
    raise RuntimeError("Graphics pass requires an existing back-nine map")
manifest=Path(os.environ["AIGOLFER_LANDSCAPE_MANIFEST"])
m=json.loads(manifest.read_text())
root="/Game/AIGolfer/Generated/"+target.rsplit("/",1)[1]
os.environ["AIGOLFER_GENERATED_ROOT"]=root
os.environ["AIGOLFER_VISUAL_GROUND"]="1"
os.environ["AIGOLFER_BENCHMARK_TURF"]="1"
os.environ["AIGOLFER_TEXTURED_TURF"]="1"
os.environ["AIGOLFER_SKIP_GENERATED_TURF"]="1"
os.environ["AIGOLFER_VEGETATION_MANIFEST"]=str(manifest.parent/"vegetation/assets.json")
os.environ["AIGOLFER_VEGETATION_ROLES"]="rough,fairway,fringe"
for role in ("ROUGH","FAIRWAY","FRINGE"):
    for suffix in ("_GRASS_TYPE","_GRASS_MESH"):
        os.environ.pop("AIGOLFER_"+role+suffix,None)
    os.environ.pop("AIGOLFER_GENERATED_"+role,None)
levels=unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
if not levels.load_level(target):
    raise RuntimeError("Cannot load map "+target)
scene=actors.get_all_level_actors()
landscapes=[a for a in scene if isinstance(a,unreal.Landscape)]
if len(landscapes)!=1:
    raise RuntimeError("Expected exactly one landscape")
terrain=landscapes[0]
_,extent=terrain.get_actor_bounds(False)
if any(abs(2*e-x)>max(200,x*.01) for e,x in zip((extent.x,extent.y),m["extent_cm"])):
    raise RuntimeError("Landscape bounds differ from prepared export")
old=terrain.get_editor_property("landscape_material")
if not old or not old.get_path_name().startswith(root+"/M_GolfGround_"):
    raise RuntimeError("Refusing to replace artist-owned landscape material")
here=Path(__file__).parent
runpy.run_path(str(here/"import_vegetation.py"),run_name="__main__")
material=runpy.run_path(str(here/"hole12_ground_material.py"))["material"]()
if not material or not material.get_name().startswith("M_GolfGround_V9_"):
    raise RuntimeError("Visual material creation failed")
if not unreal.EditorAssetLibrary.save_directory(root,only_if_is_dirty=True,recursive=True):
    raise RuntimeError("Could not save visual material assets")
if not unreal.EditorAssetLibrary.save_directory("/Game/AIGolfer/Vegetation",only_if_is_dirty=True,recursive=True):
    raise RuntimeError("Could not save turf assets")
terrain.set_editor_property("landscape_material",material)
# Improve shadow fill without changing the diagnostic exposure calibration.
# Full physical daylight is a separate pass.
for actor in scene:
    if isinstance(actor,unreal.SkyLight) and actor.get_actor_label()=="AI Golfer - Skylight":
        sky=actor.get_component_by_class(unreal.SkyLightComponent)
        sky.set_mobility(unreal.ComponentMobility.MOVABLE)
        sky.set_visibility(True,True)
        sky.set_intensity(.85)
        sky.recapture_sky()
if not levels.save_current_level():
    raise RuntimeError("Could not save graphics upgrade")
Path(os.environ["AIGOLFER_SETUP_MARKER"]).write_text(target+"\n")
unreal.log("Graphics V9 installed. Terrain, collision and tree placements unchanged.")
