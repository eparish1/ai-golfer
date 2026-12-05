import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from setup_hole12 import valid_manifest,valid_materials

class SetupCacheTests(unittest.TestCase):
    def test_tree_manifest_integrity_and_roles(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            manifest=root/"assets.json"
            p=root/"pine.glb"
            p.write_bytes(b"mesh")
            e={"role":"pine","file":p.name,"sha256":hashlib.sha256(p.read_bytes()).hexdigest()}
            manifest.write_text(json.dumps({"schema_version":1,"assets":[e]}))
            self.assertTrue(valid_manifest(manifest,{"pine"}))
            self.assertFalse(valid_manifest(manifest,{"pine","broadleaf"}))
            p.write_bytes(b"changed")
            self.assertFalse(valid_manifest(manifest,{"pine"}))
            e["file"]="../outside.glb"
            manifest.write_text(json.dumps({"schema_version":1,"assets":[e]}))
            self.assertFalse(valid_manifest(manifest,{"pine"}))
    def test_all_material_maps_required_and_verified(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            files={}
            for label in ("grass","sand","woodland","stone"):
                for kind in ("diff","normal","rough"):
                    name=label+"_"+kind+".jpg"
                    (root/name).write_bytes(name.encode())
                    files[name]={"sha256":hashlib.sha256(name.encode()).hexdigest()}
            (root/"manifest.json").write_text(json.dumps({"license":"CC0","files":files}))
            self.assertTrue(valid_materials(root))
            (root/"stone_diff.jpg").unlink()
            self.assertFalse(valid_materials(root))
if __name__=="__main__":
    unittest.main()
