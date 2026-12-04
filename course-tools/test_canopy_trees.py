import json
import struct
import tempfile
from pathlib import Path
import unittest
import numpy as np
from build_canopy_trees import build_tree,write_glb

class CanopyTests(unittest.TestCase):
    def test_wood_and_dense_canopy(self):
        for role in ("pine","broadleaf"):
            wood,leaves=build_tree(role,71)
            total=(len(wood.i)+len(leaves.i))//3
            self.assertLessEqual(total,30000)
            self.assertGreater(len(leaves.i)//3,3000)
            for m in (wood,leaves):
                v=np.asarray(m.v)
                n=np.asarray(m.n)
                self.assertTrue(np.isfinite(v).all())
                np.testing.assert_allclose(np.linalg.norm(n,axis=1),1.,atol=1e-6)
                self.assertEqual(len(m.v),len(m.uv))
                self.assertGreaterEqual(min(m.i),0)
                self.assertLess(max(m.i),len(m.v))
                tris=v[np.asarray(m.i).reshape(-1,3)]
                area=np.linalg.norm(np.cross(tris[:,1]-tris[:,0],tris[:,2]-tris[:,0]),axis=1)
                self.assertGreater(float(area.min()),0)
            self.assertGreater(np.ptp(np.asarray(leaves.v)[:,0]),3.)
            self.assertGreater(np.ptp(np.asarray(leaves.v)[:,2]),3.)
    def test_glb_separate_canopy_and_bark_materials(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"tree.glb"
            meshes=build_tree("pine",71)
            write_glb(p,meshes,b"fake-jpeg",b"fake-png")
            raw=p.read_bytes()
            magic,version,size=struct.unpack_from("<4sII",raw)
            self.assertEqual((magic,version,size),(b"glTF",2,len(raw)))
            length,kind=struct.unpack_from("<I4s",raw,12)
            self.assertEqual(kind,b"JSON")
            doc=json.loads(raw[20:20+length])
            self.assertEqual(len(doc["meshes"]),1)
            self.assertEqual(len(doc["meshes"][0]["primitives"]),2)
            self.assertEqual(doc["materials"][1]["alphaMode"],"MASK")
            self.assertTrue(doc["materials"][1]["doubleSided"])
            self.assertEqual(len(doc["images"]),2)

if __name__=="__main__":
    unittest.main()
