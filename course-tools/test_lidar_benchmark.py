import tempfile
from pathlib import Path
import unittest
from acquire_lidar_hole12 import project,groups,target
from build_benchmark_turf import build

class LidarBenchmarkTests(unittest.TestCase):
    def test_project_grouping(self):
        base="https://prd-tnm.s3.amazonaws.com/StagedProducts/Elevation/1m/Projects/"
        a={"download_url":base+"GA_A/TIFF/a.tif","publication_date":"2025-01-01"}
        b={"download_url":base+"GA_A/TIFF/b.tif","publication_date":"2025-01-01"}
        c={"download_url":base+"GA_B/TIFF/c.tif","publication_date":"2024-01-01"}
        bad={"download_url":"https://example.org/Elevation/1m/Projects/GA_C/c.tif"}
        self.assertEqual(groups([c,a,b,bad]),[("GA_A",[a,b]),("GA_B",[c])])
        self.assertIsNone(project(bad["download_url"]))
        self.assertIsNone(project(base.replace("/1m/","/13/")+"GA_A/TIFF/a.tif"))
    def test_fixed_crop(self):
        hole={"geometry":[{"lon":-82.02,"lat":33.49},{"lon":-82.02,"lat":33.4913}]}
        bounds,_,_=target(hole)
        self.assertEqual(bounds[2]-bounds[0],700)
        self.assertEqual(bounds[3]-bounds[1],700)
    def test_runtime_turf_budget(self):
        with tempfile.TemporaryDirectory() as d:
            entries=build(Path(d))
            self.assertEqual({e["role"]:e["triangle_count"] for e in entries},{"rough":80,"fairway":100})
            self.assertTrue(all(e["asset_revision"]=="turf_v2" for e in entries))

if __name__=="__main__":
    unittest.main()
