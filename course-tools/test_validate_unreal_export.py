"""Regression: optional bridge validation must not replace the landscape size."""
import json
from pathlib import Path
import tempfile
import unittest
import numpy as np
import rasterio
from export_unreal import png_gray
from validate_unreal_export import validate


class UnrealValidationTests(unittest.TestCase):
    def test_summary_is_json_serializable_with_and_without_bridge(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            size=253
            height=np.full((size,size),32768,dtype=np.uint16)
            png_gray(root/"height.png",height)
            (root/"height.r16").write_bytes(height.astype("<u2").tobytes())
            masks={"mask_non_turf.png":["bunker","woodland","water"],
                   "mask_turf.png":["fairway","green","path"],
                   "mask_detail.png":["wet_bank","green_collar","bunker_lip"]}
            for name in ["surface.png",*masks]:
                with rasterio.open(root/name,"w",driver="PNG",width=2,height=2,count=3,dtype="uint8") as ds:
                    ds.write(np.zeros((3,2,2),dtype=np.uint8))
            (root/"trees.json").write_text("[]")
            (root/"water.json").write_text(json.dumps({"schema_version":1,"bodies":[]}))
            manifest={"schema_version":1,"size":size,"scale":[100,100,1],
                      "extent_cm":[25200,25200],"heightmap":"height.png",
                      "heightmap_raw":"height.r16","surface_texture":"surface.png",
                      "material_masks":masks,"player_start":{"location_cm":[0,0,110],"yaw_deg":0},
                      "trees":"trees.json","water":"water.json"}
            bridge={"center_cm":[0,0,0],"yaw_deg":0,
                    "vertices_cm":[[0,0,0],[100,0,0],[0,100,0]],
                    "normals":[[0,0,1]]*3,"uv":[[0,0],[1,0],[0,1]],
                    "triangles":[0,1,2,0,1,2],"stone_index_count":3,"deck_triangle_count":3}
            (root/"bridge.json").write_text(json.dumps(bridge))
            path=root/"landscape.json"
            for with_bridge in (False,True):
                with self.subTest(with_bridge=with_bridge):
                    if with_bridge:
                        manifest["bridge"]="bridge.json"
                    path.write_text(json.dumps(manifest))
                    result=json.loads(json.dumps(validate(path)))
                    self.assertEqual(result,{"size":253,"terrain_extent_m":[252.,252.],
                                             "trees":0,"water_bodies":0})
            # Verify the corrected bridge normal check still rejects invalid normals.
            bridge["normals"][0]=[0,0,-1]
            (root/"bridge.json").write_text(json.dumps(bridge))
            with self.assertRaisesRegex(ValueError,"Bridge deck normals must face up"):
                validate(path)

if __name__=="__main__":
    unittest.main()
