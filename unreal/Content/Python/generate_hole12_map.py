"""Explicit command-line generation entry point; never replace an existing map."""
import json
import os
from pathlib import Path
import runpy
import unreal

target=os.environ.get("AIGOLFER_MAP_TARGET","/Game/Maps/Hole12")
back_nine_maps={"/Game/Maps/AugustaBackNine":"bilinear",
                "/Game/Maps/AugustaBackNineSmooth":"monotone-cubic"}
front_nine = target == "/Game/Maps/AugustaFrontNine"
back_nine = target in back_nine_maps
pebble_maps={"/Game/Maps/PebbleBeachFrontNine":("pebble-front-nine",1),
             "/Game/Maps/PebbleBeachBackNine":("pebble-back-nine",10)}
pebble_nine = target in pebble_maps
generated_nine = front_nine or back_nine or pebble_nine
if not generated_nine and target not in ("/Game/Maps/Hole12","/Game/Maps/Hole12_Lidar","/Game/Maps/Hole12_Lidar_Polygon","/Game/Maps/Hole12_Lidar_Turf","/Game/Maps/Hole12_Lidar_Flowers","/Game/Maps/Hole12_Lidar_Flowers_V2"):
    raise RuntimeError("Unsupported generated map target")
levels=unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
if unreal.EditorAssetLibrary.does_asset_exist(target):
    raise RuntimeError(target+" already exists; no overwrite.")
root=Path(unreal.Paths.project_dir()).resolve().parent
manifest=Path(os.environ.get("AIGOLFER_LANDSCAPE_MANIFEST",str(root/"data/unreal/hole12/landscape.json")))
if not manifest.is_file():
    raise RuntimeError("Prepare course data before generating a map")
if back_nine:
    data = json.loads(manifest.read_text())
    if data.get("course_id") != "augusta-back-nine" or [h["number"] for h in data.get("holes", [])] != list(range(10,19)):
        raise RuntimeError("AugustaBackNine requires a validated manifest with all nine holes")
    if data.get("terrain_interpolation","bilinear") != back_nine_maps[target]:
        raise RuntimeError("Back-nine manifest interpolation does not match map variant")
if front_nine:
    data=json.loads(manifest.read_text())
    if data.get("course_id")!="augusta-front-nine" or [h["number"] for h in data.get("holes",[])]!=list(range(1,10)):
        raise RuntimeError("AugustaFrontNine requires a validated front-nine manifest")
if pebble_nine:
    data=json.loads(manifest.read_text())
    course_id, first=pebble_maps[target]
    if (data.get("course_id")!=course_id or data.get("terrain_interpolation")!="monotone-cubic"
            or [h["number"] for h in data.get("holes",[])]!=list(range(first,first+9))):
        raise RuntimeError("Pebble Beach requires the matching nine-hole manifest")
generated = "/Game/AIGolfer/Generated/" + (target.rsplit("/",1)[1] if generated_nine else "Hole12")
os.environ["AIGOLFER_GENERATED_ROOT"] = generated
if not hasattr(unreal,"GolfLandscapeLibrary"):
    raise RuntimeError("Compile AIGolferEditor first")
if front_nine or back_nine:
    trees=runpy.run_path(str(Path(__file__).with_name("back_nine_trees.py")))
    selected=trees["source_meshes"](("broadleaf",))
    pines=runpy.run_path(str(Path(__file__).with_name("augusta_pines.py")))
    selected["pine"]=pines["import_meshes"]()
    os.environ["AIGOLFER_BENCHMARK_TREE_PATHS"]=json.dumps({role:[m.get_path_name().split(".")[0] for m in meshes] for role,meshes in selected.items()})
# Create an empty map through the supported LevelEditorSubsystem API.
# The subsystem saves a new empty package; a failed build may leave that package.
if not levels.new_level(target,False):
    raise RuntimeError("Unable to create empty non-partitioned map")
actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
if actors.get_all_level_actors():
    # WorldSettings and other engine actors are expected; remove nothing.
    unreal.log("New level initialized")
vegetation=Path(os.environ.get("AIGOLFER_VEGETATION_MANIFEST",str(root/"data/vegetation/assets.json")))
if not pebble_nine and (vegetation.is_file() or (root/"data/vegetation/assets.generated.json").is_file()):
    runpy.run_path(str(Path(__file__).with_name("import_vegetation.py")),run_name="__main__")
runpy.run_path(str(Path(__file__).with_name("build_hole12_scene.py")),run_name="__main__")
if pebble_nine:
    landscapes=[a for a in actors.get_all_level_actors() if isinstance(a,unreal.Landscape)]
    if len(landscapes)!=1: raise RuntimeError("Expected one Pebble landscape")
    runpy.run_path(str(Path(__file__).with_name("pebble_coastal_trees.py")))["install"](landscapes[0],manifest)
if (front_nine or back_nine) and os.environ.get("AIGOLFER_KEEP_LIGHTING") != "1":
    lighting = runpy.run_path(str(Path(__file__).with_name("back_nine_afternoon.py")))
    lighting["apply_afternoon"](target, required=True)
# Save only content owned by the generated scene and vegetation imports.
for folder in (generated, "/Game/AIGolfer/Vegetation"):
    if unreal.EditorAssetLibrary.does_directory_exist(folder):
        if not unreal.EditorAssetLibrary.save_directory(folder,only_if_is_dirty=True,recursive=True):
            raise RuntimeError("Failed to save generated assets in "+folder)
if not levels.save_current_level():
    raise RuntimeError("Failed to save generated map: "+target)
if generated_nine and os.environ.get("AIGOLFER_SETUP_MARKER"):
    Path(os.environ["AIGOLFER_SETUP_MARKER"]).write_text(target+"\n")
unreal.log("AI Golfer: generated and saved "+target)
