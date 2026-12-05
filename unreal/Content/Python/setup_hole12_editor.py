"""One editor invocation for fresh generation or incremental upgrades."""
import os
from pathlib import Path
import runpy
import unreal

folder=Path(__file__).parent
mode=os.environ["AIGOLFER_SETUP_MODE"]
profile=os.environ["AIGOLFER_SETUP_PROFILE"]
levels=unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)

def run(name):
    unreal.log("AI Golfer setup: "+name)
    runpy.run_path(str(folder/name),run_name="__main__")

def scene():
    return actors.get_all_level_actors()

def load():
    if not levels.load_level("/Game/Maps/Hole12"):
        raise RuntimeError("Could not load existing Hole12")
    if sum(isinstance(a,unreal.Landscape) for a in scene())!=1 or not any(isinstance(a,unreal.PlayerStart) for a in scene()):
        raise RuntimeError("Existing map is incomplete; preserve it and use fresh setup after archiving it")

if mode=="fresh":
    run("generate_hole12_map.py")
elif mode=="upgrade":
    load()
    run("upgrade_hole12_ground.py")
    load()
    trees=[a for a in scene() if a.get_actor_label() in ("AI Golfer - pine","AI Golfer - broadleaf")]
    def tree_path(a):
        mesh=a.get_component_by_class(unreal.HierarchicalInstancedStaticMeshComponent)
        asset=mesh.get_editor_property("static_mesh") if mesh else None
        return asset.get_path_name() if asset else ""
    def generated(a):
        role=a.get_actor_label().removeprefix("AI Golfer - ")
        return tree_path(a).startswith(("/Game/AIGolfer/Vegetation/Preview/"+role+"/","/Game/AIGolfer/Vegetation/"+role+"/realistic_v1/","/Game/AIGolfer/Vegetation/"+role+"/canopy_v2/"))
    native=any(a.get_actor_label().startswith("AI Golfer - native ") for a in scene())
    if native:
        unreal.log("AI Golfer setup: installed native trees retained")
    elif profile=="realistic" and all(generated(a) for a in trees) and (len(trees)!=2 or any("/canopy_v2/" not in tree_path(a) for a in trees)):
        run("upgrade_hole12_trees.py")
    elif profile=="preview" and not trees:
        run("add_preview_trees.py")
    else:
        unreal.log("AI Golfer setup: existing tree actors retained")
    load()
    if not any(isinstance(a,unreal.GolfBridge) for a in scene()):
        if os.environ.get("AIGOLFER_SETUP_BRIDGE")=="1":
            run("install_hogan_bridge.py")
        else:
            unreal.log_warning("AI Golfer setup: bridge coordinates unavailable; skipping bridge")
    else:
        unreal.log("AI Golfer setup: existing bridge retained")
    load()
    water=[a for a in scene() if isinstance(a,unreal.GolfWaterSurface)]
    if not water or not all(a.get_actor_label().startswith("AI Golfer - Water polygon_") for a in water):
        run("install_smooth_water.py")
    else:
        unreal.log("AI Golfer setup: polygon water already installed; retained")
else:
    raise RuntimeError("Unknown setup mode")
if os.environ.get("AIGOLFER_SETUP_DAYLIGHT")=="1":
    run("calibrate_hole12_daylight.py")
unreal.log("AI Golfer setup: COMPLETE "+mode)
# Only write a marker after every requested editor step succeeds. An Unreal
# process exit code alone does not reliably report Python exceptions.
marker=Path(os.environ["AIGOLFER_SETUP_MARKER"])
marker.write_text(mode+"\n")
