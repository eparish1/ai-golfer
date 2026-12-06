import hashlib
import json
from pathlib import Path
import struct
import tempfile
import unittest

import numpy as np

from build_augusta_pines import FORMS, build, tree


class AugustaPines(unittest.TestCase):
    def test_mature_shapes_and_winding(self):
        widths=[]
        for form in FORMS:
            v,n,c,uv,f=tree(form)
            self.assertLessEqual(len(f),3200)
            self.assertTrue(np.isfinite(v).all() and np.isfinite(n).all())
            self.assertTrue(np.allclose(np.linalg.norm(n,axis=1),1,atol=1e-5))
            self.assertTrue(np.all(c>=0) and np.all(c<=1))
            self.assertLessEqual(int(f.max()),len(v)-1)
            a,b,d=v[f[:,0]],v[f[:,1]],v[f[:,2]]
            agreement=(np.cross(b-a,d-a)*n[f].mean(axis=1)).sum(axis=1)
            self.assertTrue(np.all(agreement>0),form)
            bare=v[v[:,1] < np.max(v[:,1])*.57]
            self.assertLess(np.linalg.norm(bare[:,[0,2]],axis=1).max(),.60)
            self.assertGreater(v[:,1].max(),24)
            widths.append(np.ptp(v[:,[0,2]],axis=0).mean())
        self.assertTrue(widths[0] < widths[1] < widths[2])

    def test_deterministic_single_material_glbs(self):
        with tempfile.TemporaryDirectory() as temp:
            d=Path(temp)
            build(d)
            hashes=[]
            for form in FORMS:
                asset=json.loads((d/(form+".json")).read_text())["assets"][0]
                self.assertTrue(asset["generate_lods"])
                raw=(d/asset["file"]).read_bytes()
                self.assertEqual(hashlib.sha256(raw).hexdigest(),asset["sha256"])
                self.assertEqual(struct.unpack_from("<4sII",raw), (b"glTF",2,len(raw)))
                size,kind=struct.unpack_from("<I4s",raw,12)
                self.assertEqual(kind,b"JSON")
                glb=json.loads(raw[20:20+size])
                self.assertEqual(len(glb["materials"]),1)
                self.assertEqual(len(glb["meshes"][0]["primitives"]),1)
                self.assertNotIn("images",glb)
                hashes.append(asset["sha256"])
            self.assertEqual(len(set(hashes)),3)
            build(d)
            for form,expected in zip(FORMS,hashes):
                self.assertEqual(hashlib.sha256((d/f"pine_{form}.glb").read_bytes()).hexdigest(),expected)


if __name__=="__main__":
    unittest.main()
