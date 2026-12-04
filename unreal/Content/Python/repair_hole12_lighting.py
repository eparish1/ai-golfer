"""Repair only the generated outdoor lights in the existing Hole12 level.

Back up the saved map before running. No terrain rebuild or lighting bake.
"""
import os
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
diagnostic = os.environ.get("AIGOLFER_DIAGNOSTIC_LIGHTING") == "1"
restore_atmosphere = os.environ.get("AIGOLFER_RESTORE_ATMOSPHERE") == "1"
if diagnostic and restore_atmosphere:
    raise RuntimeError("Choose diagnostic lighting or restore atmosphere, not both")
atmosphere = None
if restore_atmosphere:
    atmosphere = find_component("AI Golfer - Sky", unreal.SkyAtmosphere, unreal.SkyAtmosphereComponent)
    fog = find_component("AI Golfer - Fog", unreal.ExponentialHeightFog, unreal.ExponentialHeightFogComponent)
sun.set_mobility(unreal.ComponentMobility.MOVABLE)
sky.set_mobility(unreal.ComponentMobility.MOVABLE)
sky.set_real_time_capture(False)
if diagnostic:
    # Isolate a conventional low-intensity directional light. This is a
    # diagnostic scene, not the physically calibrated daylight profile.
    unreal.log("Original sun intensity: " + str(sun.get_editor_property("intensity")))
    sun.set_intensity(10.0)
    sun.set_editor_property("atmosphere_sun_light", False)
    sky.set_intensity(0.0)
    sky.set_visibility(False)
    for a in scene:
        if isinstance(a, unreal.SkyAtmosphere):
            component = a.get_component_by_class(unreal.SkyAtmosphereComponent)
        elif isinstance(a, unreal.ExponentialHeightFog):
            component = a.get_component_by_class(unreal.ExponentialHeightFogComponent)
        else:
            continue
        if component is None:
            raise RuntimeError("Missing atmosphere or fog component: " + a.get_actor_label())
        component.set_visibility(False, True)
    unreal.log("AI Golfer: diagnostic lighting: sun 10 lux, skylight/atmosphere/fog disabled")
elif restore_atmosphere:
    # Change only atmosphere and its sun association relative to the diagnostic scene.
    sun.set_intensity(10.0)
    sun.set_editor_property("atmosphere_sun_light", True)
    atmosphere.set_visibility(True, True)
    sky.set_intensity(0.0)
    sky.set_visibility(False)
    fog.set_visibility(False, True)
else:
    sky.recapture_sky()
if not levels.save_current_level():
    raise RuntimeError("Could not save repaired Hole12")
unreal.log("AI Golfer: repaired movable lighting and saved " + target)
unreal.log("AI Golfer: saved sun intensity: " + str(sun.get_editor_property("intensity")))

if restore_atmosphere:
    unreal.log("AI Golfer: saved atmosphere enabled; sun 10 lux; skylight and fog disabled")
