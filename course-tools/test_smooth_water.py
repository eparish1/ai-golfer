import unittest
import numpy as np
try:
    from shapely.geometry import Polygon
    from export_smooth_water import triangulate,terrain_sampler
    import shapely
    SUPPORTED=hasattr(shapely,"constrained_delaunay_triangles")
except ImportError:
    SUPPORTED=False

@unittest.skipUnless(SUPPORTED,"Optional Shapely >= 2.1 required")
class SmoothWaterTests(unittest.TestCase):
    def test_concave_shore_and_island(self):
        poly=Polygon([(0,0),(900,0),(900,900),(600,900),(600,600),(0,600)],
                     holes=[[(100,100),(200,100),(200,200),(100,200)]])
        verts,idx=triangulate(poly,123.)
        v=np.array(verts)
        area=0.
        for i in range(0,len(idx),3):
            a,b,c=v[idx[i:i+3]]
            cross=(b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])
            self.assertLess(cross,0)
            area-=cross/2
            self.assertTrue(poly.covers(Polygon([a[:2],b[:2],c[:2]])))
        self.assertAlmostEqual(area,poly.area)
        self.assertTrue(np.all(v[:,2]==123.))
    def test_existing_quantized_terrain(self):
        m={"size":2,"scale":[100.,200.,128.],"extent_cm":[100.,200.]}
        payload=np.array([[32768,32778],[32788,32798]],dtype="<u2").tobytes()
        sample=terrain_sampler(m,payload)
        self.assertAlmostEqual(float(sample(0,0)),15.)
        np.testing.assert_allclose(sample([-50,50],[-100,100]),[0,30])

if __name__=="__main__":
    unittest.main()
