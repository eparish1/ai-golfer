"""Install the landscape-bound, scenery-only Augusta observation stands."""
import hashlib
import json
import os
from pathlib import Path
import runpy
import unreal

HERE=Path(__file__).parent
PREFIX="AI Golfer - Observation Stand - "
TARGETS={"/Game/Maps/AugustaBackNine","/Game/Maps/AugustaBackNineSmooth"}


def material(folder,name,rgb):
    dst=folder+"/"+name
    if unreal.EditorAssetLibrary.does_asset_exist(dst):
        return unreal.EditorAssetLibrary.load_asset(dst)
    mat=unreal.AssetToolsHelpers.get_asset_tools().create_asset(
        name,folder,unreal.Material,unreal.MaterialFactoryNew())
    if not mat:
        raise RuntimeError("Cannot create grandstand paint")
    lib=unreal.MaterialEditingLibrary
    color=lib.create_material_expression(mat,unreal.MaterialExpressionConstant3Vector)
    color.set_editor_property("constant",unreal.LinearColor(*rgb,1.))
    rough=lib.create_material_expression(mat,unreal.MaterialExpressionConstant)
    rough.set_editor_property("r",.77)
    for node,prop in ((color,unreal.MaterialProperty.MP_BASE_COLOR),
                      (rough,unreal.MaterialProperty.MP_ROUGHNESS)):
        if not lib.connect_material_property(node,"",prop):
            raise RuntimeError("Cannot wire grandstand material")
    lib.recompile_material(mat)
    return mat


def place_grandstands(landscape,manifest):
    manifest=Path(manifest)
    path=manifest.with_name("grandstands-detail.json")
    if not path.is_file():
        return False
    m=json.loads(manifest.read_text())
    d=json.loads(path.read_text())
    front=m.get("course_id")=="augusta-front-nine"
    if (m.get("course_id") not in ("augusta-front-nine","augusta-back-nine") or d.get("schema_version")!=1
        or d.get("revision")!="vintage_stands_v1"
        or d.get("layout_sha256")!=hashlib.sha256(manifest.read_bytes()).hexdigest()
        or d.get("height_sha256")!=hashlib.sha256((manifest.parent/m["heightmap_raw"]).read_bytes()).hexdigest()):
        raise RuntimeError("Observation stands do not match this back-nine export")
    _,extent=landscape.get_actor_bounds(False)
    if any(abs(2*e-x)>max(200,x*.01) for e,x in zip((extent.x,extent.y),m["extent_cm"])):
        raise RuntimeError("Observation stand placement does not match landscape bounds")
    actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    planned=[PREFIX+b["name"] for b in d["stands"]]
    if len(planned)!=(4 if front else 7) or len(set(planned))!=len(planned):
        raise RuntimeError("Invalid observation stands manifest")
    existing=[a.get_actor_label() for a in actors.get_all_level_actors()
        if a.get_actor_label().startswith(PREFIX)]
    if sorted(existing)==sorted(planned):
        unreal.log("Observation stands already installed")
        return True
    if existing:
        raise RuntimeError("Partial observation stand installation; refusing duplicate actors")
    folder=os.environ["AIGOLFER_GENERATED_ROOT"]
    paint=material(folder,"M_GrandstandVintageGreen_v1",d["frame_rgb"])
    treads=material(folder,"M_GrandstandGreenTreads_v1",d["tread_rgb"])
    place=runpy.run_path(str(HERE/"build_hole12_bridge.py"))["place_bridge"]
    made=[]
    try:
        for b in d["stands"]:
            made.append(place(landscape,b,PREFIX+b["name"],materials=(paint,treads),display_only=True))
    except Exception:
        for a in reversed(made): actors.destroy_actor(a)
        raise
    return True


if __name__=="__main__":
    target=os.environ["AIGOLFER_MAP_TARGET"]
    if target not in TARGETS:
        raise RuntimeError("Observation stand installer requires a back-nine map")
    asset_root="/Game/AIGolfer/Generated/"+target.rsplit("/",1)[1]
    os.environ["AIGOLFER_GENERATED_ROOT"]=asset_root
    levels=unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    if not levels.load_level(target):
        raise RuntimeError("Could not load existing back-nine map")
    actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    terrain=[a for a in actors.get_all_level_actors() if isinstance(a,unreal.Landscape)]
    if len(terrain)!=1 or not place_grandstands(terrain[0],os.environ["AIGOLFER_LANDSCAPE_MANIFEST"]):
        raise RuntimeError("No matching landscape and observation stands")
    if not unreal.EditorAssetLibrary.save_directory(asset_root,only_if_is_dirty=True,recursive=True):
        raise RuntimeError("Grandstand materials not saved")
    if not levels.save_current_level():
        raise RuntimeError("Observation stands not saved")
    Path(os.environ["AIGOLFER_SETUP_MARKER"]).write_text(target+"\n")
