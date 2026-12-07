"""Refresh vegetation and visual surface on an existing, backed-up Pebble map."""
import json
import os
from pathlib import Path
import runpy
import unreal

targets={"/Game/Maps/PebbleBeachFrontNine":"pebble-front-nine",
         "/Game/Maps/PebbleBeachBackNine":"pebble-back-nine"}
target=os.environ["AIGOLFER_MAP_TARGET"]
manifest=Path(os.environ["AIGOLFER_LANDSCAPE_MANIFEST"])
m=json.loads(manifest.read_text())
if target not in targets or m.get("course_id")!=targets[target]:
    raise RuntimeError("Prepared data does not match the requested Pebble map")
levels=unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
if not levels.load_level(target):
    raise RuntimeError("Cannot load "+target)
scene=[a for a in actors.get_all_level_actors() if isinstance(a,unreal.Landscape)]
if len(scene)!=1:
    raise RuntimeError("Expected exactly one Pebble landscape")
terrain=scene[0]
_,ext=terrain.get_actor_bounds(False)
if any(abs(2*e-x)>max(200,x*.01) for e,x in zip((ext.x,ext.y),m["extent_cm"])):
    raise RuntimeError("Saved Pebble landscape does not match the prepared export")
root="/Game/AIGolfer/Generated/"+target.rsplit("/",1)[1]
old=terrain.get_editor_property("landscape_material")
if not old or not old.get_path_name().startswith((root+"/M_GolfGround_",root+"/M_PebbleGround_V1_",root+"/M_PebbleGround_V2_")):
    raise RuntimeError("Refusing to replace an unrecognized Pebble landscape material")
os.environ["AIGOLFER_GENERATED_ROOT"]=root
os.environ["AIGOLFER_PEBBLE_VISUAL_GROUND"]="1"
here=Path(__file__).parent
material=runpy.run_path(str(here/"hole12_ground_material.py"))["material"]()
if not material or not unreal.EditorAssetLibrary.save_directory(root,only_if_is_dirty=True,recursive=True):
    raise RuntimeError("Cannot save refreshed Pebble visual surface")
runpy.run_path(str(here/"pebble_coastal_trees.py"))["install"](terrain,manifest)
if material!=old:terrain.set_editor_property("landscape_material",material)
if not levels.save_current_level():
    raise RuntimeError("Cannot save refreshed Pebble map")
Path(os.environ["AIGOLFER_SETUP_MARKER"]).write_text(target+"\n")
unreal.log("Pebble visual refresh complete: "+target)
