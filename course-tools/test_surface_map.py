import json
from pathlib import Path
import tempfile
import unittest
import numpy as np
import rasterio
from rasterio.crs import CRS
from rasterio.warp import transform_geom
from surface_map import build, PALETTE


class SurfaceMapTests(unittest.TestCase):
    def test_alignment_and_priority(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            course, features, output = root/"course.json", root/"features.json", root/"surface.png"
            crs = CRS.from_epsg(26917)
            x, y = 400000, 3700000
            course.write_text(json.dumps({
                "schema_version": 1, "width": 10, "depth": 10, "spacing_m": 2,
                "georeference": {"crs_wkt": crs.to_wkt(),
                                  "origin_easting_m": x, "origin_northing_m": y},
            }))
            def polygon(surface, west, south, east, north):
                geom = {"type": "Polygon", "coordinates": [[
                    [west, south], [east, south], [east, north],
                    [west, north], [west, south]]]}
                return {"type": "Feature", "properties": {"surface": surface},
                        "geometry": transform_geom(crs, "EPSG:4326", geom)}
            features.write_text(json.dumps({"type": "FeatureCollection", "features": [
                polygon("green", x-5, y+5, x, y+10),
                polygon("fairway", x-10, y, x, y+10),
            ]}))
            counts = build(course, features, output, 1)
            self.assertEqual(counts["green"], 25)
            self.assertEqual(counts["fairway"], 75)
            self.assertEqual(counts["rough"], 300)
            with rasterio.open(output) as ds:
                rgb = ds.read().transpose(1,2,0)
            np.testing.assert_array_equal(rgb[2, 7], PALETTE["green"])
            np.testing.assert_array_equal(rgb[7, 2], PALETTE["fairway"])
            np.testing.assert_array_equal(rgb[15, 15], PALETTE["rough"])


if __name__ == "__main__":
    unittest.main()
