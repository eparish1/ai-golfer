"""Generate a separate LiDAR map using the current baseline tree meshes."""
import json
import os
from pathlib import Path
import runpy
import unreal

levels=unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
target=os.environ.get("AIGOLFER_MAP_TARGET","/Game/Maps/Hole12_Lidar")
polygon=target=="/Game/Maps/Hole12_Lidar_Polygon"
textured=target=="/Game/Maps/Hole12_Lidar_Turf"
flowers=target=="/Game/Maps/Hole12_Lidar_Flowers_V2"
if unreal.EditorAssetLibrary.does_asset_exist(target):
    raise RuntimeError("LiDAR benchmark map already exists; refusing overwrite")
if polygon:
    os.environ.pop("AIGOLFER_BENCHMARK_TREE_PATHS",None)
else:
    if not levels.load_level("/Game/Maps/Hole12_Lidar" if textured or flowers else "/Game/Maps/Hole12"):
        raise RuntimeError("Cannot load baseline map to identify tree assets")
    paths={"pine":[],"broadleaf":[]}
    for a in actors.get_all_level_actors():
        label=a.get_actor_label()
        role=None
        for r in paths:
            if label=="AI Golfer - "+r or label.startswith("AI Golfer - native "+r+" "):
                role=r
                break
        if not role:
            continue
        comp=a.get_component_by_class(unreal.HierarchicalInstancedStaticMeshComponent)
        mesh=comp.get_editor_property("static_mesh") if comp else None
        if mesh:
            path=mesh.get_path_name().split(".")[0]
            if path not in paths[role]:
                paths[role].append(path)
    if any(not paths[r] for r in paths):
        raise RuntimeError("Expected both tree roles in baseline; no benchmark changes made")
    unreal.log("AI Golfer: reusing baseline tree assets "+json.dumps(paths))
    os.environ["AIGOLFER_BENCHMARK_TREE_PATHS"]=json.dumps(paths)
    os.environ["AIGOLFER_MAP_TARGET"]=target
runpy.run_path(str(Path(__file__).with_name("generate_hole12_map.py")),run_name="__main__")
Path(os.environ["AIGOLFER_SETUP_MARKER"]).write_text("flowers\n" if flowers else "polygon\n" if polygon else "turf\n" if textured else "lidar\n")
unreal.log("AI Golfer: separate LiDAR benchmark COMPLETE")
