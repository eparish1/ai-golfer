"""Explicit opt-in: add original low-poly preview trees to an existing Hole12 map."""
import os
from pathlib import Path
import runpy
import unreal

root = Path(unreal.Paths.project_dir()).resolve().parent
manifest = Path(os.environ.get("AIGOLFER_LANDSCAPE_MANIFEST", str(root/"data/unreal/hole12/landscape.json")))
assets_manifest = root/"data/vegetation/preview/assets.json"
if not manifest.is_file() or not assets_manifest.is_file():
    raise RuntimeError("Missing landscape export or preview tree manifest")
levels = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
if not levels.load_level("/Game/Maps/Hole12"):
    raise RuntimeError("Could not open existing Hole12")
scene = actors.get_all_level_actors()
landscapes = [a for a in scene if isinstance(a, unreal.Landscape)]
if len(landscapes) != 1:
    raise RuntimeError("Expected exactly one landscape")
if any(a.get_actor_label() in ("AI Golfer - pine", "AI Golfer - broadleaf") for a in scene):
    raise RuntimeError("Trees already exist; refusing duplicate placement")
os.environ["AIGOLFER_VEGETATION_MANIFEST"] = str(assets_manifest)
os.environ["AIGOLFER_SKIP_GENERATED_TURF"] = "1"
folder = Path(__file__).parent
runpy.run_path(str(folder/"import_vegetation.py"),run_name="__main__")
module = runpy.run_path(str(folder/"place_hole12_vegetation.py"))
module["place_vegetation"](landscapes[0],manifest)
if not any(a.get_actor_label() in ("AI Golfer - pine", "AI Golfer - broadleaf")
           for a in actors.get_all_level_actors()):
    raise RuntimeError("No tree instances placed; refusing to save")
if not unreal.EditorAssetLibrary.save_directory("/Game/AIGolfer/Vegetation/Preview",only_if_is_dirty=True,recursive=True):
    raise RuntimeError("Could not save preview meshes")
if not levels.save_current_level():
    raise RuntimeError("Could not save Hole12")
unreal.log("AI Golfer: preview trees added and Hole12 saved")
