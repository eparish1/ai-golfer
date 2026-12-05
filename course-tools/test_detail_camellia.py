import numpy as np

from build_azalea_meshes import CAMELLIA_ROLE, shrub
from detail_camellia import place_camellias
from surface_map import PALETTE


def test_planting_stays_clear_of_all_playable_ground_and_tree_trunks():
    def surface(x,y):
        return PALETTE["green" if x<1300 else "rough"]
    clear=lambda p: np.linalg.norm(np.asarray(p)-[2000,-1600])>95
    make=lambda: place_camellias([0.,0.],[1.,0.],surface,lambda x,y:.05*x,clear)
    shrubs=make()
    assert shrubs==make() and shrubs
    for i,p in enumerate(shrubs):
        x,y,z=p["location_cm"]
        assert x-150>=1300 and z==.05*x and clear([x,y])
        assert p["role"]==CAMELLIA_ROLE and 100<p["height_cm"]<210
        for other in shrubs[:i]:
            assert np.linalg.norm(np.array([x,y])-other["location_cm"][:2])>=185


def test_original_camellia_mesh_is_budgeted_and_has_multiple_bloom_layers():
    verts,normals,colors,uv,faces=shrub(CAMELLIA_ROLE)
    assert 6000<len(faces)<12000
    assert len(verts)==len(normals)==len(colors)==len(uv)
    assert np.isfinite(verts).all() and verts[:,1].min()>=-.02
    red=(colors[:,0]>colors[:,1]*2)&(colors[:,0]>.2)
    assert 0<np.mean(red)<.22
    assert np.max(colors[red,0])-np.min(colors[red,0])>.19
