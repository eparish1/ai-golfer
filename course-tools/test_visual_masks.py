"""Synthetic test of vector boundaries and packed mask output."""
import json
from pathlib import Path
import tempfile
import unittest
import numpy as np
import rasterio
from rasterio.crs import CRS
from shapely.geometry import box, mapping
from build_visual_masks import BAND, dimensions, encode_distance, export

class VisualMasksTest(unittest.TestCase):
    def test_encoding_and_budget(self):
        self.assertEqual(encode_distance(np.array([BAND,BAND,0.]),np.array([True,False,True])).tolist(),[255,0,128])
        w,h=dimensions(2000,1500)
        self.assertLessEqual(w*h,32*1024*1024)
        self.assertEqual(w&(w-1),0)
        self.assertEqual(h&(h-1),0)
    def test_export(self):
        # EPSG:4326 is used solely for this synthetic coordinate fixture.
        # Coordinates are treated as linear test units; production uses the
        # projected CRS from the georeferenced course.
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            m=root/"landscape.json"
            f=root/"features.geojson"
            m.write_text(json.dumps({"surface_extent_cm":[8000,8000],
                "georeference":{"origin_easting_m":0,"origin_northing_m":0,"crs_wkt":CRS.from_epsg(4326).to_wkt()}}))
            roles={"woodland":(-35,-35,-20,-20),"fairway":(-10,-10,10,10),
                   "bunker":(-4,-4,4,4),"green":(15,15,25,25),"water":(25,-30,35,-20)}
            f.write_text(json.dumps({"type":"FeatureCollection","features":[
                {"type":"Feature","properties":{"surface":k},"geometry":mapping(box(*v))}
                for k,v in roles.items()]}))
            export(m,f)
            with rasterio.open(root/"visual_v1/non_turf.png") as ds:
                a=ds.read()
            with rasterio.open(root/"visual_v1/turf.png") as ds:
                b=ds.read()
            n=a.shape[1]//2
            self.assertEqual(a[0,n,n],255)
            self.assertEqual(b[0,n,n],0)
            self.assertTrue(np.any((a[0]>0)&(a[0]<255)))
            self.assertTrue(np.all(b[2]==0))
            before=(root/"visual_v1/manifest.json").read_bytes()
            export(m,f)
            self.assertEqual(before,(root/"visual_v1/manifest.json").read_bytes())

if __name__=="__main__":
    unittest.main()
