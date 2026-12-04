import tempfile
import unittest
from pathlib import Path
import numpy as np
from build_azalea_meshes import COLORS,shrub,build
from setup_hole12 import valid_manifest

class AzaleaTests(unittest.TestCase):
    def test_mesh(self):
        for role in COLORS:
            v,n,c,uv,i=shrub(role)
            self.assertTrue(np.isfinite(v).all())
            self.assertTrue(np.isfinite(n).all())
            self.assertTrue(np.allclose(np.linalg.norm(n,axis=1),1,atol=1e-5))
            self.assertTrue(((c>=0)&(c<=1)).all())
            self.assertGreater(len(i),5000)
            self.assertLessEqual(len(i),12000)
            self.assertLess(i.max(),len(v))
            self.assertLess(float(v[:,1].min()),.03)
            self.assertGreater(float(v[:,1].max()),.8)
            self.assertLess(float(v[:,1].max()),1.2)
            self.assertTrue(np.array_equal(v,shrub(role)[0]))
            cross=np.cross(v[i[:,1]]-v[i[:,0]],v[i[:,2]]-v[i[:,0]])
            self.assertTrue((np.sum(cross*n[i[:,0]],axis=1)>0).all())
            self.assertGreater(np.count_nonzero(c[:,0]>.35),1000)
    def test_manifest(self):
        with tempfile.TemporaryDirectory() as d:
            out=Path(d)
            build(out)
            self.assertTrue(valid_manifest(out/"assets.json",set(COLORS)|{"rough","fairway","fringe"}))

if __name__=="__main__":
    unittest.main()
