import hashlib
import json
from pathlib import Path
import tempfile
import unittest

import numpy as np
from PIL import Image

from pebble_visual_ground import DIR, TEXTURE, build, soften_roles
from surface_palette import PALETTE


class VisualGroundTests(unittest.TestCase):
    def test_muted_channel_weights_blend_but_preserve_interiors(self):
        rgb=np.zeros((48,160,3),dtype=np.uint8)
        for i,role in enumerate(("rough","fairway","tee","green","woodland")):
            rgb[:,i*32:(i+1)*32]=PALETTE[role]
        weights=soften_roles(rgb,80,24)
        row=weights[:,weights.shape[1]//2,:]
        self.assertEqual(row[0,10],0)
        self.assertEqual(row[0,38],255)
        self.assertEqual(row[0,64],255)  # tee and fairway share class
        self.assertEqual(row[1,90],255)
        self.assertEqual(row[2,113],255)
        self.assertGreater(np.count_nonzero((row[0]>0)&(row[0]<255)),12)
        self.assertTrue((np.diff(row[0,20:53].astype(int))>=0).all())
        self.assertTrue((row[1,:62]==0).all())
        self.assertTrue((row[2,:91]==0).all())

    def test_unclassified_water_stays_out_of_turf_and_blend_is_bounded(self):
        rgb=np.zeros((500,600,3),dtype=np.uint8)
        rgb[:,:,:]=PALETTE["water"]
        rgb[:,300:]=PALETTE["green"]
        weights=soften_roles(rgb,300,250)
        self.assertLessEqual(weights.shape[2],600)
        self.assertTrue((weights[1,:,:100]==0).all())
        self.assertTrue((weights[1,:,-100:]==255).all())
        self.assertEqual(np.unique(weights[0]).tolist(),[0])
        self.assertGreater(np.count_nonzero((weights[1]>0)&(weights[1]<255)),0)

    def test_build_is_opt_in_idempotent_and_never_rewrites_inputs(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            manifest=root/"landscape.json"
            layout={"schema_version":1,"course_id":"pebble-front-nine",
                    "surface_extent_cm":[2000,2000],"surface_texture":"surface.png"}
            pixels=np.zeros((40,40,3),dtype=np.uint8)
            pixels[:,:20]=PALETTE["rough"]
            pixels[:,20:]=PALETTE["green"]
            Image.fromarray(pixels).save(root/"surface.png")
            manifest.write_text(json.dumps(layout))
            for name in ("height.r16","play_surface.bin","water-smooth-install.json"):
                (root/name).write_bytes(b"the unchanged terrain, lie cache, and water binding")
            original={p:p.read_bytes() for p in root.iterdir()}
            state=build(manifest)
            texture=root/DIR/TEXTURE
            stamp=texture.stat().st_mtime_ns
            self.assertEqual(state,build(manifest))
            self.assertEqual(stamp,texture.stat().st_mtime_ns)
            self.assertEqual(state["layout_sha256"],hashlib.sha256(original[manifest]).hexdigest())
            for p,raw in original.items():
                self.assertEqual(p.read_bytes(),raw)
            texture.write_bytes(b"corrupt overlay")
            self.assertEqual(state,build(manifest))
            self.assertGreater(texture.stat().st_size,15)
            layout["course_id"]="augusta-front-nine"
            manifest.write_text(json.dumps(layout))
            with self.assertRaisesRegex(ValueError,"Pebble Beach"):
                build(manifest)


if __name__=="__main__":
    unittest.main()
