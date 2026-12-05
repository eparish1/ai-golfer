"""Opt-in physical daylight calibration on the existing map. Back up first."""
import math
import os
import unreal

lux=float(os.environ.get("AIGOLFER_SUN_LUX","45000"))
ev=float(os.environ.get("AIGOLFER_EXPOSURE_EV100","13"))
ambient=float(os.environ.get("AIGOLFER_SKYLIGHT_INTENSITY","0.5"))
if not (math.isfinite(lux) and 1000<=lux<=120000 and math.isfinite(ev) and 7<=ev<=18
        and math.isfinite(ambient) and 0<=ambient<=2):
    raise RuntimeError("Invalid daylight parameters")
levels=unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
if not levels.load_level("/Game/Maps/Hole12"):
    raise RuntimeError("Could not load Hole12")
scene=actors.get_all_level_actors()
def component(label,cls):
    matches=[a for a in scene if a.get_actor_label()==label]
    if len(matches)!=1:
        raise RuntimeError("Expected one actor: "+label)
    result=matches[0].get_component_by_class(cls)
    if result is None:
        raise RuntimeError("Missing component: "+label)
    return result
sun=component("AI Golfer - Sun",unreal.DirectionalLightComponent)
sky=component("AI Golfer - Skylight",unreal.SkyLightComponent)
atmosphere=component("AI Golfer - Sky",unreal.SkyAtmosphereComponent)
fog=component("AI Golfer - Fog",unreal.ExponentialHeightFogComponent)
label="AI Golfer - Daylight Exposure"
volumes=[a for a in scene if isinstance(a,unreal.PostProcessVolume)]
if any(a.get_actor_label()!=label for a in volumes) or len(volumes)>1:
    raise RuntimeError("Existing unrelated post-process volume; refusing to override")
# Fixed physical exposure; shutter in reciprocal seconds at f/8 ISO 100.
# EV100=log2(N^2 * shutter * 100/ISO).
settings=unreal.PostProcessSettings()
for key,value in {
    "auto_exposure_method":unreal.AutoExposureMethod.AEM_MANUAL,
    "auto_exposure_apply_physical_camera_exposure":True,
    "auto_exposure_bias":0.,
    "camera_iso":100.,
    "camera_shutter_speed":2.**ev/64.,
    "depth_of_field_fstop":8.,
    "depth_of_field_focal_distance":0.,
    "motion_blur_amount":0.,
}.items():
    settings.set_editor_property("override_"+key,True)
    settings.set_editor_property(key,value)
volume=volumes[0] if volumes else actors.spawn_actor_from_class(unreal.PostProcessVolume,unreal.Vector(),unreal.Rotator())
if volume is None:
    raise RuntimeError("Could not create daylight exposure volume")
volume.set_actor_label(label)
volume.set_editor_property("unbound",True)
volume.set_editor_property("priority",100.)
volume.set_editor_property("settings",settings)
sun.set_mobility(unreal.ComponentMobility.MOVABLE)
sun.set_intensity(lux)
sun.set_editor_property("atmosphere_sun_light",True)
atmosphere.set_visibility(True,True)
fog.set_visibility(False,True)
sky.set_mobility(unreal.ComponentMobility.MOVABLE)
sky.set_real_time_capture(False)
sky.set_intensity(ambient)
sky.set_visibility(ambient>0)
if ambient>0:
    sky.recapture_sky()
if not levels.save_current_level():
    raise RuntimeError("Could not save calibrated daylight map")
unreal.log(f"AI Golfer: daylight saved: {lux} lux, EV100 {ev}, skylight {ambient}, fog off")
