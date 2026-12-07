"""Correct the generated Augusta sky altitude and apply a mild outdoor grade."""
import math
import unreal

SKY_LABEL="AI Golfer - Sky"
GRADE_LABEL="AI Golfer - Outdoor Grade"
GROUND_CLEARANCE_CM=5000.


def apply_daylight(actors,scene,sky_actor,atmosphere,*,required=False):
    terrain=[actor for actor in scene if isinstance(actor,unreal.Landscape)]
    if len(terrain)!=1:
        if required:
            raise RuntimeError("Expected exactly one generated Landscape for Augusta daylight")
        unreal.log_warning("Augusta daylight skipped: expected one Landscape")
        return False
    center,extent=terrain[0].get_actor_bounds(False)
    ground_z=center.z-extent.z-GROUND_CLEARANCE_CM
    if not math.isfinite(ground_z) or not extent.z>=0:
        raise RuntimeError("Invalid Augusta landscape altitude")
    volumes=[a for a in scene if isinstance(a,unreal.PostProcessVolume)]
    grade=None
    if any(a.get_actor_label()!=GRADE_LABEL for a in volumes) or len(volumes)>1:
        unreal.log_warning("Using existing post-process setup; leaving the color grade untouched")
    else:
        settings=unreal.PostProcessSettings()
        for key,value in dict(
            # Default UE exposure compensation is +1; retain eye adaptation
            # but give the bright turf and sky more headroom.
            auto_exposure_bias=.65,
            color_saturation=unreal.Vector4(1.,1.,1.,1.10),
            color_contrast=unreal.Vector4(1.,1.,1.,1.025),
        ).items():
            settings.set_editor_property("override_"+key,True)
            settings.set_editor_property(key,value)
        grade=volumes[0] if volumes else actors.spawn_actor_from_class(
            unreal.PostProcessVolume,unreal.Vector(),unreal.Rotator())
        if grade is None:
            raise RuntimeError("Could not create Augusta outdoor grade")
        grade.set_actor_label(GRADE_LABEL)
        grade.set_editor_property("settings",settings)
        grade.set_editor_property("unbound",True)

    # Unreal's default top-at-world-origin can put the simulated planet's
    # ground plane through low parts of a real-elevation landscape.
    atmosphere.set_mobility(unreal.ComponentMobility.MOVABLE)
    atmosphere.set_editor_property("transform_mode",
        unreal.SkyAtmosphereTransformMode.PLANET_TOP_AT_COMPONENT_TRANSFORM)
    sky_actor.set_actor_location(unreal.Vector(center.x,center.y,ground_z),False,True)
    if abs(sky_actor.get_actor_location().z-ground_z)>1.:
        raise RuntimeError("Could not place Augusta atmosphere below terrain")
    unreal.log(f"Augusta daylight: atmosphere ground at {ground_z/100.:.1f} m, "
        f"outdoor grade {'applied' if grade else 'left unchanged'}")
    return True
