"""Asset placement geometry can be checked without starting Unreal."""
from pathlib import Path
import runpy
import sys
from types import ModuleType
from unittest.mock import patch


def bank(x, y):
    return dict(vertices_cm=[[x,y,10],[x+300,y,10],[x,y+300,10]],
                triangles=[0,1,2])


def test_spatial_water_audio_covers_course_without_duplicates():
    script=Path(__file__).resolve().parents[1]/"unreal/Content/Python/place_hole12_ambience.py"
    with patch.dict(sys.modules, {"unreal": ModuleType("unreal")}):
        sites=runpy.run_path(str(script))["water_audio_sites"]
    bodies=[bank(200,0),bank(200,300),bank(40000,0),bank(100000,0)]
    tees=[[0,0,0],[40000,0,0]]
    assert sites(bodies,tees)==[(40100,100,10),(300,100,10)]
    assert len(sites(bodies,tees,max_sources=1))==1
    assert sites([],tees)==[]
    assert sites(bodies,tees[:1],max_tee_distance=23000)==[(300,100,10)]
