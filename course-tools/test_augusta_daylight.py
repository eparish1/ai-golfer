"""Exercise the sky placement and grade without starting Unreal."""
from pathlib import Path
import runpy
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch


ENTRY=Path(__file__).resolve().parents[1]/"unreal/Content/Python/augusta_daylight.py"


class Volume:
    def __init__(self,label):
        self.label=label
        self.set_editor_property=Mock()
    def get_actor_label(self): return self.label
    def set_actor_label(self,label): self.label=label


class Landscape:
    def get_actor_bounds(self,collision):
        return SimpleNamespace(x=112.,y=26.,z=1200.),SimpleNamespace(z=2000.)


class Daylight(unittest.TestCase):
    def run_daylight(self,volume=None):
        vector=lambda x=0,y=0,z=0: SimpleNamespace(x=x,y=y,z=z)
        settings=SimpleNamespace(set_editor_property=Mock())
        ue=SimpleNamespace(Landscape=Landscape,PostProcessVolume=Volume,Vector=vector,
            Vector4=lambda *v:v,Rotator=lambda:None,PostProcessSettings=lambda:settings,
            ComponentMobility=SimpleNamespace(MOVABLE="movable"),log=Mock(),log_warning=Mock(),
            SkyAtmosphereTransformMode=SimpleNamespace(PLANET_TOP_AT_COMPONENT_TRANSFORM="component"))
        actor=SimpleNamespace(location=vector())
        def move(p,*_): actor.location=p
        actor.set_actor_location=move
        actor.get_actor_location=lambda:actor.location
        atmosphere=SimpleNamespace(set_mobility=Mock(),set_editor_property=Mock())
        spawned=Volume("new")
        actors=SimpleNamespace(spawn_actor_from_class=Mock(return_value=spawned))
        with patch.dict(sys.modules,unreal=ue):
            fn=runpy.run_path(str(ENTRY))["apply_daylight"]
            scene=[Landscape()]+([volume] if volume else [])
            self.assertTrue(fn(actors,scene,actor,atmosphere,required=True))
        self.assertEqual(actor.location.z,-5800.)
        self.assertEqual(actor.location.x,112.)
        atmosphere.set_editor_property.assert_called_once_with("transform_mode","component")
        return actors,settings,spawned

    def test_new_grade(self):
        actors,settings,volume=self.run_daylight()
        actors.spawn_actor_from_class.assert_called_once()
        self.assertEqual(volume.label,"AI Golfer - Outdoor Grade")
        settings.set_editor_property.assert_any_call("override_auto_exposure_bias",True)
        settings.set_editor_property.assert_any_call("auto_exposure_bias",.65)

    def test_authored_grade_preserved(self):
        authored=Volume("Custom grade")
        actors,settings,_=self.run_daylight(authored)
        actors.spawn_actor_from_class.assert_not_called()
        settings.set_editor_property.assert_not_called()
        authored.set_editor_property.assert_not_called()
