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


if __name__ == "__main__":
    unittest.main()
