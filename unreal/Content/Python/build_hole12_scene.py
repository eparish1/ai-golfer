"""Run inside UE 5.7 editor in a new empty non-partitioned level.

Builds a centered native Landscape, generates a material from the course map,
optionally binds local PBR textures, and instances user-imported tree meshes.
No saves of the level, no deletion of existing actors, no external downloads.
"""
import json
import hashlib
import os
from pathlib import Path
import runpy
import unreal

ROOT = Path(unreal.Paths.project_dir()).resolve().parent
MANIFEST = Path(os.environ.get("AIGOLFER_LANDSCAPE_MANIFEST",
    str(ROOT / "data/unreal/hole12/landscape.json"))).resolve()
DATA = MANIFEST.parent
m = json.loads(MANIFEST.read_text())
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
assets = unreal.AssetToolsHelpers.get_asset_tools()
mel = unreal.MaterialEditingLibrary

if any(isinstance(a, unreal.LandscapeProxy) for a in actors.get_all_level_actors()):
    raise RuntimeError("Use a new empty level; existing landscapes are not overwritten")
if any(isinstance(a, unreal.PlayerStart) for a in actors.get_all_level_actors()):
    raise RuntimeError("Remove existing PlayerStart before building")
if not hasattr(unreal, "GolfLandscapeLibrary"):
    raise RuntimeError("Rebuild the AIGolferEditor C++ target first")


material=runpy.run_path(str(Path(__file__).with_name("hole12_ground_material.py")))["material"]

def place_bridge(landscape):
    if not m.get("bridge"):
        unreal.log_warning("No verified bridge coordinates; Hogan Bridge omitted")
        return
    module=runpy.run_path(str(Path(__file__).with_name("build_hole12_bridge.py")))
    module["place_bridge"](landscape,json.loads((DATA/m["bridge"]).read_text()))


mat = material()
landscape = unreal.GolfLandscapeLibrary.import_heightfield(
    str(DATA/m["heightmap_raw"]), int(m["size"]), unreal.Vector(*m["scale"]), mat)
if not landscape:
    raise RuntimeError("Native landscape creation failed; check editor log")
actors.set_selected_level_actors([landscape])
os.environ["AIGOLFER_LANDSCAPE_MANIFEST"] = str(MANIFEST)
runpy.run_path(str(Path(__file__).with_name("setup_hole12.py")),run_name="__main__")

vegetation_module=runpy.run_path(str(Path(__file__).with_name("place_hole12_vegetation.py")))
if os.environ.get("AIGOLFER_BENCHMARK_TREE_PATHS"):
    native=runpy.run_path(str(Path(__file__).with_name("native_tree_assets.py")))
    selected={role:[unreal.EditorAssetLibrary.load_asset(p) for p in paths] for role,paths in json.loads(os.environ["AIGOLFER_BENCHMARK_TREE_PATHS"]).items()}
    if any(not isinstance(mesh,unreal.StaticMesh) for meshes in selected.values() for mesh in meshes):
        raise RuntimeError("Baseline tree mesh could not be loaded")
    native["place"](landscape,MANIFEST,selected,pine_dominant=m.get("course_id") in
                    ("augusta-front-nine","augusta-back-nine"))
    vegetation_module["place_vegetation"](landscape,MANIFEST,allowed_roles={"azalea_pink","azalea_white","azalea_magenta"})
else:
    vegetation_module["place_vegetation"](landscape,MANIFEST)
if os.environ.get("AIGOLFER_SKIP_WATER")!="1":
    water_module=runpy.run_path(str(Path(__file__).with_name("build_hole12_water.py")))
    water_module["build_water_scene"](landscape,MANIFEST)
if not m.get("holes"):
    place_bridge(landscape)
if os.environ.get("AIGOLFER_SKIP_AMBIENCE")!="1":
    audio_module=runpy.run_path(str(Path(__file__).with_name("place_hole12_ambience.py")))
    audio_module["place_ambience"](landscape,MANIFEST)
center,extent=landscape.get_actor_bounds(False)
origin_z=landscape.get_actor_location().z
for index,view in enumerate(m.get("reference_cameras",[])):
    x,y,z=view["location_cm"]
    camera=actors.spawn_actor_from_class(unreal.CameraActor,
        unreal.Vector(center.x+x,center.y+y,origin_z+z),
        unreal.Rotator(roll=0,pitch=view["pitch_deg"],yaw=view["yaw_deg"]))
    if not camera:
        raise RuntimeError("Unable to create reference camera")
    camera.set_actor_label("AI Golfer - "+view["name"])
    camera.set_editor_property("tags",[unreal.Name("AIGolferReference"+str(index))])
    camera.get_component_by_class(unreal.CameraComponent).set_editor_property("field_of_view",view["horizontal_fov_deg"])
unreal.log("Scene built. Inspect terrain alignment and save the level and generated content manually.")

if m.get("course_id")=="augusta-back-nine":
    camellia=runpy.run_path(str(Path(__file__).with_name("place_camellia.py")))
    camellia["place_camellia"](landscape,MANIFEST)
    details=runpy.run_path(str(Path(__file__).with_name("place_back_nine_details.py")))
    details["place_details"](landscape,MANIFEST)
    stands=runpy.run_path(str(Path(__file__).with_name("place_grandstands.py")))
    stands["place_grandstands"](landscape,MANIFEST)

if m.get("course_id")=="augusta-front-nine":
    details=runpy.run_path(str(Path(__file__).with_name("place_back_nine_details.py")))
    if not details["place_details"](landscape,MANIFEST):
        raise RuntimeError("Front-nine detail files missing")
    stands=runpy.run_path(str(Path(__file__).with_name("place_grandstands.py")))
    if not stands["place_grandstands"](landscape,MANIFEST):
        raise RuntimeError("Front-nine observation stands missing")
