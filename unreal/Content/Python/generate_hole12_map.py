"""Explicit command-line generation entry point; never replace an existing map."""
import os
from pathlib import Path
import runpy
import unreal

target="/Game/Maps/Hole12"
levels=unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
if unreal.EditorAssetLibrary.does_asset_exist(target):
    raise RuntimeError("Hole12 already exists. Open it in editor or choose a fresh project; no overwrite.")
root=Path(unreal.Paths.project_dir()).resolve().parent
manifest=Path(os.environ.get("AIGOLFER_LANDSCAPE_MANIFEST",str(root/"data/unreal/hole12/landscape.json")))
if not manifest.is_file():
    raise RuntimeError("Prepare course data before generating a map")
if not hasattr(unreal,"GolfLandscapeLibrary"):
    raise RuntimeError("Compile AIGolferEditor first")
# Create an empty map through the supported LevelEditorSubsystem API.
# The subsystem saves a new empty package; a failed build may leave that package.
if not levels.new_level(target,False):
    raise RuntimeError("Unable to create empty non-partitioned map")
actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
if actors.get_all_level_actors():
    # WorldSettings and other engine actors are expected; remove nothing.
    unreal.log("New level initialized")
vegetation=Path(os.environ.get("AIGOLFER_VEGETATION_MANIFEST",str(root/"data/vegetation/assets.json")))
if vegetation.is_file() or (root/"data/vegetation/assets.generated.json").is_file():
    runpy.run_path(str(Path(__file__).with_name("import_vegetation.py")),run_name="__main__")
runpy.run_path(str(Path(__file__).with_name("build_hole12_scene.py")),run_name="__main__")
if not levels.save_current_level():
    raise RuntimeError("Failed to save generated Hole12 map")
# Save only content owned by the generated scene and vegetation imports.
for folder in ("/Game/AIGolfer/Generated/Hole12","/Game/AIGolfer/Vegetation"):
    if unreal.EditorAssetLibrary.does_directory_exist(folder):
        if not unreal.EditorAssetLibrary.save_directory(folder,only_if_is_dirty=True,recursive=True):
            raise RuntimeError("Failed to save generated assets in "+folder)
unreal.log("AI Golfer: generated and saved "+target)
