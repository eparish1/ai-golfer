"""Regression coverage for the offline artwork, not the native rendering."""
import unittest

import numpy as np

from course_turf_polish import augusta_albedo, mowing
from surface_palette import PALETTE


class TurfPolishTests(unittest.TestCase):
    def setUp(self):
        self.layout = {"surface_extent_cm":[24000,20000],
                       "holes":[{"centerline_cm":[[-8500,0,0], [8500,0,0]]}]}

    def test_mowing_follows_route_with_no_far_field_pattern(self):
        result = mowing(self.layout, (200,240))
        self.assertTrue(np.all(result[:25] == 0))
        self.assertGreater(np.std(result[100,40:200]), .45)
        reversed_layout = {**self.layout, "holes":self.layout["holes"]*2}
        self.assertTrue(np.all(mowing(reversed_layout,(200,240)) == 0))

    def test_turf_only_at_original_size(self):
        colors = np.empty((200,240,3),dtype=np.uint8)
        colors[:,:] = PALETTE["rough"]
        colors[75:125,30:210] = PALETTE["fairway"]
        colors[85:110,181:210] = PALETTE["green"]
        colors[82:86,100:126] = PALETTE["bunker"]
        colors[135:160] = PALETTE["water"]
        detail = np.zeros_like(colors)
        detail[100:104,50:80,0] = 255
        detail[94:97,80:88,2] = 255
        result = augusta_albedo(self.layout, colors, detail)
        self.assertEqual(result.shape, colors.shape)
        self.assertTrue(np.array_equal(result[135:160],colors[135:160]))
        self.assertTrue(np.array_equal(result[82:86,100:126],colors[82:86,100:126]))
        self.assertTrue(np.array_equal(result[np.any(detail,axis=2)],colors[np.any(detail,axis=2)]))
        self.assertGreater(np.unique(result[115,40:170,1]).size,8)
        self.assertTrue(np.array_equal(result,augusta_albedo(self.layout, colors, detail)))


if __name__ == "__main__":
    unittest.main()
