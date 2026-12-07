import json
import os
from pathlib import Path
import runpy
import struct
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import numpy as np

from build_augusta_textured_pines import build, tree, FORMS, TEXTURES


def metadata(path):
    data=path.read_bytes()
    size=struct.unpack_from("<I",data,12)[0]
    assert data[:4]==b"glTF"
    return json.loads(data[20:20+size])


class PineGeometryTest(unittest.TestCase):
    def test_authored_far_lod_is_bounded_and_outward(self):
        counts=[]
        for form in FORMS:
            (wood,spray),far=tree(form)
            tris=[len(m.i)//3 for m in (wood,spray,far)]
            self.assertGreater(tris[1],1100)
            self.assertLessEqual(tris[0]+tris[1],3600)
            self.assertLessEqual(tris[2],400)
            self.assertLess(tris[2],.12*(tris[0]+tris[1]))
            for mesh in (wood,spray,far):
                v=np.asarray(mesh.v)
                n=np.asarray(mesh.n)
                ids=np.reshape(mesh.i,(-1,3))
                a,b,c=v[ids].transpose(1,0,2)
                self.assertTrue(np.isfinite(v).all())
                self.assertTrue((np.sum(np.cross(b-a,c-a)*n[ids].sum(axis=1),axis=1)>0).all())
            self.assertGreater(np.min(np.asarray(spray.v)[:,1]),12.2)
            # New branch silhouettes preserve mostly bare lower trunks.
            # Guard against adding back transparent atlas rectangle overdraw.
            a,b,c=np.asarray(spray.v)[np.reshape(spray.i,(-1,3))].transpose(1,0,2)
            mask_area=.5*np.linalg.norm(np.cross(b-a,c-a),axis=1).sum()
            self.assertLess(mask_area,.70*dict(column=1143.31,ridge=1786.51,fan=2106.62)[form])
            self.assertTrue((np.asarray(spray.uv)>0.).all())
            self.assertTrue((np.asarray(spray.uv)<1.).all())
            counts.append(sum(tris[:2]))
        self.assertEqual(len(set(counts)),3)

    def test_pack_has_two_materials_near_and_one_far(self):
        with tempfile.TemporaryDirectory() as t:
            out=Path(t)
            build(out)
            for form in FORMS:
                near=metadata(out/f"pine_{form}.glb")
                far=metadata(out/f"far_{form}.glb")
                entry=json.loads((out/f"{form}.json").read_text())["assets"][0]
                self.assertEqual(entry["asset_revision"],f"augusta_pine_v4_spray_{form}")
                self.assertTrue(entry["generate_lods"])
                self.assertEqual(len(near["materials"]),2)
                self.assertEqual(near["materials"][1]["alphaMode"],"MASK")
                self.assertEqual(len(far["materials"]),1)
                self.assertNotIn("alphaMode",far["materials"][0])
                self.assertNotIn("textures",far)
                self.assertTrue(json.loads((out/f"far_{form}.json").read_text())["assets"][0]["augusta_pine_far"])
        self.assertLess(sum((TEXTURES/n).stat().st_size for n in ("bark.jpg","pine.png")),250000)

    def test_importer_uses_only_normal_per_mesh_reduction(self):
        path=Path(__file__).resolve().parents[1]/"unreal/Content/Python/augusta_pines.py"
        seen=[];meshes={}
        class Mesh:
            def __init__(self,name):
                self.name=name
                self.lods=(3400,1972,1224)
            def get_path_name(self): return self.name
        def importer(*args,**kw):
            key=Path(os.environ["AIGOLFER_VEGETATION_MANIFEST"]).stem
            self.assertIn(key,("column","ridge","fan"))
            seen.append(key)
            asset=f"/Game/AIGolfer/Vegetation/pine/augusta_pine_v4_spray_{key}/tree"
            os.environ["AIGOLFER_TREE_MESH"]=asset
            meshes.setdefault(asset,Mesh(asset))
        lib=SimpleNamespace(load_asset=meshes.get,save_loaded_asset=lambda mesh,only_if_is_dirty:True)
        fake=SimpleNamespace(StaticMesh=Mesh,Paths=SimpleNamespace(project_dir=lambda:"/work/unreal"),
            EditorAssetLibrary=lib,GolfLandscapeLibrary=SimpleNamespace(count_mesh_triangles=lambda mesh,i:mesh.lods[i]),
            log=lambda note:None)
        # No StaticMeshEditorSubsystem is exposed here: this path cannot splice or
        # edit LODs across meshes. The established importer already generated them.
        with patch.dict("sys.modules",{"unreal":fake}):
            funcs=runpy.run_path(str(path))
            with patch("runpy.run_path",side_effect=importer):
                result=funcs["import_meshes"]()
                self.assertEqual(len(result),3)
                self.assertEqual(seen,["column","ridge","fan"])
                self.assertTrue(all(funcs["is_new_pine"](mesh) for mesh in result))
                self.assertFalse(funcs["is_new_pine"](Mesh("/Game/AIGolfer/Vegetation/pine/augusta_pine_v2_column/tree")))
                self.assertEqual(result,funcs["import_meshes"]())
                result[0].lods=(3400,1972,540)
                with self.assertRaisesRegex(RuntimeError,"Pine reduction failed for column"):
                    funcs["import_meshes"]()

if __name__=="__main__":
    unittest.main()
