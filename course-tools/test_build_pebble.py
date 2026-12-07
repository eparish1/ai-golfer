"""Offline Pebble routing and ocean geometry regression tests."""
import unittest
from shapely.geometry import Point
from build_pebble import PARS, WAYS, ocean_polygon, routes


class CourseGeometryTests(unittest.TestCase):
    def fixture(self):
        out=[]
        for i,(way,par) in enumerate(zip(WAYS,PARS),1):
            out += [{"type":"node","id":2*i,"lat":36.56,"lon":-121.951+i*.0002},
                    {"type":"node","id":2*i+1,"lat":36.561,"lon":-121.950+i*.0002},
                    {"type":"way","id":way,"nodes":[2*i,2*i+1],
                     "tags":{"golf":"hole","ref":str(i),"par":str(par)}}]
        out.append({"type":"way","id":1065983047,"nodes":[2,3],
                    "tags":{"golf":"hole","ref":"7","par":"3"}})
        return {"elements":out}

    def test_routes_exclude_the_hay_and_preserve_scorecard(self):
        records=routes(self.fixture())
        self.assertEqual([r["osm_way"] for r in records],list(WAYS))
        self.assertEqual([r["number"] for r in records],list(range(1,19)))
        self.assertEqual(sum(r["par"] for r in records),72)
        self.assertEqual(records[6]["par"],3)
        self.assertEqual(records[17]["par"],5)

    def test_reject_missing_links_route_instead_of_using_neighbor(self):
        d=self.fixture()
        d["elements"]=[e for e in d["elements"] if e["id"]!=WAYS[6]]
        with self.assertRaisesRegex(ValueError,"No. 7"):
            routes(d)

    def test_directed_coastline_keeps_the_ocean_south(self):
        coords=[(-1,2),(3,2),(1,.5),(2,.5),(2,1.5),(1,1.5)]
        elements=[{"type":"node","id":i,"lon":pt[0],"lat":pt[1]} for i,pt in enumerate(coords)]
        elements.extend([{"type":"way","id":99,"nodes":[0,1],"tags":{"natural":"coastline"}},
                         {"type":"way","id":100,"nodes":[2,3,4,5,2],"tags":{"natural":"coastline"}}])
        ocean=ocean_polygon({"elements":elements},(0,0,3,3))
        self.assertTrue(ocean.contains(Point(.5,.5)))
        self.assertFalse(ocean.contains(Point(.5,2.5)))
        self.assertFalse(ocean.contains(Point(1.5,1.0)))  # island


if __name__=="__main__":
    unittest.main()
