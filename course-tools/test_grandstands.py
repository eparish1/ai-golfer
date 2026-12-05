import json
import numpy as np
import pytest

from detail_grandstands import SOURCE, find_site, map_registration
from grandstand_mesh import mesh


def test_all_confirmed_sites_and_no_filled_hillsides():
    src=json.loads(SOURCE.read_text())
    holes={h for site in src["sites"] for h in site["holes"]}
    assert len(src["sites"])==7
    assert holes==set(range(11,18))
    assert len(set(s["id"] for s in src["sites"]))==7


def test_affine_fits_course_controls_in_meters():
    src=json.loads(SOURCE.read_text())
    p=np.array(src["green_control_pixels"])
    expected=np.array([[1.2,.4],[-.3,.9],[2.,5.]])
    w=np.column_stack((p,np.ones(9)))@expected
    out,error=map_registration(src,[{"green_cm":[*(xy*100),0]} for xy in w])
    np.testing.assert_allclose(out,expected,atol=1e-9)
    assert error.max()<1e-9


def test_fit_moves_out_of_play_and_keeps_footprint_clear():
    cfg={"search_m":20., "width_m":12.,"rows":5}
    # Fairway at x>0; search must not center the stand or its front there.
    permit=lambda p:p[:,0]<0.
    c,yaw,rot,w,rows,offset,z=find_site(cfg,np.array([1.,0.]),np.array([25.,0.]),permit,
                                  lambda p:p[:,0]*.05,np.zeros((0,2)))
    assert c[0]<-2. and offset>3. and z<=0
    assert w==12 and rows==5
    with pytest.raises(ValueError,match="No safe fit"):
        find_site(dict(cfg,id="fixture"),np.zeros(2),np.array([25.,0.]),lambda p:p[:,0]>500,
                  lambda p:p[:,0]*.05,np.zeros((0,2)))


def test_mesh_has_two_material_sections_and_grounded_supports():
    a=mesh(18.,8,1.2,[(0.,0.,-1.8,2.13)])
    v=np.array(a["vertices_cm"])
    assert a["stone_index_count"]%3==0
    assert 0<a["stone_index_count"]<len(a["triangles"])
    assert len(v)==len(a["uv"])==len(a["normals"])
    assert max(a["triangles"])==len(v)-1
    assert v[:,2].min()==pytest.approx(-180.)
    assert np.max(v[:,2])>400
    assert np.isfinite(v).all()
