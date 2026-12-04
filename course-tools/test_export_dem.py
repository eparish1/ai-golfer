import tempfile
import unittest
from pathlib import Path
import numpy as np
import rasterio
from rasterio.transform import from_origin
from export_dem import export


class ExportTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.dem = self.root / "fixture.tif"
        self.output = self.root / "course.json"

    def write_dem(self, data, crs="EPSG:26917"):
        with rasterio.open(self.dem, "w", driver="GTiff", width=data.shape[1],
                           height=data.shape[0], count=1, dtype="float32",
                           crs=crs, transform=from_origin(400000, 3700000, 2, 2),
                           nodata=-9999) as ds:
            ds.write(data.astype("float32"), 1)

    def test_orientation_and_pixel_centers(self):
        z, x = np.indices((9, 9))
        self.write_dem(100 + 0.2*x - 0.1*z)
        p = export([self.dem], self.output, name="CI fixture", vertical_datum="synthetic", spacing=2)
        self.assertEqual((p["width"], p["depth"]), (9, 9))
        self.assertAlmostEqual(p["heights_m"][3*9+5], 0.3, places=3)
        self.assertEqual(p["georeference"]["origin_easting_m"], 400009)
        self.assertEqual(p["georeference"]["origin_northing_m"], 3699991)
        self.assertTrue(self.output.exists())

    def test_nodata_rejected(self):
        data = np.ones((9, 9))
        data[4, 4] = -9999
        self.write_dem(data)
        with self.assertRaisesRegex(ValueError, "nodata"):
            export([self.dem], self.output, name="bad", vertical_datum="synthetic", spacing=2)

    def test_geographic_crs_rejected(self):
        self.write_dem(np.ones((9, 9)), crs="EPSG:4326")
        with self.assertRaisesRegex(ValueError, "projected"):
            export([self.dem], self.output, name="bad", vertical_datum="synthetic", spacing=2)


if __name__ == "__main__":
    unittest.main()
