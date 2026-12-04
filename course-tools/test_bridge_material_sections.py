import unittest
import numpy as np
from bridge_geometry import bridge_mesh
from fetch_hogan_bridge import normalize_full_way,parse,WAY_ID

class BridgeTests(unittest.TestCase):
    def test_material_split_and_winding(self):
        b=bridge_mesh(1500,230,55,220,230,0)
        v=np.asarray(b["vertices_cm"])
        n=np.asarray(b["normals"])
        t=np.asarray(b["triangles"]).reshape(-1,3)
        split=b["stone_index_count"]//3
        self.assertGreater(split,0)
        self.assertLess(split,len(t))
        self.assertTrue(np.all(n[t[split:],2]>0))
        self.assertEqual(b["deck_triangle_count"],3*(len(t)-split))
        cross=np.cross(v[t[:,1]]-v[t[:,0]],v[t[:,2]]-v[t[:,0]])
        self.assertTrue(np.all(np.sum(cross*n[t[:,0]],axis=1)<0))
    def test_known_way_decoding(self):
        raw={"elements":[{"type":"node","id":1,"lon":-82.02,"lat":33.495},
             {"type":"node","id":2,"lon":-82.0201,"lat":33.4951},
             {"type":"way","id":WAY_ID,"nodes":[1,2],"tags":{"name":"Ben Hogan Bridge","bridge":"yes"}}]}
        cfg=parse(normalize_full_way(raw))
        self.assertEqual(cfg["endpoints_lon_lat"],[[-82.02,33.495],[-82.0201,33.4951]])
        raw["elements"][-1]["nodes"]=[1,2,1]
        with self.assertRaises(ValueError):
            parse(normalize_full_way(raw))

if __name__=="__main__":
    unittest.main()
