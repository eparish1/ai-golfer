"""Install a static late-afternoon look on the generated Augusta maps."""
import os
import runpy
from pathlib import Path

import unreal

TARGETS = ("/Game/Maps/AugustaBackNine", "/Game/Maps/AugustaBackNineSmooth", "/Game/Maps/AugustaFrontNine")
# Course coordinates: East +X, South +Y. From course-tools/solar_lighting.py
# at Augusta (33.495 N, 82.020 W), April 12, 2026, 16:45 EDT.
SUN_PITCH = -38.5067
SUN_YAW = -17.5141
# Raking is a visual alternative, not a claim about actual tournament time.
LOOKS={
    "afternoon":(SUN_PITCH,5450.,.38),
    "raking":(-24.,5200.,.32),
}


def apply_afternoon(target, *, required=False, look="afternoon"):
    if look not in LOOKS:
        raise RuntimeError("Unsupported Augusta lighting look: "+look)
    sun_pitch,temperature,sky_fill=LOOKS[look]
    if target not in TARGETS:
        raise RuntimeError("Afternoon lighting only supports generated Augusta maps")
    actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    scene = actors.get_all_level_actors()

    def generated_actor(actor_class, label, component_class):
        matches = [a for a in scene if isinstance(a, actor_class)]
        if len(matches) == 1 and matches[0].get_actor_label() == label:
            component = matches[0].get_component_by_class(component_class)
            if component is not None:
                return matches[0], component
        return None, None

    sun_actor, sun = generated_actor(
        unreal.DirectionalLight, "AI Golfer - Sun", unreal.DirectionalLightComponent)
    _, skylight = generated_actor(
        unreal.SkyLight, "AI Golfer - Skylight", unreal.SkyLightComponent)
    sky_actor, atmosphere = generated_actor(
        unreal.SkyAtmosphere, "AI Golfer - Sky", unreal.SkyAtmosphereComponent)
    if sun is None or skylight is None or atmosphere is None:
        message = "Afternoon lighting skipped: expected the three generated outdoor lights with no replacements."
        if required:
            raise RuntimeError(message)
        unreal.log_warning(message)
        return False

    daylight=runpy.run_path(str(Path(__file__).with_name("augusta_daylight.py")))
    if not daylight["apply_daylight"](actors,scene,sky_actor,atmosphere,required=required):
        return False
    # Keep the existing sun intensity, fog and shadow budget.
    sun.set_mobility(unreal.ComponentMobility.MOVABLE)
    sun_actor.set_actor_rotation(unreal.Rotator(roll=0, pitch=sun_pitch, yaw=SUN_YAW), False)
    sun.set_temperature(temperature)
    sun.set_use_temperature(True)
    sun.set_light_source_angle(0.5357)
    sun.set_editor_property("atmosphere_sun_light", True)
    atmosphere.set_visibility(True, True)
    # Capture the updated sky once, not during play. Leave a cool fill in shade.
    skylight.set_mobility(unreal.ComponentMobility.MOVABLE)
    skylight.set_real_time_capture(False)
    skylight.set_intensity(sky_fill)
    skylight.set_visibility(True, True)
    skylight.recapture_sky()
    unreal.log(f"Augusta light: {look}, sun {-sun_pitch:.1f} degrees above horizon, skylight {sky_fill:.2f}")
    return True


if __name__ == "__main__":
    target = os.environ["AIGOLFER_MAP_TARGET"]
    if target not in TARGETS:
        raise RuntimeError("Afternoon lighting only supports generated Augusta maps")
    levels = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    if not levels.load_level(target):
        raise RuntimeError("Could not load the existing Augusta map")
    apply_afternoon(target, required=True, look=os.environ.get("AIGOLFER_AUGUSTA_LIGHT_LOOK","afternoon"))
    if not levels.save_current_level():
        raise RuntimeError("Could not save the afternoon lighting")
    Path(os.environ["AIGOLFER_SETUP_MARKER"]).write_text(target + "\n")
