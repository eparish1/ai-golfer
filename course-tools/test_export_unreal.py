import json
from pathlib import Path
import tempfile
import unittest
import numpy as np
import rasterio
from export_unreal import build, png_gray
from surface_map import PALETTE


class UnrealExportTests(unittest.TestCase):
    def test_height_and_layers(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            # Asymmetric plane: east rises 1 m per sample, south rises 2 m.
            grid=np.array([[-3,-2,-1],[-1,0,1],[1,2,3]])
            course=root/"course.json"
            course.write_text(json.dumps({"schema_version":1,"width":3,"depth":3,
                "spacing_m":5,"heights_m":grid.ravel().tolist(),"georeference":{}}))
            view=root/"viewpoint.json"
            view.write_text(json.dumps({"x":0,"z":0,"target_x":5,"target_z":0}))
            image=np.broadcast_to(np.array(PALETTE["rough"],dtype=np.uint8),(6,6,3)).copy()
            image[:3,:3]=PALETTE["green"]
            surface=root/"surface.png"
            with rasterio.open(surface,"w",driver="PNG",width=6,height=6,count=3,dtype="uint8") as ds:
                ds.write(image.transpose(2,0,1))
            out=root/"ue"
            result=build(course,out,253,surface=surface,viewpoint=view)
            self.assertEqual(result["extent_cm"],[1000,1000])
            self.assertEqual(result["player_start"]["yaw_deg"],0)
            self.assertEqual(result["player_start"]["location_cm"],[0,0,110])
            with rasterio.open(out/"height.png") as ds:
                self.assertEqual(ds.dtypes[0],"uint16")
                h=(ds.read(1).astype(float)-32768)*result["scale"][2]/128/100
            self.assertAlmostEqual(h[0,0],-3,places=2)
            self.assertAlmostEqual(h[-1,-1],3,places=2)
            self.assertEqual(h[126,126],0)
            raw=np.fromfile(out/"height.r16",dtype="<u2").reshape(253,253)
            np.testing.assert_allclose((raw.astype(float)-32768)*result["scale"][2]/128/100,h)
            self.assertEqual(result["surface_extent_cm"],[1500,1500])
            self.assertEqual((out/"surface.png").read_bytes(),surface.read_bytes())
            with rasterio.open(out/"mask_turf.png") as ds:
                masks=ds.read()
            self.assertEqual(masks.shape,(3,6,6))
            self.assertEqual(result["material_masks"]["mask_turf.png"],["fairway","green","path"])
            self.assertEqual(masks[1,0,0],255)
            self.assertEqual(masks[1,-1,-1],0)
            self.assertEqual(int(masks[0].sum()+masks[2].sum()),0)
            with rasterio.open(out/"mask_non_turf.png") as ds:
                self.assertEqual(int(ds.read().sum()),0)
            with rasterio.open(out/"layer_green.png") as ds:
                mask=ds.read(1)
            self.assertEqual(mask[0,0],255)
            self.assertEqual(mask[-1,-1],0)


if __name__=="__main__":
    unittest.main()
