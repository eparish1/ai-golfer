"""Offline regressions for Augusta route selection and shared UE coordinates."""
import copy
import math
import unittest

import numpy as np

from build_back_nine import HOLES, attach_routes, bounds_for, routes


def fixture():
    # Nine synthetic routes inside the expected envelope, with a non-Augusta
    # way carrying the same ref. OSM coordinates here are not production data.
    elements = []
    for n in HOLES:
        lat = 33.495+(n-10)*.0001
        a = {"type":"node","id":n*10,"lon":-82.021,"lat":lat}
        b = {"type":"node","id":n*10+1,"lon":-82.019,"lat":lat}
        w = {"type":"way","id":n,"tags":{"golf":"hole","ref":str(n),"par":"4",
             "golf:course:name":"Augusta National"},"nodes":[a["id"],b["id"]]}
        elements.extend((a,b,w))
    conflict = copy.deepcopy(elements[2])
    conflict["id"] = 99
    conflict["tags"]["golf:course:name"] = "Neighbor course"
    return {"elements":[conflict,*reversed(elements)]}


class BackNine(unittest.TestCase):
    def test_routes_select_only_augusta_and_sort_by_hole_number(self):
        data = fixture()
        r = routes(data)
        self.assertEqual(tuple(h["number"] for h in r), HOLES)
        self.assertEqual(r[0]["osm_way"], 10)
        self.assertTrue(all(h["mapped_centerline_length_m"] > 150 for h in r))
        w,s,e,n = bounds_for(r,1.)
        for line in r:
            for x,y in line["projected"]:
                self.assertGreaterEqual(min(x-w,e-x,y-s,n-y), 119.99)

    def test_missing_duplicate_and_partial_ways_are_rejected(self):
        data = fixture()
        original = next(e for e in data["elements"] if e["type"]=="way" and e["id"]==10)
        for change, match in (
            ([e for e in data["elements"] if e is not original], "Missing Augusta"),
            (data["elements"]+[original], "Duplicate Augusta"),
            ([e for e in data["elements"] if not (e["type"]=="node" and e["id"]==100)], "Incomplete geometry"),
        ):
            with self.subTest(match=match), self.assertRaisesRegex(ValueError, match):
                routes({"elements":change})

    def test_shared_coordinates_correct_yaw_and_one_camera_per_hole(self):
        r = routes(fixture())
        w,s,e,n = bounds_for(r,1.)
        m = {"georeference":{"origin_easting_m":(w+e)/2,"origin_northing_m":(s+n)/2},
             "extent_cm":[(e-w-1)*100,(n-s-1)*100]}
        actual = attach_routes(m,r,lambda x,y: x/100+y/50)
        self.assertEqual(len(m["reference_cameras"]), 9)
        self.assertEqual(m["player_start"]["name"], "Hole 10 Tee")
        tee,next_point = actual[0]["centerline_cm"][:2]
        self.assertGreater(next_point[0], tee[0])
        self.assertAlmostEqual(m["player_start"]["location_cm"][2], tee[2]+110)
        self.assertAlmostEqual(m["player_start"]["yaw_deg"],
                               math.degrees(math.atan2(next_point[1]-tee[1],next_point[0]-tee[0])))
        self.assertTrue(np.isfinite(actual[-1]["green_cm"]).all())

    def test_route_outside_landscape_is_not_silently_clipped(self):
        m = {"georeference":{"origin_easting_m":0,"origin_northing_m":0},"extent_cm":[1000,1000]}
        with self.assertRaisesRegex(ValueError, "outside importable terrain"):
            attach_routes(m,routes(fixture()),lambda x,y: 0)


if __name__ == "__main__":
    unittest.main()
