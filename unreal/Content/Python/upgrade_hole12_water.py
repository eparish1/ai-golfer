"""Apply the V3 creek material to existing generated water, without changing geometry."""
import json
import os
from pathlib import Path
import runpy
import unreal

root=Path(unreal.Paths.project_dir()).resolve().parent
manifest=Path(os.environ.get("AIGOLFER_LANDSCAPE_MANIFEST",str(root/"data/unreal/hole12/landscape.json")))
m=json.loads(manifest.read_text())
levels=unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
if not levels.load_level("/Game/Maps/Hole12"):
    raise RuntimeError("Could not load Hole12")
scene=actors.get_all_level_actors()
water=[a for a in scene if isinstance(a,unreal.GolfWaterSurface)]
if not water:
    raise RuntimeError("No generated water actors found; do not save changes")
components=[]
for actor in water:
    mesh=actor.get_component_by_class(unreal.ProceduralMeshComponent)
    if mesh is None:
        raise RuntimeError("Missing water mesh: "+actor.get_actor_label())
    old=mesh.get_material(0)
    if old is None or old.get_path_name().split(".")[0] not in {
        "/Game/AIGolfer/Generated/Hole12/M_CreekWater_V2",
        "/Game/AIGolfer/Generated/Hole12/M_CreekWater_V3"}:
        raise RuntimeError("Refusing to replace custom water material on "+actor.get_actor_label())
    components.append((actor,mesh,old))
module=runpy.run_path(str(Path(__file__).with_name("hole12_water_material.py")))
material=module["creek_material"]()
if not unreal.EditorAssetLibrary.save_loaded_asset(material,only_if_is_dirty=True):
    raise RuntimeError("Could not save new water material")
try:
    for actor,mesh,_ in components:
        actor.modify()
        mesh.modify()
        mesh.set_material(0,material)
        unreal.log("AI Golfer: updated "+actor.get_actor_label())
    if not levels.save_current_level():
        raise RuntimeError("Could not save updated Hole12")
except Exception:
    for actor,mesh,old in components:
        mesh.set_material(0,old)
    raise
for body in m.get("water_bodies",[]):
    unreal.log(f"Water body {body['id']}: level {body['level_cm']:.1f} cm; estimated exposed center fraction {body['visible_center_fraction']:.1%}")
unreal.log(f"AI Golfer: creek V3 material saved on {len(components)} water actors; geometry unchanged")
