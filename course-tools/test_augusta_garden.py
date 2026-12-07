"""Mesh-budget and editor swap regression tests runnable without Unreal."""
import json
from pathlib import Path
import runpy
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import numpy as np
from build_augusta_garden import OLD, REVISION, build, mesh

ROLE="azalea_pink"
ROOT="/Game/AIGolfer/Vegetation/"
EDITOR=Path(__file__).resolve().parent.parent/"unreal/Content/Python/install_augusta_garden.py"


class GardenAssets(unittest.TestCase):
    def test_bounds_and_geometry_cost(self):
        for role,(x,z,height,max_tri) in OLD.items():
            with self.subTest(role=role):
                v,n,c,_,i=mesh(role)
                center=(v.min(0)+v.max(0))*.5
                self.assertAlmostEqual(float(center[0]),x,places=6)
                self.assertAlmostEqual(float(center[2]),z,places=6)
                self.assertAlmostEqual(float(np.ptp(v[:,1])),height,places=6)
                self.assertAlmostEqual(float(v[:,1].min()),0.)
                self.assertTrue(np.allclose(np.linalg.norm(n,axis=1),1.,atol=1e-5))
                self.assertLessEqual(len(i),int(max_tri*.94))
                self.assertTrue(np.all((c>=0)&(c<=1)))
                self.assertTrue(np.all(c[:,3]==1))
                self.assertLess(i.max(),len(v))
        with TemporaryDirectory() as d:
            self.assertEqual(build(d,[ROLE]),build(d,[ROLE]))
            self.assertTrue((Path(d)/"assets.json").is_file())

    def test_swap_keeps_instances_and_ignores_custom_assets(self):
        class Mesh:
            def __init__(self,path):
                self.path=path
            def get_path_name(self):
                return self.path
        class Comp:
            def __init__(self,path,n):
                self.mesh=Mesh(path)
                self.n=n
            def get_editor_property(self,key):
                return self.mesh
            def get_instance_count(self):
                return self.n
            def modify(self): pass
            def set_static_mesh(self,mesh):
                self.mesh=mesh
                return True
        class Actor:
            def __init__(self,label,*components):
                self.label,self.components=label,components
            def get_actor_label(self): return self.label
            def get_components_by_class(self,kind): return self.components

        old=Comp(ROOT+ROLE+"/bloom_v2/Mesh.Mesh",11)
        foreign=Comp("/Game/Custom/ArtistShrub.ArtistShrub",7)
        custom=foreign.mesh
        mesh_path=ROOT+ROLE+"/"+REVISION+"/Mesh"
        new=Mesh(mesh_path+".Mesh")
        actors=SimpleNamespace(get_all_level_actors=lambda:[
            Actor("AI Golfer - "+ROLE,old,foreign),
        ])
        saves=[]
        levels=SimpleNamespace(load_level=lambda _:True, save_current_level=lambda: not saves.append(1))
        unreal=SimpleNamespace(LevelEditorSubsystem="level",EditorActorSubsystem="actor",
            HierarchicalInstancedStaticMeshComponent=Comp,StaticMesh=Mesh,
            GolfLandscapeLibrary=SimpleNamespace(count_mesh_triangles=lambda *_:302),
            EditorAssetLibrary=SimpleNamespace(load_asset=lambda _:new,save_directory=lambda *_,**kw:True),
            get_editor_subsystem=lambda name:levels if name=="level" else actors)
        with TemporaryDirectory() as d, patch.dict(sys.modules,{"unreal":unreal}):
            installer=runpy.run_path(str(EDITOR))
            m=Path(d)/"assets.json"
            m.write_text(json.dumps({"assets":[{"role":ROLE,"asset_revision":REVISION,"triangle_count":302}]}))
            with patch.dict("os.environ",{"AIGOLFER_AZALEA_PINK_MESH":mesh_path}), patch("runpy.run_path") as importer:
                self.assertEqual(installer["install"]("/Game/Maps/AugustaBackNineSmooth",m),(11,11))
                self.assertEqual(installer["install"]("/Game/Maps/AugustaBackNineSmooth",m),(11,0))
                importer.assert_called_once()
            self.assertEqual(saves,[1])
            self.assertIs(old.mesh,new)
            self.assertEqual(old.n,11)
            self.assertIs(foreign.mesh,custom)


if __name__=="__main__":
    unittest.main()
