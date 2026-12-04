import unittest
from build_osm_scenery import extract, normalize_map


class OSMTests(unittest.TestCase):
    def test_map_api_way_conversion(self):
        nodes = [{"type": "node", "id": i, "lon": lon, "lat": lat}
                 for i, (lon, lat) in enumerate([(0, 0), (1, 0), (1, 1)])]
        nodes[1]["tags"] = {"natural": "tree"}
        source = {"elements": nodes + [
            {"type": "way", "id": 42, "nodes": [0, 1, 2, 0],
             "tags": {"golf": "green"}},
            {"type": "way", "id": 43, "nodes": [0, 1, 99, 0],
             "tags": {"golf": "bunker"}},
            {"type": "relation", "id": 44, "tags": {"natural": "wood"}},
        ]}
        features, trees, skipped = extract(normalize_map(source)["elements"])
        self.assertEqual(len(features["features"]), 1)
        self.assertEqual(features["features"][0]["properties"]["surface"], "green")
        self.assertEqual(features["features"][0]["geometry"]["coordinates"][0],
                         [[0, 0], [1, 0], [1, 1], [0, 0]])
        self.assertEqual(trees, [(1, 0)])
        self.assertEqual(skipped, {"open_ways": 1, "relations": 1})

    def test_multipolygon_reversed_members_and_hole(self):
        def member(ref,role,points):
            return {"type":"way","ref":ref,"role":role,
                    "geometry":[{"lon":x,"lat":y} for x,y in points]}
        relation={"type":"relation","id":10,"tags":{"type":"multipolygon","golf":"fairway"},
                  "members":[member(1,"outer",[(0,0),(4,0),(4,4)]),
                             member(2,"outer",[(0,0),(0,4),(4,4)]),
                             member(3,"inner",[(1,1),(2,1),(2,2),(1,2),(1,1)])]}
        features,_,skipped=extract([relation])
        self.assertEqual(skipped,{})
        polygons=features["features"][0]["geometry"]["coordinates"]
        self.assertEqual(len(polygons),1)
        self.assertEqual(len(polygons[0]),2)
        self.assertEqual(polygons[0][0][0],polygons[0][0][-1])
        self.assertEqual(len(polygons[0][0]),5)
        relation["members"].pop(1)
        features,_,skipped=extract([relation])
        self.assertEqual(features["features"],[])
        self.assertEqual(skipped,{"relations":1})


if __name__ == "__main__":
    unittest.main()
