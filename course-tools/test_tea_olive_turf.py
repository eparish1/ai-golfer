"""Bake independently of Unreal and check the authored area and copy guards."""
import json
from pathlib import Path
import tempfile
import unittest

import numpy as np
from PIL import Image

from build_tea_olive_turf import bake, digest, project_route


class TeaOliveTurf(unittest.TestCase):
    def test_route_projection_at_right_angle(self):
        x,y=np.meshgrid(np.array([10.,28.]),np.array([2.,12.]))
        d,s,_=project_route(x,y,np.array([[0,0],[25,0],[25,30]]))
        self.assertAlmostEqual(float(d[0,0]),2)
        self.assertAlmostEqual(float(s[0,0]),10)
        self.assertAlmostEqual(float(d[1,1]),3)
        self.assertAlmostEqual(float(s[1,1]),37)

    def test_prototype_preserves_hazards_and_other_holes(self):
        with tempfile.TemporaryDirectory() as raw:
            d=Path(raw)
            width=400
            original=np.broadcast_to(np.array([100,125,82],dtype=np.uint8),(width,width,3)).copy()
            t=np.zeros_like(original)
            n=np.zeros_like(original)
            t[187:215,45:307,0]=255
            t[180:214,306:329,1]=255
            t[285:314,45:318,0]=255
            n[190:200,120:138,0]=255
            paths=[[[p,100*y,0] for p in (-15000,0,12500)] for y in (0,100,-180,165,-150,-110,130,155,-125)]
            m=d/"landscape.json"
            m.write_text(json.dumps(dict(course_id="augusta-front-nine",surface_extent_cm=[40000,40000],
              surface_texture="surface.png",holes=[{"number":i+1,"centerline_cm":p} for i,p in enumerate(paths)])))
            for fname,array in (("surface.png",original),("mask_turf.png",t),("mask_non_turf.png",n),
                                ("mask_detail.png",np.zeros_like(t))):
                Image.fromarray(array).save(d/fname)
            src_hash=digest(d/"surface.png")
            out,c=bake(m,d/"preview")
            self.assertEqual(digest(d/"surface.png"),src_hash)
            self.assertTrue(np.array_equal(out[n[:,:,0]>0],original[n[:,:,0]>0]))
            self.assertFalse(c[285:314,45:318].any())
            self.assertTrue(c[182:210,307:324].any())
            self.assertGreater(out[205,70:120,1].std(),4.)
            self.assertTrue(np.array_equal(bake(m,d/"again")[0],out))
