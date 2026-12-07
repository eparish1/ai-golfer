"""Tree clearance, deterministic spacing and mesh budget checks."""
import json
from pathlib import Path
import tempfile
import unittest

import numpy as np
from PIL import Image

from pebble_coastal_trees import build_meshes,build_placements


class PebbleTrees(unittest.TestCase):
    def test_meshes_respect_lightweight_budget_and_have_bark_and_leaf(self):
        with tempfile.TemporaryDirectory() as tmp:
            entries=build_meshes(Path(tmp))
            self.assertEqual(len(entries),3)
            self.assertTrue(all(1000<e["triangle_count"]<=3000 and e["pebble_cypress"] for e in entries))

    def test_locations_do_not_touch_playable_or_coastal_surfaces(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)
            n=601
            raw=np.full((n,n),32768,dtype="<u2")
            raw.tofile(p/"height.r16")
            rgb=np.zeros((n,n,3),dtype=np.uint8)
            rgb[:,0:140,2]=255
            rgb[230:420,320:,1]=255
            turf=np.zeros_like(rgb)
            turf[285:315,175:530,0]=255
            Image.fromarray(rgb).save(p/"mask_non_turf.png")
            Image.fromarray(turf).save(p/"mask_turf.png")
            Image.fromarray(np.zeros((n,n),dtype=np.uint8)).save(p/"layer_tee.png")
            manifest=p/"landscape.json"
            manifest.write_text(json.dumps(dict(course_id="pebble-front-nine",size=n,
               scale=[100,100,10],extent_cm=[60000,60000],surface_extent_cm=[60100,60100],
               heightmap_raw="height.r16",holes=[dict(number=i+1,
                    centerline_cm=[[-12500,0,0],[22000,0,0]]) for i in range(9)])))
            trees=build_placements(manifest)
            self.assertEqual(trees,build_placements(manifest))
            self.assertTrue(20<len(trees)<=500)
            for r in trees:
                x,y,z=r["location_cm"]
                row,col=int(y/100+300.5),int(x/100+300.5)
                self.assertGreater(col,146)
                self.assertFalse(np.any(turf[row-2:row+3,col-2:col+3]))
                self.assertEqual(z,-12)
