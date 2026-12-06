"""Install source-bound scenery and camera passes on Augusta's back nine."""
from collections import defaultdict
import hashlib
import json
import os
from pathlib import Path
import runpy
import unreal

ROOT=Path(__file__).parent
TARGETS={"/Game/Maps/AugustaBackNine","/Game/Maps/AugustaBackNineSmooth"}


def clubhouse_material(asset_root,name,color):
    dst=asset_root+"/"+name
    if unreal.EditorAssetLibrary.does_asset_exist(dst):
        return unreal.EditorAssetLibrary.load_asset(dst)
    mat=unreal.AssetToolsHelpers.get_asset_tools().create_asset(
        name,asset_root,unreal.Material,unreal.MaterialFactoryNew())
    if not mat:
        raise RuntimeError(f"Cannot create clubhouse material {name}")
    lib=unreal.MaterialEditingLibrary
    c=lib.create_material_expression(mat,unreal.MaterialExpressionConstant3Vector)
    c.set_editor_property("constant",unreal.LinearColor(*color,1.))
    if not lib.connect_material_property(c,"",unreal.MaterialProperty.MP_BASE_COLOR):
        raise RuntimeError("Clubhouse material color connection failed")
    lib.recompile_material(mat)
    return mat


def place_details(landscape, manifest):
    manifest=Path(manifest)
    m=json.loads(manifest.read_text())
    front=m.get("course_id")=="augusta-front-nine"
    details=manifest.with_name("front-nine-detail.json" if front else "back-nine-detail.json")
    if not details.is_file():
        return False
    d=json.loads(details.read_text())
    expected={n*10+i for n in (range(1,10) if front else range(11,19)) for i in (0,1,2)}
    views=d.get("views",[])
    if (m.get("course_id") not in ("augusta-back-nine","augusta-front-nine") or d.get("schema_version")!=1
        or d.get("revision")!=("front_detail_v1" if front else "hole_detail_v1")
        or len(views)!=len(expected) or {v["tag"] for v in views}!=expected
        or d.get("layout_sha256")!=hashlib.sha256(manifest.read_bytes()).hexdigest()
        or d.get("height_sha256")!=hashlib.sha256((manifest.parent/m["heightmap_raw"]).read_bytes()).hexdigest()):
        raise RuntimeError("Detail data does not match the prepared back-nine export")
    center,extent=landscape.get_actor_bounds(False)
    if any(abs(2*e-x)>max(200,x*.01) for e,x in zip((extent.x,extent.y),m["extent_cm"])):
        raise RuntimeError("Detail bounds do not match the landscape")
    groups=defaultdict(list)
    stem="AI Golfer - "+("Front" if front else "Back")+" Nine Detail - "
    for p in d["plants"]:
        groups[p["role"]].append(p)
    planned={stem+k for k in groups}|{stem+v["name"] for v in views}|{stem+b["name"] for b in d["landmarks"]}
    actor_system=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    existing=[a.get_actor_label() for a in actor_system.get_all_level_actors() if a.get_actor_label().startswith(stem)]
    if len(existing)==len(planned) and set(existing)==planned:
        unreal.log("Back-nine detail already installed.")
        return True
    if existing:
        raise RuntimeError("Partial detail installation. No saved actors were changed.")
    opts={"AIGOLFER_VEGETATION_MANIFEST":str(manifest.parent/("front-hole-details" if front else "hole-details")/"assets.json"),
          "AIGOLFER_SKIP_GENERATED_TURF":"1"}
    prior={k:os.environ.get(k) for k in opts}
    try:
        os.environ.update(opts)
        runpy.run_path(str(ROOT/"import_vegetation.py"),run_name="__main__")
    finally:
        for k,v in prior.items():
            if v is None: os.environ.pop(k,None)
            else: os.environ[k]=v
    meshes={}
    for role in groups:
        key="AIGOLFER_"+("" if role.startswith("azalea_") else "HOLE_")+role.upper()+"_MESH"
        path=os.environ.get(key)
        mesh=unreal.EditorAssetLibrary.load_asset(path) if path else None
        if not isinstance(mesh,unreal.StaticMesh):
            raise RuntimeError(f"Missing back-nine detail mesh {role}")
        meshes[role]=mesh
    base_z=landscape.get_actor_location().z
    def world(p):
        return unreal.Vector(center.x+p[0],center.y+p[1],base_z+p[2])
    placed=[]
    try:
        for role,records in groups.items():
            a=unreal.GolfLandscapeLibrary.place_trees(meshes[role],
                [world(p["location_cm"]) for p in records],
                [float(p["height_cm"]) for p in records],stem+role,
                38000. if role in ("dogwood","chinesefir","redbud") else 24500.)
            if not a:
                raise RuntimeError("Could not place "+role)
            placed.append(a)
        bridge=runpy.run_path(str(ROOT/"build_hole12_bridge.py"))["place_bridge"]
        for b in d["landmarks"]:
            material=None
            if b["kind"] in ("clubhouse","cabin"):
                dest=os.environ["AIGOLFER_GENERATED_ROOT"]
                material=(clubhouse_material(dest,"M_ClubhouseWalls",(.78,.79,.72)),
                          clubhouse_material(dest,"M_ClubhouseRoof",(.135,.146,.138)))
            placed.append(bridge(landscape,b,stem+b["name"],materials=material,display_only=True))
        for v in views:
            a=actor_system.spawn_actor_from_class(unreal.CameraActor,world(v["location_cm"]),
                unreal.Rotator(roll=0,pitch=v["pitch_deg"],yaw=v["yaw_deg"]))
            if not a:
                raise RuntimeError("Could not place "+v["name"])
            placed.append(a)
            a.set_actor_label(stem+v["name"])
            a.set_editor_property("tags",[unreal.Name("AIGolferReference"+str(v["tag"])),unreal.Name("GolfView="+v["name"])])
            a.get_component_by_class(unreal.CameraComponent).set_editor_property(
                "field_of_view",v["horizontal_fov_deg"])
    except Exception:
        for a in reversed(placed): actor_system.destroy_actor(a)
        raise
    return True


if __name__=="__main__":
    target=os.environ["AIGOLFER_MAP_TARGET"]
    if target not in TARGETS:
        raise RuntimeError("Detail installer only supports the two back-nine maps")
    asset_root="/Game/AIGolfer/Generated/"+target.rsplit("/",1)[1]
    os.environ["AIGOLFER_GENERATED_ROOT"]=asset_root
    levels=unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    if not levels.load_level(target):
        raise RuntimeError("Could not load the existing back-nine map")
    actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    choices=[a for a in actors.get_all_level_actors() if isinstance(a,unreal.Landscape)]
    mp=os.environ["AIGOLFER_LANDSCAPE_MANIFEST"]
    if len(choices)!=1 or not place_details(choices[0],mp):
        raise RuntimeError("No matching landscape and detail data")
    landscape=choices[0]
    camellia=runpy.run_path(str(ROOT/"place_camellia.py"))["place_camellia"]
    if not camellia(landscape,mp):
        raise RuntimeError("No matching Camellia detail data")
    if os.environ.get("AIGOLFER_FULL_BACK_NINE_UPGRADE")=="1":
        grandstands=runpy.run_path(str(ROOT/"place_grandstands.py"))["place_grandstands"]
        if not grandstands(landscape,mp):
            raise RuntimeError("No matching observation stand data")
        if os.environ.get("AIGOLFER_SKIP_AMBIENCE")!="1":
            audio=runpy.run_path(str(ROOT/"place_hole12_ambience.py"))["place_ambience"]
            audio(landscape,mp)
        if os.environ.get("AIGOLFER_KEEP_LIGHTING")!="1":
            lighting=runpy.run_path(str(ROOT/"back_nine_afternoon.py"))
            lighting["apply_afternoon"](target)
    # Confirm a map only after every requested pass has succeeded.
    for folder in (asset_root,"/Game/AIGolfer/Vegetation"):
        if not unreal.EditorAssetLibrary.save_directory(folder,only_if_is_dirty=True,recursive=True):
            raise RuntimeError("Failed to save "+folder)
    if not levels.save_current_level():
        raise RuntimeError("Back-nine detail not saved")
    Path(os.environ["AIGOLFER_SETUP_MARKER"]).write_text(target+"\n")
