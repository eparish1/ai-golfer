import json
from pathlib import Path

import numpy as np
import pytest

from build_back_nine import HOLES, attach_routes, routes
from build_hole_foliage import FRONT_ROLES, foliage
from detail_front_nine import DESIGNS, generate, REFERENCE
from surface_map import PALETTE


def osm(n):
    return {"type":"way","id":n,"tags":{"golf":"hole","golf:course:name":"Augusta National",
            "ref":str(n),"par":"4","name":f"Hole {n}"},
            "geometry":[{"lon":-82.025,"lat":33.500},{"lon":-82.024,"lat":33.501}]}


def test_route_selection_keeps_only_the_requested_nine():
    fake={**osm(90),"tags":{**osm(3)["tags"],"golf:course:name":"Par 3 Course"}}
    data={"elements":[osm(n) for n in range(1,19)]+[fake]}
    assert [h["number"] for h in routes(data)]==list(HOLES)
    front=routes(data,range(1,10))
    assert [h["number"] for h in front]==list(range(1,10))
    m=dict(georeference={"origin_easting_m":405000,"origin_northing_m":3707000},
        extent_cm=[200000,200000])
    attach_routes(m,front,lambda *_:0.,nine="front")
    assert m["course_id"]=="augusta-front-nine"
    assert m["player_start"]["name"]=="Hole 1 Tee"
    with pytest.raises(ValueError):
        routes({"elements":[osm(n) for n in range(2,19)]},range(1,10))


def test_all_nine_botanical_assets_and_camera_groups_are_distinct():
    m=dict(surface_extent_cm=[420000,420000],extent_cm=[420000,420000])
    m["holes"]=[dict(number=n,name=f"Hole {n}",
                  centerline_cm=[[-15000,n*18000,0],[0,n*18000,0],[20000,n*18000,0]])
                for n in range(1,10)]
    rgb=np.tile(np.array(PALETTE["rough"],dtype=np.uint8),(450,450,1))
    plants,views=generate(m,rgb,lambda *_:0.,np.empty((0,2)))
    assert {p["role"] for p in plants}==set(FRONT_ROLES)
    assert {v["tag"] for v in views}=={n*10+i for n in DESIGNS for i in range(3)}
    assert len(views)==27
    for role in FRONT_ROLES:
        v,_,_,_,t=foliage(role)
        assert len(v)>0 and 0<len(t)<12000 and np.isfinite(v).all()
    assert [x["hole"] for x in json.loads(Path(REFERENCE).read_text())["holes"]]==list(range(1,10))


def test_planting_does_not_accept_playable_surfaces():
    m=dict(surface_extent_cm=[100000,100000],extent_cm=[100000,100000],
        holes=[dict(number=1,name="Tea Olive",centerline_cm=[[-16000,0,0],[10000,0,0]])])
    rgb=np.tile(np.array(PALETTE["fairway"],dtype=np.uint8),(64,64,1))
    with pytest.raises(ValueError,match="No safe planting margin"):
        generate(m,rgb,lambda *_:0.,np.empty((0,2)))
