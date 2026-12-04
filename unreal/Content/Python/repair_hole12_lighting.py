"""Repair only the generated outdoor lights in the existing Hole12 level.

Back up the saved map before running. No terrain rebuild or lighting bake.
"""
import unreal

levels = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
target = "/Game/Maps/Hole12"
if not unreal.EditorAssetLibrary.does_asset_exist(target):
    raise RuntimeError("Generate Hole12 before repairing its lights")
if not levels.load_level(target):
    raise RuntimeError("Could not load " + target)
scene = actors.get_all_level_actors()
if not any(isinstance(a, unreal.LandscapeProxy) for a in scene):
    raise RuntimeError("Hole12 has no landscape; no lighting changes made")
if not any(isinstance(a, unreal.PlayerStart) for a in scene):
    raise RuntimeError("Hole12 has no PlayerStart; no lighting changes made")

def find_component(label, cls, component_cls):
    matches = [a for a in scene if isinstance(a, cls) and a.get_actor_label() == label]
    if len(matches) != 1:
        raise RuntimeError("Expected exactly one generated light: " + label)
    component = matches[0].get_component_by_class(component_cls)
    if component is None:
        raise RuntimeError("Missing component: " + label)
    return component

sun = find_component("AI Golfer - Sun", unreal.DirectionalLight, unreal.DirectionalLightComponent)
sky = find_component("AI Golfer - Skylight", unreal.SkyLight, unreal.SkyLightComponent)
sun.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
sky.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
sky.set_real_time_capture(False)
sky.recapture_sky()
if not levels.save_current_level():
    raise RuntimeError("Could not save repaired Hole12")
unreal.log("AI Golfer: repaired movable lighting and saved " + target)
