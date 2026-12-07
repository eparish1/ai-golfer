"""Exercise the real native placement's pine-dominant branch without Unreal."""
import json
from pathlib import Path
import runpy
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

NATIVE=Path(__file__).resolve().parents[1]/"unreal/Content/Python/native_tree_assets.py"


class NativeWoodland(unittest.TestCase):
    def test_placement_imports_and_applies_policy_and_keeps_specimen(self):
        vector=lambda x,y,z: SimpleNamespace(x=x,y=y,z=z)
        actor=SimpleNamespace(set_editor_property=Mock())
        place_trees=Mock(return_value=actor)
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            stub=SimpleNamespace(
                Paths=SimpleNamespace(project_dir=lambda: str(root/"unreal")),
                GolfLandscapeLibrary=SimpleNamespace(place_trees=place_trees),
                EditorActorSubsystem=object(),
                get_editor_subsystem=lambda _: SimpleNamespace(destroy_actor=Mock()),
                Vector=vector,Name=str,log=Mock())
            layout=root/"landscape.json"
            layout.write_text(json.dumps({"course_id":"augusta-front-nine","extent_cm":[1000,1000],
                                          "trees":"trees.json"}))
            (root/"trees.json").write_text(json.dumps([
                {"source":"procedural_woodland","role":"broadleaf","location_cm":[0,0,40],"height_cm":900},
                {"source":"osm_tree","role":"broadleaf","location_cm":[50,50,40],"height_cm":900}
            ]))
            ground=SimpleNamespace(get_actor_bounds=lambda _: (vector(0,0,0),vector(500,500,0)),
                                   get_actor_location=lambda: vector(0,0,10))
            def mesh(path):
                return SimpleNamespace(get_path_name=lambda: path,get_name=lambda: path.split("/")[-1])
            selected={"pine":[mesh("/pine/augusta_pine_v3_crown_column/tree")],
                      "broadleaf":[mesh("/broadleaf/oak")]}
            with patch.dict(sys.modules,unreal=stub):
                native=runpy.run_path(str(NATIVE))
                new=native["place"](ground,layout,selected,pine_dominant=True)
            self.assertEqual(len(new),2)
            pine,oak=[c.args for c in place_trees.call_args_list]
            self.assertEqual((pine[1][0].x,pine[1][0].z),(0,50))
            self.assertEqual(oak[1][0].x,50)
            self.assertTrue(pine[-1])
