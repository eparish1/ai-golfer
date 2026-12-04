import unittest
import numpy as np
from water_geometry import build_water


class WaterTests(unittest.TestCase):
    def test_disconnected_bodies_and_hole(self):
        mask=np.zeros((6,6),dtype=bool)
        mask[:3,:3]=True
        mask[1,1]=False
        mask[4:,4:]=True
        result=build_water(mask,(600,600),(600,600),lambda x,y: 100+x/100,
                           overrides={"0_0":200})
        a,b=result["bodies"]
        self.assertEqual(a["id"],"0_0")
        self.assertEqual(a["area_m2"],8)
        self.assertEqual(a["level_cm"],200)
        self.assertEqual(a["visible_center_fraction"],1)
        self.assertEqual(len(a["triangles"]),48)
        self.assertEqual(b["area_m2"],4)
        for body in (a,b):
            vertices=np.array(body["vertices_cm"])
            self.assertTrue(np.all(vertices[:,2]==body["level_cm"]))
            self.assertTrue(np.all(np.abs(vertices[:,:2])<=300))
            for i in range(0,len(body["triangles"]),3):
                p,q,r=vertices[body["triangles"][i:i+3]]
                self.assertLess(np.cross(q-p,r-p)[2],0)

    def test_clip_to_vertex_domain(self):
        result=build_water(np.ones((2,2)),(200,200),(100,100),lambda x,y: 0)
        self.assertEqual(result["bodies"][0]["area_m2"],1)
        self.assertEqual(result["bodies"][0]["visible_center_fraction"],1)
        self.assertEqual(result["bodies"][0]["level_cm"],12)


if __name__=="__main__":
    unittest.main()
