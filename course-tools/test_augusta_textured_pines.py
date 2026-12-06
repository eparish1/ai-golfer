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
            self.assertGreater(np.min(np.asarray(spray.v)[:,1]),13.)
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
                self.assertEqual(len(near["materials"]),2)
                self.assertEqual(near["materials"][1]["alphaMode"],"MASK")
                self.assertEqual(len(far["materials"]),1)
                self.assertNotIn("alphaMode",far["materials"][0])
                self.assertNotIn("textures",far)
                self.assertTrue(json.loads((out/f"far_{form}.json").read_text())["assets"][0]["augusta_pine_far"])
        self.assertLess(sum((TEXTURES/n).stat().st_size for n in ("bark.jpg","pine.png")),250000)

    def test_importer_selects_screen_lods_and_reuses_opaque_asset(self):
        path=Path(__file__).resolve().parents[1]/"unreal/Content/Python/augusta_pines.py"
        seen=[];meshes={};sizes={}
        class Mesh:
            def __init__(self,name):
                self.name=name
                self.lods=(350,) if "far" in name else (3400,1460,650)
                self.tags={}
            def get_path_name(self): return self.name
            def get_material(self,idx): return "opaque"
        def copy(near,index,far,source,reuse):
            self.assertEqual((index,source,reuse),(2,0,True))
            self.assertIn("_far_",far.name)
            near.lods=near.lods[:2]+(far.lods[0],)
            seen.append((near.name,far.name))
            return index
        def screen(mesh,values):
            sizes[mesh.name]=values
            return True
        def importer(*args,**kw):
            key=Path(os.environ["AIGOLFER_VEGETATION_MANIFEST"]).stem
            exact=("augusta_pine_far_v2_"+key[4:] if key.startswith("far_") else "augusta_pine_v2_"+key)
            asset=f"/Game/AIGolfer/Vegetation/pine/{exact}/tree"
            os.environ["AIGOLFER_TREE_MESH"]=asset
            if asset not in meshes: meshes[asset]=Mesh(asset)
        lib=SimpleNamespace(load_asset=meshes.get,
            save_loaded_asset=lambda mesh,only_if_is_dirty:True,
            get_metadata_tag=lambda mesh,k:mesh.tags.get(k,""),
            set_metadata_tag=lambda mesh,k,v:mesh.tags.__setitem__(k,v))
        editor=SimpleNamespace(set_lod_from_static_mesh=copy,set_lod_screen_sizes=screen)
        fake=SimpleNamespace(StaticMesh=Mesh,Paths=SimpleNamespace(project_dir=lambda:"/work/unreal"),
            EditorAssetLibrary=lib,StaticMeshEditorSubsystem=object(),
            GolfLandscapeLibrary=SimpleNamespace(count_mesh_triangles=lambda mesh,i:mesh.lods[i]),
            get_editor_subsystem=lambda cls:editor,log=lambda note:None)
        with patch.dict("sys.modules",{"unreal":fake}):
            funcs=runpy.run_path(str(path))
            with patch("runpy.run_path",side_effect=importer):
                result=funcs["import_meshes"]()
                self.assertEqual(len(result),3)
                self.assertEqual(result,funcs["import_meshes"]())
        self.assertEqual(len(seen),3)
        self.assertTrue(all(setting==[1.,.22,.085] for setting in sizes.values()))

if __name__=="__main__":
    unittest.main()
