import tempfile
import unittest
from pathlib import Path
import numpy as np
from build_polygon_trees import tree,build
from setup_hole12 import valid_manifest

class PolygonTreeTests(unittest.TestCase):
    def test_geometry(self):
        for role in ("pine","broadleaf"):
            v,n,c,uv,i=tree(role)
            self.assertLess(len(i),10000)
            self.assertTrue(np.isfinite(v).all())
            self.assertTrue(np.allclose(np.linalg.norm(n,axis=1),1,atol=1e-5))
            self.assertEqual(float(v[:,1].min()),0.)
            self.assertGreater(float(v[:,1].max()),.99)
            self.assertLess(float(v[:,1].max()),1.3)
            self.assertTrue(((c>=0)&(c<=1)).all())
            self.assertLess(i.max(),len(v))
            cross=np.cross(v[i[:,1]]-v[i[:,0]],v[i[:,2]]-v[i[:,0]])
            self.assertTrue((np.sum(cross*n[i[:,0]],axis=1)>0).all())
            self.assertTrue(np.array_equal(v,tree(role)[0]))
    def test_assets(self):
        with tempfile.TemporaryDirectory() as tmp:
            build(Path(tmp))
            self.assertTrue(valid_manifest(Path(tmp)/"assets.json",{"pine","broadleaf","rough","fairway"}))
