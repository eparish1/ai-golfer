"""Install polygon-conforming water; preserve terrain, lighting, bridge and trees."""
import hashlib
import json
import math
import os
from pathlib import Path
import runpy
import unreal

root=Path(unreal.Paths.project_dir()).resolve().parent
manifest=Path(os.environ.get("AIGOLFER_LANDSCAPE_MANIFEST",str(root/"data/unreal/hole12/landscape.json"))).resolve()
payload=manifest.read_bytes()
m=json.loads(payload)
bundle=json.loads((manifest.parent/"water-smooth-install.json").read_text())
raw=(manifest.parent/m["heightmap_raw"]).resolve()
if bundle.get("schema_version")!=1 or bundle.get("manifest_sha256")!=hashlib.sha256(payload).hexdigest() or bundle.get("heightfield_sha256")!=hashlib.sha256(raw.read_bytes()).hexdigest():
    raise RuntimeError("Water export does not match landscape data")
records=bundle["bodies"]
if not records or len({b["id"] for b in records})!=len(records):
    raise RuntimeError("Empty or duplicate water bodies")
levels=unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
if not levels.load_level("/Game/Maps/Hole12"):
    raise RuntimeError("Could not load existing Hole12")
scene=actors.get_all_level_actors()
landscapes=[a for a in scene if isinstance(a,unreal.Landscape)]
if len(landscapes)!=1:
    raise RuntimeError("Expected one landscape")
landscape=landscapes[0]
center,extent=landscape.get_actor_bounds(False)
actual=landscape.get_actor_scale3d()
if any(not math.isclose(a,b,rel_tol=.01,abs_tol=1.) for a,b in zip((2*extent.x,2*extent.y),m["extent_cm"])) or any(not math.isclose(a,b,rel_tol=1e-5,abs_tol=1e-3) for a,b in zip((actual.x,actual.y,actual.z),m["scale"])):
    raise RuntimeError("Landscape bounds or scale mismatch")
old=[a for a in scene if isinstance(a,unreal.GolfWaterSurface)]
if not old and os.environ.get("AIGOLFER_SETUP_MODE")!="upgrade":
    raise RuntimeError("No existing generated water to replace")
for a in old:
    mesh=a.get_component_by_class(unreal.ProceduralMeshComponent)
    mat=mesh.get_material(0) if mesh else None
    if not a.get_actor_label().startswith("AI Golfer - Water ") or not mat or mat.get_path_name().split(".")[0] not in {"/Game/AIGolfer/Generated/Hole12/M_CreekWater_V2","/Game/AIGolfer/Generated/Hole12/M_CreekWater_V3"}:
        raise RuntimeError("Refusing to replace custom water: "+a.get_actor_label())
module=runpy.run_path(str(Path(__file__).with_name("hole12_water_material.py")))
material=module["creek_material"]()
if not unreal.EditorAssetLibrary.save_loaded_asset(material,only_if_is_dirty=True):
    raise RuntimeError("Could not save water material")
added=[]
try:
    for body in records:
        a=actors.spawn_actor_from_class(unreal.GolfWaterSurface,unreal.Vector(center.x,center.y,landscape.get_actor_location().z),unreal.Rotator())
        if not a:
            raise RuntimeError("Could not spawn water body")
        added.append(a)
        a.set_actor_label("AI Golfer - staged water "+body["id"])
        if not a.build_surface([unreal.Vector(*v) for v in body["vertices_cm"]],body["triangles"],material):
            raise RuntimeError("Could not build "+body["id"])
        unreal.log(f"Staged {body['id']}: {body['area_m2']:.1f} m2, level {body['level_cm']:.1f} cm; exposed estimate {body['visible_center_fraction']:.1%}")
except Exception:
    for a in added:
        actors.destroy_actor(a)
    raise
# Only remove old actors after all replacement meshes have been created.
# If removal/save fails, close without saving and restore the map backup.
for a in old:
    if not actors.destroy_actor(a):
        raise RuntimeError("Could not remove old water; close without saving")
for a,b in zip(added,records):
    a.set_actor_label("AI Golfer - Water "+b["id"])
if not levels.save_current_level():
    raise RuntimeError("Could not save Hole12; restore map backup")
unreal.log(f"AI Golfer: polygon shoreline water saved ({len(added)} bodies); terrain unchanged")
