"""Run in the Unreal Editor AFTER importing the landscape and selecting its actor.

Creates a tee PlayerStart and outdoor lighting if absent. Saves nothing automatically.
"""
import json
import os
from pathlib import Path
import unreal

path = Path(os.environ.get("AIGOLFER_LANDSCAPE_MANIFEST",
    str(Path(unreal.Paths.project_dir()).resolve().parent / "data/unreal/hole12/landscape.json")))
manifest = json.loads(path.read_text())
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
selected = [a for a in actors.get_selected_level_actors() if isinstance(a, unreal.Landscape)]
if len(selected) != 1:
    raise RuntimeError("Select exactly one imported Landscape actor in a non-partitioned level")
landscape = selected[0]
center, extent = landscape.get_actor_bounds(False)
expected_x, expected_y = manifest["extent_cm"]
if abs(2*extent.x-expected_x)>max(200,expected_x*0.01) or abs(2*extent.y-expected_y)>max(200,expected_y*0.01):
    raise RuntimeError("Landscape bounds do not match manifest. Check component count and XY scale.")
# The reference height is the Landscape actor's Z location, not the Z bounds center.
base_z = landscape.get_actor_location().z
start = manifest["player_start"]
x,y,z = start["location_cm"]
position = unreal.Vector(center.x+x,center.y+y,base_z+z)
rotation = unreal.Rotator(roll=0,pitch=0,yaw=start["yaw_deg"])
existing = actors.get_all_level_actors()
def actor(label, cls, location, rotation):
    found = next((a for a in actors.get_all_level_actors() if a.get_actor_label()==label),None)
    if found is None:
        found = actors.spawn_actor_from_class(cls,location,rotation)
        if not found:
            raise RuntimeError("Could not spawn "+label)
        found.set_actor_label(label)
    else:
        found.set_actor_location(location,False,False)
        found.set_actor_rotation(rotation,False)
    return found

tee_label = start["name"] if manifest.get("course_id") in ("augusta-front-nine","augusta-back-nine") else "Hole 12 Tee"
player = actor("AI Golfer - "+tee_label,unreal.PlayerStart,position,rotation)
origin = unreal.Vector(center.x,center.y,base_z)
zero = unreal.Rotator(0,0,0)
lighting=manifest.get("lighting",{})
safe=os.environ.get("AIGOLFER_SAFE_LIGHTING")=="1"
sun_rotation=unreal.Rotator(roll=0,pitch=lighting.get("light_pitch_deg",-42),yaw=lighting.get("light_yaw_deg",-35))
for cls,label,rot in [
    (unreal.DirectionalLight,"AI Golfer - Sun",sun_rotation),
    (unreal.SkyAtmosphere,"AI Golfer - Sky",zero),
    (unreal.SkyLight,"AI Golfer - Skylight",zero),
    (unreal.ExponentialHeightFog,"AI Golfer - Fog",zero),
]:
    if not any(isinstance(a,cls) for a in existing):
        new_actor = actor(label,cls,origin,rot)
        if cls == unreal.DirectionalLight:
            component = new_actor.get_component_by_class(unreal.DirectionalLightComponent)
            component.set_editor_property("mobility",unreal.ComponentMobility.MOVABLE)
            component.set_editor_property("atmosphere_sun_light",True)
            component.set_editor_property("intensity",10.0 if safe else float(lighting.get("intensity_lux",90000)))
            component.set_editor_property("light_source_angle",0.535)
        elif cls == unreal.SkyLight:
            component = new_actor.get_component_by_class(unreal.SkyLightComponent)
            component.set_editor_property("mobility",unreal.ComponentMobility.MOVABLE)
            component.set_real_time_capture(False)
            if safe:
                component.set_intensity(0.0)
                component.set_visibility(False)
            else:
                component.recapture_sky()
        elif cls == unreal.ExponentialHeightFog:
            component = new_actor.get_component_by_class(unreal.ExponentialHeightFogComponent)
            component.set_editor_property("fog_density",0.004)
            if safe:
                component.set_visibility(False,True)
actors.set_selected_level_actors([player])
unreal.log("AI Golfer: tee placed at "+str(position)+". Save the level, then use Play from default PlayerStart.")
unreal.log("Check the tee faces the green. Use only one PlayerStart and verify landscape Y orientation.")
