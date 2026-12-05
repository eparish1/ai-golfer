import unittest
import numpy as np
from surface_map import PALETTE
from hole12_landscape_design import bunker_relief, planting, tree_role


class ArtDirectionTests(unittest.TestCase):
    def test_bunker_relief_is_bounded_and_local(self):
        rgb=np.zeros((21,21,3),dtype=np.uint8)
        rgb[:]=PALETTE["rough"]
        rgb[4:17,4:17]=PALETTE["bunker"]
        relief=bunker_relief(rgb,rgb,.5,.5,.4)
        sand=np.all(rgb==PALETTE["bunker"],axis=2)
        self.assertEqual(float(relief[~sand].min()),0)
        self.assertGreaterEqual(float(relief.min()),-.4)
        self.assertLess(relief[10,10],relief[4,4])
        self.assertFalse(bunker_relief(rgb,rgb,.5,.5).any())
        with self.assertRaises(ValueError):
            bunker_relief(rgb,rgb,.5,.5,1.0)

    def test_planting_respects_playing_surfaces(self):
        rgb=np.zeros((200,200,3),dtype=np.uint8)
        rgb[:]=PALETTE["woodland"]
        rgb[90:110,90:110]=PALETTE["green"]
        rgb[117:130,80:120]=PALETTE["bunker"]
        view={"x":0,"z":-70,"target_x":0,"target_z":0}
        args=(rgb,(200,200),view,lambda x,y:2.5)
        plants=planting(*args)
        self.assertEqual(plants,planting(*args))
        self.assertGreater(len(plants),0)
        self.assertGreater(len({plant["bed"] for plant in plants}),3)
        self.assertLess(len(plants),125)
        for plant in plants:
            x,y,z=plant["location_cm"]
            self.assertGreater(y,0)
            self.assertEqual(z,250)
            r=.91*plant["height_cm"]+30
            for dy in (-r,0,r):
                for dx in (-r,0,r):
                    col,row=int((x+dx)/100+100),int((y+dy)/100+100)
                    self.assertEqual(tuple(rgb[row,col]),PALETTE["woodland"])
        self.assertEqual(tree_role(12.3,45.6,"osm_tree"),tree_role(12.3,45.6,"osm_tree"))


if __name__=="__main__":
    unittest.main()
