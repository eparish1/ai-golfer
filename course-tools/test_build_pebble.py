"""Offline Pebble routing and ocean geometry regression tests."""
import unittest
from shapely.geometry import Point, mapping
from rasterio.warp import transform
import numpy as np
from build_pebble import CRS, PARS, WAYS, ocean_polygon, routes
from export_smooth_water import build as water_bodies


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

    def test_cropped_ocean_plane_has_visible_mesh_and_correct_level(self):
        coords=[(-121.96,36.56),(-121.94,36.56)]
        elements=[{"type":"node","id":i,"lon":xy[0],"lat":xy[1]} for i,xy in enumerate(coords)]
        elements.append({"type":"way","id":101,"nodes":[0,1],"tags":{"natural":"coastline"}})
        sea=ocean_polygon({"elements":elements},(-121.959,36.558,-121.941,36.562))
        xe,yn=transform("EPSG:4326",CRS,[-121.95],[36.56])
        layout={"extent_cm":[20000.,16000.],"georeference":{
            "crs_wkt":CRS,"origin_easting_m":xe[0],"origin_northing_m":yn[0]}}
        features={"type":"FeatureCollection","features":[{"type":"Feature",
            "properties":{"surface":"water"},"geometry":mapping(sea)}]}
        def ocean_floor(x,y):
            return np.zeros_like(x,dtype=float)-725.
        body=water_bodies(layout,features,ocean_floor,levels={"polygon_000":-225.})[0]
        self.assertGreater(body["area_m2"],12000.)
        self.assertLess(body["area_m2"],19000.)
        self.assertGreater(len(body["triangles"]),0)
        self.assertEqual(body["level_cm"],-225.)
        self.assertEqual(body["visible_center_fraction"],1.)
        self.assertTrue(all(v[2]==-225. for v in body["vertices_cm"]))

if __name__=="__main__":
    unittest.main()
