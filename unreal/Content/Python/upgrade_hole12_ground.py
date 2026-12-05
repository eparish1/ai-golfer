"""Replace only the generated terrain material with V6 white quartz sand."""
import os
from pathlib import Path
import runpy
import unreal

def upgrade():
    levels=unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    if not levels.load_level("/Game/Maps/Hole12"):
        raise RuntimeError("Could not load existing map")
    landscapes=[a for a in actors.get_all_level_actors() if isinstance(a,unreal.Landscape)]
    if len(landscapes)!=1:
        raise RuntimeError("Expected exactly one landscape")
    landscape=landscapes[0]
    old=landscape.get_editor_property("landscape_material")
    if not old:
        raise RuntimeError("Missing landscape material")
    package=old.get_path_name().split(".")[0]
    prefix="/Game/AIGolfer/Generated/Hole12/M_GolfGround_"
    if package.startswith(prefix+"V6_"):
        unreal.log("AI Golfer: white bunker material already applied")
        return
    if not package.startswith(prefix+"V5_"):
        raise RuntimeError("Refusing to replace unknown/custom ground material: "+package)
    # Retain previously assigned generated grass types without creating new
    # grass or changing the existing map's density. Unknown grass types are
    # deliberately rejected rather than guessed.
    registry=unreal.AssetRegistryHelpers.get_asset_registry()
    opts=unreal.AssetRegistryDependencyOptions(include_hard_package_references=True,
        include_game_package_references=True,include_editor_only_package_references=True)
    deps=registry.get_dependencies(package,opts)
    if deps is None:
        raise RuntimeError("Cannot inspect old ground material dependencies")
    for key in ("ROUGH_GRASS_TYPE","FAIRWAY_GRASS_TYPE","ROUGH_GRASS_MESH","FAIRWAY_GRASS_MESH"):
        os.environ.pop("AIGOLFER_"+key,None)
    for dep in deps:
        dep=str(dep)
        if not dep.startswith("/Game/"):
            continue
        asset=unreal.EditorAssetLibrary.load_asset(dep)
        if isinstance(asset,unreal.LandscapeGrassType):
            name=asset.get_name()
            key="AIGOLFER_ROUGH_GRASS_TYPE" if name.startswith("GT_Rough_") else "AIGOLFER_FAIRWAY_GRASS_TYPE" if name.startswith("GT_Fairway_") else None
            if not key or key in os.environ:
                raise RuntimeError("Cannot safely identify grass type: "+dep)
            os.environ[key]=dep
    mat=runpy.run_path(str(Path(__file__).with_name("hole12_ground_material.py")))["material"]()
    if not mat:
        raise RuntimeError("Could not build white bunker material")
    if not unreal.EditorAssetLibrary.save_directory("/Game/AIGolfer/Generated/Hole12",only_if_is_dirty=True,recursive=True):
        raise RuntimeError("Could not save ground material dependencies")
    landscape.modify()
    try:
        landscape.set_editor_property("landscape_material",mat)
        if not levels.save_current_level():
            raise RuntimeError("Could not save white bunker material")
    except Exception:
        landscape.set_editor_property("landscape_material",old)
        raise
    unreal.log("AI Golfer: white quartz bunker material saved; terrain unchanged")

if __name__=="__main__":
    upgrade()
