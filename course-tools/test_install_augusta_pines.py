"""Exercise what the Unreal installer is allowed to touch, without Unreal."""
import os
from pathlib import Path
import runpy
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock,patch

INSTALLER=Path(__file__).resolve().parents[1]/"unreal/Content/Python/install_augusta_pines.py"


class Mesh:
    def __init__(self,name):
        self.name=name

    def get_path_name(self): return self.name
    def get_material(self,index): return self.name+" material"


class Actor:
    def __init__(self,label,mesh=None,tags=()):
        self.label=label
        self.mesh=mesh
        self.tags=list(tags)

    def get_actor_label(self): return self.label
    def set_actor_label(self,label): self.label=label
    def get_component_by_class(self,cls): return self if self.mesh else None
    def get_editor_property(self,key):
        return {"tags":self.tags,"static_mesh":self.mesh}[key]
    def set_editor_property(self,key,v):
        if key=="tags": self.tags=v


class Landscape(Actor):
    pass


class Installer(unittest.TestCase):
    def setup_scene(self,custom=False,imported=False):
        stub=SimpleNamespace(Landscape=Landscape,EditorActorSubsystem="actor",
            LevelEditorSubsystem="level",HierarchicalInstancedStaticMeshComponent="instances",
            EditorAssetLibrary=SimpleNamespace(save_loaded_asset=Mock(return_value=True)),log=Mock())
        ground=Landscape("Landscape")
        pine=Actor("AI Golfer - native pine 1", Mesh("mature_old"), ["AIGolferNativeTree","PineEdge"])
        oak=Actor("AI Golfer - native broadleaf 1", Mesh("oak"), ["Plantings"])
        manual=Actor("Unmanaged pine", Mesh("personal"))
        meshes=[Mesh("/pine/augusta_pine_v1_"+f+"/pine") for f in ("column","ridge","fan")]
        existing=[ground,pine,oak,manual]
        if custom: existing.append(Actor("AI Golfer - pine",Mesh("custom")))
        actor=SimpleNamespace(get_all_level_actors=lambda: existing,destroy_actor=Mock(return_value=True))
        level=SimpleNamespace(load_level=Mock(return_value=True),save_current_level=Mock(return_value=True))
        stub.get_editor_subsystem=lambda sub: {"actor":actor,"level":level}[sub]
        native={"PREFIX":"AI Golfer - native ","generated_old":lambda a: "AIGolferNativeTree" in a.tags}
        added=[Actor("AI Golfer - staged Augusta pine pine "+str(i+1),m,["AIGolferNativeTree"]) for i,m in enumerate(meshes)]
        native["place"]=Mock(return_value=added)
        new_pine=dict(FORMS=("column","ridge","fan"),STAGED="AI Golfer - staged Augusta pine ",
                      is_new_pine=lambda m: "augusta_pine_v1" in m.name,import_meshes=Mock(return_value=meshes))
        if imported:
            existing.remove(pine)
            existing.extend(Actor("AI Golfer - native pine "+str(i+1),m,["AIGolferNativeTree"]) for i,m in enumerate(meshes))
        load=lambda path: {"native_tree_assets.py":native,"augusta_pines.py":new_pine}[Path(path).name]
        return stub,actor,level,pine,oak,manual,added,load,native,new_pine

    def install(self,stub,load,marker):
        entry=runpy.run_path
        with patch.dict(sys.modules,{"unreal":stub}), patch("runpy.run_path",load):
            with patch.dict(os.environ,dict(AIGOLFER_LANDSCAPE_MANIFEST="/unused",
                    AIGOLFER_MAP_TARGET="/Game/Maps/AugustaFrontNine",AIGOLFER_SETUP_MARKER=str(marker))):
                entry(str(INSTALLER))

    def test_replace_only_generated_pine_and_keep_tags(self):
        stub,actors,level,pine,oak,manual,added,load,_,_=self.setup_scene()
        with tempfile.TemporaryDirectory() as d:
            marker=Path(d)/"saved"
            self.install(stub,load,marker)
            self.assertIn("AugustaFrontNine",marker.read_text())
        actors.destroy_actor.assert_called_once_with(pine)
        level.save_current_level.assert_called_once()
        self.assertEqual(oak.tags,["Plantings"])
        self.assertEqual(manual.mesh.name,"personal")
        for i,a in enumerate(added,1):
            self.assertEqual(a.label,"AI Golfer - native pine "+str(i))
            self.assertEqual(a.tags,["AIGolferNativeTree","PineEdge"])

    def test_rebalances_only_project_generated_broadleaf(self):
        stub,actors,level,pine,oak,manual,added,load,native,_=self.setup_scene()
        oak.mesh=Mesh("/Game/AIGolfer/Vegetation/broadleaf/canopy_v2/mesh")
        oak.tags.append("AIGolferNativeTree")
        kept=Actor("AI Golfer - staged Augusta pine broadleaf 1",oak.mesh,["AIGolferNativeTree"])
        added.append(kept)
        with tempfile.TemporaryDirectory() as d:
            self.install(stub,load,Path(d)/"saved")
        self.assertEqual([call.args[0] for call in actors.destroy_actor.call_args_list],[pine,oak])
        self.assertEqual(native["place"].call_args.args[2]["broadleaf"],[oak.mesh])
        self.assertTrue(native["place"].call_args.kwargs["pine_dominant"])
        self.assertEqual(kept.label,"AI Golfer - native broadleaf 1")
        self.assertIn("Plantings",kept.tags)

    def test_unrecognized_managed_label_is_rejected_before_edits(self):
        stub,actors,level,_,_,_,_,load,_,pine=self.setup_scene(custom=True)
        with tempfile.TemporaryDirectory() as d:
            marker=Path(d)/"saved"
            with self.assertRaisesRegex(RuntimeError,"Refusing to replace"):
                self.install(stub,load,marker)
            self.assertFalse(marker.exists())
        actors.destroy_actor.assert_not_called()
        level.save_current_level.assert_not_called()
        pine["import_meshes"].assert_not_called()

    def test_existing_update_is_idempotent(self):
        stub,actors,level,_,_,_,_,load,_,pine=self.setup_scene(imported=True)
        with tempfile.TemporaryDirectory() as d:
            marker=Path(d)/"saved"
            self.install(stub,load,marker)
            self.assertTrue(marker.exists())
        actors.destroy_actor.assert_not_called()
        level.save_current_level.assert_not_called()
        pine["import_meshes"].assert_not_called()


if __name__=="__main__":
    unittest.main()
