"""Install No. 10's art pass on a matching back-nine level."""
import hashlib
import json
import os
from pathlib import Path
import runpy
import unreal


def place_camellia(landscape, manifest):
    manifest=Path(manifest)
    patch=manifest.with_name("camellia-detail.json")
    if not patch.is_file():
        return False
    m=json.loads(manifest.read_text())
    p=json.loads(patch.read_text())
    if (m.get("course_id")!="augusta-back-nine" or p.get("schema_version")!=1
            or p.get("revision")!="camellia_v1" or len(p.get("views",[]))!=3
            or p.get("layout_sha256")!=hashlib.sha256(manifest.read_bytes()).hexdigest()
            or p.get("height_sha256")!=hashlib.sha256((manifest.parent/m["heightmap_raw"]).read_bytes()).hexdigest()):
        raise RuntimeError("Camellia detail patch does not match this back-nine export")
    center,extent=landscape.get_actor_bounds(False)
    if any(abs(2*e-w)>max(200,w*.01) for e,w in zip((extent.x,extent.y),m["extent_cm"])):
        raise RuntimeError("Camellia detail bounds do not match the landscape")
    actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    tags=[f"AIGolferReference{i}" for i in (9,10,11)]
    label="AI Golfer - No. 10 Camellia shrubs"
    owned=[a for a in actors.get_all_level_actors() if a.get_actor_label()==label
           or any(a.actor_has_tag(unreal.Name(tag)) for tag in tags)]
    if len(owned)==4:
        unreal.log("Camellia detail is already installed.")
        return True
    if owned:
        raise RuntimeError("Partial Camellia detail installation; resolve existing actors first")
    opts={"AIGOLFER_VEGETATION_MANIFEST":str(manifest.parent/"camellia/assets.json"),
          "AIGOLFER_SKIP_GENERATED_TURF":"1"}
    before={key:os.environ.get(key) for key in opts}
    try:
        os.environ.update(opts)
        runpy.run_path(str(Path(__file__).with_name("import_vegetation.py")),run_name="__main__")
    finally:
        for key,value in before.items():
            if value is None: os.environ.pop(key,None)
            else: os.environ[key]=value
    path=os.environ.get("AIGOLFER_CAMELLIA_ROSE_MESH","")
    mesh=unreal.EditorAssetLibrary.load_asset(path) if path else None
    if not isinstance(mesh,unreal.StaticMesh):
        raise RuntimeError("Camellia shrub mesh not imported")
    def world(p):
        return unreal.Vector(center.x+p[0],center.y+p[1],landscape.get_actor_location().z+p[2])
    if not unreal.GolfLandscapeLibrary.place_trees(mesh,
        [world(s["location_cm"]) for s in p["plants"]],
        [float(s["height_cm"]) for s in p["plants"]],label,28500.):
        raise RuntimeError("Camellia shrubs could not be placed")
    for tag,v in zip(tags,p["views"]):
        camera=actors.spawn_actor_from_class(unreal.CameraActor,world(v["location_cm"]),
            unreal.Rotator(roll=0,pitch=v["pitch_deg"],yaw=v["yaw_deg"]))
        if not camera:
            raise RuntimeError("Camellia reference camera could not be placed")
        camera.set_actor_label(v["name"])
        camera.set_editor_property("tags",[unreal.Name(tag),unreal.Name("GolfView="+v["name"])])
        camera.get_component_by_class(unreal.CameraComponent).set_editor_property("field_of_view",v["horizontal_fov_deg"])
    return True


if __name__=="__main__":
    # Selected map, loaded through the editor's -ExecutePythonScript workflow.
    target=os.environ["AIGOLFER_MAP_TARGET"]
    if target not in ("/Game/Maps/AugustaBackNine","/Game/Maps/AugustaBackNineSmooth"):
        raise RuntimeError("Camellia detail installer does not target this map")
    levels=unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    if not levels.load_level(target):
        raise RuntimeError("Could not open the existing back-nine map")
    actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    landscapes=[a for a in actors.get_all_level_actors() if isinstance(a,unreal.Landscape)]
    if len(landscapes)!=1 or not place_camellia(landscapes[0],os.environ["AIGOLFER_LANDSCAPE_MANIFEST"]):
        raise RuntimeError("No matching back-nine landscape and Camellia patch")
    if not unreal.EditorAssetLibrary.save_directory("/Game/AIGolfer/Vegetation",only_if_is_dirty=True,recursive=True):
        raise RuntimeError("Camellia assets not saved")
    if not levels.save_current_level():
        raise RuntimeError("Camellia actors not saved")
    Path(os.environ["AIGOLFER_SETUP_MARKER"]).write_text(target+"\n")
