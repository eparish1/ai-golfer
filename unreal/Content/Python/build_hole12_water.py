"""Add mapped water meshes to a selected Landscape (or run from scene builder).

Water levels are approximate; use exported overrides if the DEM buries the water.
No automatic terrain modification and no replacement of existing water actors.
"""
import json
import os
import runpy
from pathlib import Path
import unreal

def build_water_scene(landscape, manifest_path):
    path=Path(manifest_path)
    manifest=json.loads(path.read_text())
    if not manifest.get("water"):
        return
    records=json.loads((path.parent/manifest["water"]).read_text())["bodies"]
    if not records:
        unreal.log_warning("No mapped water bodies in exported course")
        return
    actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    if any(isinstance(a,unreal.GolfWaterSurface) for a in actors.get_all_level_actors()):
        raise RuntimeError("Water actors already exist; inspect or remove manually before rebuilding")
    center,extent=landscape.get_actor_bounds(False)
    origin_z=landscape.get_actor_location().z
    module=runpy.run_path(str(Path(__file__).with_name("hole12_water_material.py")))
    mat=module["creek_material"]()
    for body in records:
        vertices=[unreal.Vector(*v) for v in body["vertices_cm"]]
        actor=actors.spawn_actor_from_class(unreal.GolfWaterSurface,
            unreal.Vector(center.x,center.y,origin_z),unreal.Rotator())
        if not actor:
            raise RuntimeError("Water actor spawn failed")
        actor.set_actor_label("AI Golfer - Water "+body["id"])
        if not actor.build_surface(vertices,body["triangles"],mat):
            actors.destroy_actor(actor)
            raise RuntimeError("Invalid exported water mesh: "+body["id"])
        if body["visible_center_fraction"]<.7:
            unreal.log_warning("Likely partially buried water: "+body["id"])
    unreal.log("Created "+str(len(records))+" mapped water surfaces; inspect waterlines and save manually.")

if __name__=="__main__":
    root=Path(unreal.Paths.project_dir()).resolve().parent
    path=Path(os.environ.get("AIGOLFER_LANDSCAPE_MANIFEST",str(root/"data/unreal/hole12/landscape.json")))
    actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    selected=[a for a in actors.get_selected_level_actors() if isinstance(a,unreal.Landscape)]
    if len(selected)!=1:
        raise RuntimeError("Select exactly one Landscape")
    build_water_scene(selected[0],path)
