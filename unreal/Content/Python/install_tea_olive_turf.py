"""Switch the generated front-nine landscape between its baseline and the No. 1 albedo."""
import hashlib
import json
import os
from pathlib import Path
import runpy
import unreal

TARGET="/Game/Maps/AugustaFrontNine"
BASE_ROOT="/Game/AIGolfer/Generated/AugustaFrontNine/"
FOLDER=BASE_ROOT+"TurfPreview"
TAG="AIGolferTeaOliveBaseline"
MARKER=Path(os.environ["AIGOLFER_SETUP_MARKER"])
arguments=os.environ["AIGOLFER_TEA_OLIVE_MODE"]
if os.environ.get("AIGOLFER_MAP_TARGET")!=TARGET or arguments not in ("preview","baseline"):
    raise RuntimeError("Only Augusta Front Nine can receive the Tea Olive preview")

library=unreal.EditorAssetLibrary
levels=unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
if not levels.load_level(TARGET):
    raise RuntimeError("Could not open existing Augusta Front Nine")
terrain=[a for a in actors.get_all_level_actors() if isinstance(a,unreal.Landscape)]
if len(terrain)!=1:
    raise RuntimeError("Expected one non-partitioned Augusta landscape")
terrain=terrain[0]
current=terrain.get_editor_property("landscape_material")
if not isinstance(current,unreal.Material):
    raise RuntimeError("Refusing to overwrite a customized landscape material")
is_preview=current.get_path_name().startswith(FOLDER+"/M_TeaOlive_")
baseline_path=library.get_metadata_tag(current,TAG) if is_preview else current.get_path_name()
if current.get_path_name().startswith(BASE_ROOT+"TurfPolish/M_AugustaTurf_"):
    baseline_path=library.get_metadata_tag(current,"AIGolferTurfPolishBaseline")
if not baseline_path.startswith(BASE_ROOT+"M_GolfGround_"):
    raise RuntimeError("No recognized original front-nine material")
baseline=library.load_asset(baseline_path) if baseline_path!=current.get_path_name() else current
if not isinstance(baseline,unreal.Material):
    raise RuntimeError("Original Augusta material was not found")

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

if arguments=="baseline":
    result=baseline
else:
    manifest=Path(os.environ["AIGOLFER_LANDSCAPE_MANIFEST"])
    meta=json.loads(manifest.read_text())
    build=manifest.parent/"tea-olive-turf"
    header=json.loads((build/"preview.json").read_text())
    image=build/"surface.png"
    expected={meta["surface_texture"],"mask_turf.png","mask_non_turf.png","mask_detail.png"}
    if (meta["course_id"]!="augusta-front-nine" or header.get("version")!=1
        or header.get("manifest_sha256")!=sha(manifest) or header.get("texture_sha256")!=sha(image)
        or {v["path"] for v in header["inputs"]}!=expected
        or any(sha(manifest.parent/v["path"])!=v["sha256"] for v in header["inputs"])):
        raise RuntimeError("Preview or source texture does not match the prepared Augusta export")
    _,ext=terrain.get_actor_bounds(False)
    if any(abs(2*e-x)>max(200,x*.01) for e,x in zip((ext.x,ext.y),meta["extent_cm"])):
        raise RuntimeError("Saved landscape bounds do not match the prepared export")
    source=manifest.parent/meta["surface_texture"]
    source_name="T_Surface_"+hashlib.sha256(source.read_bytes()+b"color:True").hexdigest()[:12]
    result_path=FOLDER+"/M_TeaOlive_"+hashlib.sha256(
        (baseline_path+":"+header["texture_sha256"]).encode()).hexdigest()[:14]
    if library.does_asset_exist(result_path):
        result=library.load_asset(result_path)
        if not isinstance(result,unreal.Material) or library.get_metadata_tag(result,TAG)!=baseline_path:
            raise RuntimeError("Unexpected material in the Tea Olive preview folder")
    else:
        os.environ["AIGOLFER_GENERATED_ROOT"]=FOLDER
        importer=runpy.run_path(str(Path(__file__).with_name("hole12_texture.py")))
        baked=importer["import_texture"](image,"T_TeaOliveSurface",clamp=True)
        if not library.save_loaded_asset(baked,only_if_is_dirty=True):
            raise RuntimeError("Could not save the Tea Olive albedo")
        result=library.duplicate_asset(baseline_path,result_path)
        if not isinstance(result,unreal.Material):
            raise RuntimeError("Could not duplicate baseline Augusta material")
        if not unreal.GolfLandscapeLibrary.replace_tea_olive_surface(result,source_name,baked):
            library.delete_asset(result_path)
            raise RuntimeError("Baseline doesn't use the expected course albedo; map left unchanged")
        library.set_metadata_tag(result,TAG,baseline_path)
        if not library.save_loaded_asset(result,only_if_is_dirty=True):
            raise RuntimeError("Could not save preview material")

if result!=current:
    terrain.set_editor_property("landscape_material",result)
    if not levels.save_current_level():
        raise RuntimeError("Editor did not save Augusta with the selected surface")
MARKER.write_text(TARGET+" "+arguments+"\n")
unreal.log("Tea Olive turf now set to "+arguments)
