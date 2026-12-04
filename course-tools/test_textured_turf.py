import tempfile
import unittest
from pathlib import Path
import numpy as np
from build_textured_turf import SPECS,geometry,blade_texture,build
from setup_hole12 import valid_manifest

class TexturedTurfTests(unittest.TestCase):
    def test_geometry(self):
        for role,(count,height,radius,width) in SPECS.items():
            v,n,c,uv,i=geometry(role)
            self.assertEqual(len(i),5*count)
            self.assertLessEqual(len(i),256)
            self.assertTrue(np.isfinite(v).all())
            self.assertTrue(np.allclose(np.linalg.norm(n,axis=1),1,atol=1e-5))
            self.assertTrue(np.array_equal(v,geometry(role)[0]))
            self.assertTrue((v[:,1]>=0).all())
            self.assertTrue(np.allclose(c[::7,3],0))
            self.assertTrue(np.allclose(c[6::7,3],1))
            roots=(v[::7]+v[1::7])/2
            self.assertTrue(np.all(np.linalg.norm(roots[:,[0,2]],axis=1)<=radius+1e-6))
            self.assertTrue(np.max(v[:,1])<=height*1.35+1e-6)
    def test_texture_and_manifest(self):
        image=blade_texture()
        self.assertEqual(image.shape,(3,256,64))
        self.assertGreater(int(image.max())-int(image.min()),20)
        self.assertTrue(np.array_equal(image,blade_texture()))
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)
            build(out)
            self.assertTrue(valid_manifest(out/"assets.json",set(SPECS)))
            (out/"blade_veins_v1.png").write_bytes(b"corrupt")
            self.assertFalse(valid_manifest(out/"assets.json",set(SPECS)))

if __name__=="__main__":
    unittest.main()
