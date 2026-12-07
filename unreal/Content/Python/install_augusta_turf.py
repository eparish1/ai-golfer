"""Install a new albedo in a copy of the existing generated material."""
import hashlib
import json
import os
from pathlib import Path
import runpy
import unreal

maps = {"AugustaFrontNine":"augusta-front-nine","AugustaBackNine":"augusta-back-nine",
        "AugustaBackNineSmooth":"augusta-back-nine"}
target = os.environ["AIGOLFER_MAP_TARGET"]
name = target.rsplit("/",1)[-1]
if name not in maps or target!="/Game/Maps/"+name:
    raise RuntimeError("Refusing to edit an unrelated map")
manifest = Path(os.environ["AIGOLFER_LANDSCAPE_MANIFEST"])
layout = json.loads(manifest.read_text())
build = manifest.parent/"course-turf-polish-v1"
image = build/"albedo.png"
info = json.loads((build/"manifest.json").read_text())
source = manifest.parent/layout["surface_texture"]

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

if (layout.get("course_id")!=maps[name] or info.get("version")!=1
        or info.get("manifest_sha256")!=sha(manifest) or info.get("albedo_sha256")!=sha(image)
        or info.get("source_sha256")!=sha(source)
        or info.get("detail_sha256")!=sha(manifest.parent/"mask_detail.png")):
    raise RuntimeError("Prepared albedo does not match the requested course")

levels = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
library = unreal.EditorAssetLibrary
if not levels.load_level(target):
    raise RuntimeError("Could not open "+target)
scenes = [a for a in actors.get_all_level_actors() if isinstance(a, unreal.Landscape)]
if len(scenes)!=1:
    raise RuntimeError("Expected exactly one Augusta landscape")
terrain = scenes[0]
_,ext = terrain.get_actor_bounds(False)
if any(abs(2*e-x)>max(200,x*.01) for e,x in zip((ext.x,ext.y),layout["extent_cm"])):
    raise RuntimeError("Existing landscape bounds do not match the export")

root = "/Game/AIGolfer/Generated/"+name
folder = root+"/TurfPolish"
current = terrain.get_editor_property("landscape_material")
if not isinstance(current, unreal.Material):
    raise RuntimeError("Refusing to overwrite a customized landscape material")
path = current.get_path_name()
tag = "AIGolferTurfPolishBaseline"
if path.startswith(folder+"/M_AugustaTurf_"):
    baseline = library.get_metadata_tag(current,tag)
elif path.startswith(root+"/TurfPreview/M_TeaOlive_"):
    baseline = library.get_metadata_tag(current,"AIGolferTeaOliveBaseline")
else:
    baseline = path
if not baseline.startswith(root+"/M_GolfGround_") or not library.does_asset_exist(baseline.split(".")[0]):
    raise RuntimeError("Could not identify the original Augusta course material")

result_path = folder+"/M_AugustaTurf_"+hashlib.sha256((baseline+":"+info["albedo_sha256"]).encode()).hexdigest()[:14]
if library.does_asset_exist(result_path):
    result = library.load_asset(result_path)
    if not isinstance(result, unreal.Material) or library.get_metadata_tag(result,tag)!=baseline:
        raise RuntimeError("Unexpected material in turf polish folder")
else:
    os.environ["AIGOLFER_GENERATED_ROOT"] = folder
    importer = runpy.run_path(str(Path(__file__).with_name("hole12_texture.py")))
    baked = importer["import_texture"](image, "T_AugustaAlbedo", clamp=True)
    if not library.save_loaded_asset(baked,only_if_is_dirty=True):
        raise RuntimeError("Could not save the new Augusta albedo")
    result = library.duplicate_asset(baseline,result_path)
    if not isinstance(result, unreal.Material):
        raise RuntimeError("Could not duplicate Augusta material")
    source_name = "T_Surface_"+hashlib.sha256(source.read_bytes()+b"color:True").hexdigest()[:12]
    if not unreal.GolfLandscapeLibrary.replace_tea_olive_surface(result,source_name,baked):
        library.delete_asset(result_path)
        raise RuntimeError("Expected one existing albedo sample; map left unchanged")
    library.set_metadata_tag(result,tag,baseline)
    if not library.save_loaded_asset(result,only_if_is_dirty=True):
        raise RuntimeError("Could not save the polished Augusta material")
if result!=current:
    terrain.set_editor_property("landscape_material",result)
    if not levels.save_current_level():
        raise RuntimeError("Could not save Augusta turf")
Path(os.environ["AIGOLFER_SETUP_MARKER"]).write_text(target+"\n")
