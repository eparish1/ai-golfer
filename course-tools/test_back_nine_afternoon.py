"""Validate the lighting geometry and installer contract without an Unreal runtime."""
from datetime import datetime
from pathlib import Path
import runpy
from types import SimpleNamespace

import pytest

from solar_lighting import solar_position

SCRIPT = Path(__file__).resolve().parents[1]/"unreal/Content/Python/back_nine_afternoon.py"
MAP = "/Game/Maps/AugustaBackNine"


@pytest.fixture
def lighting(monkeypatch):
    class Actor:
        def __init__(self, label):
            self.label = label

        def get_actor_label(self):
            return self.label

        def get_component_by_class(self, cls):
            return self

        def __getattr__(self, method):
            return lambda *args: calls.append((self.label, method, args))

    class DirectionalLight(Actor):
        pass

    class SkyLight(Actor):
        pass

    class SkyAtmosphere(Actor):
        pass

    calls = []
    scene = [DirectionalLight("AI Golfer - Sun"), SkyLight("AI Golfer - Skylight"),
             SkyAtmosphere("AI Golfer - Sky")]
    unreal = SimpleNamespace(
        EditorActorSubsystem=object(),
        DirectionalLight=DirectionalLight, SkyLight=SkyLight, SkyAtmosphere=SkyAtmosphere,
        DirectionalLightComponent=object(), SkyLightComponent=object(),
        SkyAtmosphereComponent=object(), Rotator=lambda **kwargs: kwargs,
        get_editor_subsystem=lambda cls: SimpleNamespace(get_all_level_actors=lambda: scene),
        ComponentMobility=SimpleNamespace(MOVABLE="movable"),
        log=lambda msg: None, log_warning=lambda msg: None,
    )
    monkeypatch.setitem(__import__("sys").modules, "unreal", unreal)
    return runpy.run_path(str(SCRIPT)), scene, calls


def test_afternoon_uses_augusta_sun_direction_and_fills_shadows(lighting):
    module, _, calls = lighting
    assert module["apply_afternoon"](MAP)
    values = {(label, method): args for label, method, args in calls}
    expected = solar_position(33.495, -82.020, datetime.fromisoformat("2026-04-12T16:45:00-04:00"))
    rotation, _ = values["AI Golfer - Sun", "set_actor_rotation"]
    assert rotation["pitch"] == pytest.approx(-expected["altitude_deg"], abs=.001)
    assert rotation["yaw"] == pytest.approx(expected["light_yaw_deg"], abs=.001)
    assert values["AI Golfer - Sun", "set_temperature"] == (5450.0,)
    assert ("AI Golfer - Sun", "set_intensity") not in values
    assert values["AI Golfer - Skylight", "set_real_time_capture"] == (False,)
    assert calls[-1][:2] == ("AI Golfer - Skylight", "recapture_sky")


def test_refuses_standalone_and_does_not_change_custom_rig(lighting):
    module, scene, calls = lighting
    with pytest.raises(RuntimeError, match="only supports"):
        module["apply_afternoon"]("/Game/Maps/Hole12")
    scene.append(type(scene[0])("Custom sunlight"))
    assert not module["apply_afternoon"](MAP)
    with pytest.raises(RuntimeError, match="expected the three"):
        module["apply_afternoon"](MAP, required=True)
    assert not calls
