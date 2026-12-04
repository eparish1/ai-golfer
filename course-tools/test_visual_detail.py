import unittest
from datetime import datetime
import numpy as np
from surface_map import PALETTE
from shoreline_detail import detail_masks, distance_band
from solar_lighting import solar_position


class VisualDetailTests(unittest.TestCase):
    def test_shoreline_falloff(self):
        rgb=np.zeros((20,20,3),dtype=np.uint8)
        rgb[:]=PALETTE["rough"]
        rgb[:,3:6]=PALETTE["water"]
        rgb[8:12,10:14]=PALETTE["green"]
        rgb[2:5,15:18]=PALETTE["bunker"]
        wet,collar,lip=detail_masks(rgb,(20,20))
        self.assertEqual(wet[0,5],0)
        self.assertGreater(wet[0,6],wet[0,7])
        self.assertGreater(wet[0,7],0)
        self.assertEqual(wet[0,8],0)
        self.assertEqual(collar[9,11],0)
        self.assertGreater(collar[9,14],0)
        self.assertEqual(lip[3,16],0)
        self.assertGreater(lip[3,18],0)
        self.assertFalse(detail_masks(np.tile(PALETTE["rough"],(5,5,1)),(5,5)).any())

    def test_anisotropic_distance(self):
        seed=np.zeros((5,5),dtype=bool)
        seed[2,2]=True
        d=distance_band(seed,2,1,4)
        self.assertEqual(d[2,3],2)
        self.assertEqual(d[3,2],1)
        self.assertAlmostEqual(d[3,3],np.sqrt(5))

    def test_april_solar_direction(self):
        morning=solar_position(33.495,-82.02,datetime.fromisoformat("2026-04-10T09:00:00-04:00"))
        noon=solar_position(33.495,-82.02,datetime.fromisoformat("2026-04-10T13:30:00-04:00"))
        afternoon=solar_position(33.495,-82.02,datetime.fromisoformat("2026-04-10T16:00:00-04:00"))
        self.assertTrue(0<morning["azimuth_deg"]<180)
        self.assertTrue(180<afternoon["azimuth_deg"]<360)
        self.assertGreater(noon["altitude_deg"],morning["altitude_deg"])
        self.assertGreater(noon["altitude_deg"],afternoon["altitude_deg"])
        self.assertAlmostEqual(noon["light_pitch_deg"],-noon["altitude_deg"])
        with self.assertRaises(ValueError):
            solar_position(33.495,-82.02,datetime(2026,4,10,12))


if __name__=="__main__":
    unittest.main()
