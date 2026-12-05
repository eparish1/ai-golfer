"""Repair instanced mesh usage on project-generated tree materials only."""
from pathlib import Path
import unreal

def enable(mesh,save=True):
    mel=unreal.MaterialEditingLibrary
    usage=unreal.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES
    fixed=[]
    for slot in mesh.get_editor_property("static_materials"):
        mat=slot.get_editor_property("material_interface")
        if not mat:
            continue
        while isinstance(mat,unreal.MaterialInstanceConstant):
            mat=mat.get_editor_property("parent")
        if not isinstance(mat,unreal.Material) or not mat.get_path_name().startswith("/Game/AIGolfer/"):
            continue
        mel.set_material_usage(mat,usage)
        mel.recompile_material(mat)
        if save and not unreal.EditorAssetLibrary.save_loaded_asset(mat,only_if_is_dirty=False):
            raise RuntimeError("Could not save instanced material "+mat.get_path_name())
        unreal.log("AI Golfer: enabled instanced mesh usage: "+mat.get_path_name())
        fixed.append(mat.get_path_name())
    return fixed

if __name__=="__main__":
    levels=unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    if not levels.load_level("/Game/Maps/Hole12"):
        raise RuntimeError("Could not load Hole12")
    found=set()
    for actor in actors.get_all_level_actors():
        if actor.get_actor_label() not in ("AI Golfer - pine","AI Golfer - broadleaf"):
            continue
        component=actor.get_component_by_class(unreal.HierarchicalInstancedStaticMeshComponent)
        mesh=component.get_editor_property("static_mesh") if component else None
        if mesh and mesh.get_path_name().startswith("/Game/AIGolfer/Vegetation/"):
            found.update(enable(mesh))
    if not found:
        raise RuntimeError("No generated tree materials found")
    unreal.log(f"AI Golfer: saved instanced usage on {len(found)} tree materials; map unchanged")
