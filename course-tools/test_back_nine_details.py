import numpy as np
from shapely.geometry import Polygon
from detail_back_nine import generate_holes, MARGIN, PLANTS
from back_nine_landmarks import clubhouse_mesh, named_way
from build_hole_foliage import SPECIES, foliage
from surface_map import PALETTE


def fixture():
    holes=[]
    for n in range(10,19):
        x=(n-14)*14000
        holes.append({"name":str(n),"number":n,
                      "centerline_cm":[[x,-24000,0],[x,10000,0]]})
    m={"holes":holes,"extent_cm":[150000,100000],"surface_extent_cm":[150000,100000]}
    rgb=np.tile(np.asarray(PALETTE['rough'],np.uint8)[None,None,:],(240,360,1))
    # Green circles over an otherwise available rough scene.
    y,x=np.meshgrid(np.linspace(-50000,50000,240),np.linspace(-75000,75000,360),indexing="ij")
    for h in holes:
        cx,cy,_=h["centerline_cm"][-1]
        rgb[(x-cx)**2+(y-cy)**2<1750.**2]=PALETTE["green"]
    return m,rgb


def test_all_eight_holes_get_matching_local_vegetation_and_three_unique_views():
    m,rgb=fixture()
    plants,views=generate_holes(m,rgb,lambda x,y:.01*x,np.zeros((0,2)),
                                [{"kind":"clubhouse","center_cm":[63000,12000,0]}])
    assert len(views)==24
    assert len({v["tag"] for v in views})==24
    assert {p["hole"] for p in plants}==set(range(11,19))
    for p in plants:
        x,y,z=p["location_cm"]
        assert tuple(rgb[int((y/100000.+.5)*rgb.shape[0]),int((x/150000.+.5)*rgb.shape[1])]) in MARGIN
        assert z==.01*x
        assert p["role"] in {r[0] for r in PLANTS[p["hole"]]}


def test_native_mesh_payload_splits_walls_and_roof():
    poly=Polygon([(0,0),(2400,0),(2400,1800),(900,1800),(900,1300),(0,1300)])
    a=clubhouse_mesh(poly,20.,"fixture")
    assert a["kind"]=="clubhouse" and a["center_cm"][2]==20.
    assert 0<a["stone_index_count"]<len(a["triangles"])
    assert a["stone_index_count"]%3==0
    assert max(a["triangles"])<len(a["vertices_cm"])==len(a["normals"])==len(a["uv"])
    assert np.isfinite(np.array(a["normals"])).all()


def test_exact_named_way_does_not_take_same_name_at_other_id():
    points=[{"type":"node","id":3,"lat":1,"lon":2},{"type":"node","id":4,"lat":1,"lon":3}]
    ways=[{"type":"way","id":i,"tags":{"name":"Ben Hogan Bridge"},"nodes":[3,4]} for i in (50,51)]
    w=named_way({"elements":points+ways},51,"hogan")
    assert w["id"]==51 and w["geometry"]==points


def test_species_lod0_budgets_and_endpoints():
    for role in SPECIES:
        points,normals,colors,uv,faces=foliage(role)
        assert points[:,1].max()>.5
        assert np.isfinite(normals).all() and np.isfinite(colors).all()
        assert len(faces)<12000 and len(points)==len(faces)*3
        assert int(faces.max())==len(points)-1
