"""Reuse the exact non-polygon tree meshes from the saved Hole 12 maps."""
import os
from pathlib import Path
import runpy
import unreal

def source_meshes(roles=("pine","broadleaf")):
    levels=unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    for source in ("/Game/Maps/Hole12_Lidar_Flowers_V2","/Game/Maps/Hole12_Lidar_Turf","/Game/Maps/Hole12_Lidar","/Game/Maps/Hole12"):
        if not unreal.EditorAssetLibrary.does_asset_exist(source):
            continue
        if not levels.load_level(source):
            raise RuntimeError("Cannot load tree source "+source)
        selected={role:[] for role in roles}
        for actor in actors.get_all_level_actors():
            label=actor.get_actor_label()
            for role in selected:
                if label!="AI Golfer - "+role and not label.startswith("AI Golfer - native "+role+" "):
                    continue
                comp=actor.get_component_by_class(unreal.HierarchicalInstancedStaticMeshComponent)
                mesh=comp.get_editor_property("static_mesh") if comp else None
                if mesh and "/polygon_v1/" not in mesh.get_path_name() and mesh not in selected[role]:
                    selected[role].append(mesh)
        if all(selected.values()):
            unreal.log("Reusing tree meshes from "+source)
            return selected
    raise RuntimeError("Build the non-polygon Hole12 LiDAR/flowers map first; no suitable tree source found.")

def upgrade():
    selected=source_meshes()
    target=os.environ["AIGOLFER_MAP_TARGET"]
    manifest=Path(os.environ["AIGOLFER_LANDSCAPE_MANIFEST"])
    levels=unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    if not levels.load_level(target):
        raise RuntimeError("Cannot load "+target)
    scene=actors.get_all_level_actors()
    landscape=[a for a in scene if isinstance(a,unreal.Landscape)]
    if len(landscape)!=1:
        raise RuntimeError("Expected one Landscape")
    native=runpy.run_path(str(Path(__file__).with_name("native_tree_assets.py")))
    old=[]
    for actor in scene:
        label=actor.get_actor_label()
        if label not in ("AI Golfer - pine","AI Golfer - broadleaf") and not label.startswith(native["PREFIX"]):
            continue
        comp=actor.get_component_by_class(unreal.HierarchicalInstancedStaticMeshComponent)
        mesh=comp.get_editor_property("static_mesh") if comp else None
        polygon=mesh and "/polygon_v1/" in mesh.get_path_name()
        if not polygon and not native["generated_old"](actor):
            raise RuntimeError("Refusing to replace custom tree group "+label)
        old.append(actor)
    prefix="AI Golfer - staged tree "
    added=native["place"](landscape[0],manifest,selected,label_prefix=prefix)
    for actor in old:
        if not actors.destroy_actor(actor):
            raise RuntimeError("Tree replacement failed; restore the map backup")
    for actor in added:
        actor.set_actor_label(native["PREFIX"]+actor.get_actor_label().removeprefix(prefix))
    if not levels.save_current_level():
        raise RuntimeError("Could not save updated tree groups")
    Path(os.environ["AIGOLFER_SETUP_MARKER"]).write_text(target+"\n")
    unreal.log("Back-nine trees replaced; terrain and other scenery retained.")

if __name__=="__main__":
    upgrade()
