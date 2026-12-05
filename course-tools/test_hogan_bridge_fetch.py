import unittest
from fetch_hogan_bridge import parse

def response(points):
    return {"elements":[{"type":"way","id":927385548,
        "tags":{"name":"Ben Hogan Bridge","man_made":"bridge"},
        "geometry":[{"lon":x,"lat":y} for x,y in points]}]}

class HoganBridgeFetchTests(unittest.TestCase):
    def test_open_way(self):
        ends=[(-82.02265,33.49470),(-82.02265,33.49485)]
        config=parse(response(ends))
        self.assertEqual(config["endpoints_lon_lat"],[list(p) for p in ends])

    def test_closed_bridge_footprint(self):
        try:
            import shapely
        except ImportError:
            self.skipTest("Optional Shapely required")
        ring=[(-82.02267,33.49470),(-82.02263,33.49470),
              (-82.02263,33.49485),(-82.02267,33.49485),
              (-82.02267,33.49470)]
        config=parse(response(ring))
        ends=sorted(config["endpoints_lon_lat"],key=lambda p:p[1])
        self.assertAlmostEqual(ends[0][0],-82.02265,places=7)
        self.assertAlmostEqual(ends[0][1],33.49470,places=7)
        self.assertAlmostEqual(ends[1][1],33.49485,places=7)
        self.assertIn("estimated centerline",config["source"])

    def test_no_named_bridge(self):
        with self.assertRaises(ValueError):
            parse({"elements":[]})

if __name__=="__main__":
    unittest.main()
