"""Select one centered imported Landscape, set AIGOLFER_TREE_MESH, and execute."""
import os
import json
from pathlib import Path
import unreal

root = Path(unreal.Paths.project_dir()).resolve().parent
path = Path(os.environ.get("AIGOLFER_LANDSCAPE_MANIFEST",str(root/"data/unreal/hole12/landscape.json")))
manifest = json.loads(path.read_text())
mesh_path = os.environ.get("AIGOLFER_TREE_MESH")
if not mesh_path:
    raise RuntimeError("Set AIGOLFER_TREE_MESH to the Unreal Static Mesh asset path")
mesh = unreal.EditorAssetLibrary.load_asset(mesh_path)
if not isinstance(mesh,unreal.StaticMesh):
    raise RuntimeError("Expected an imported Static Mesh")
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
landscapes = [a for a in actors.get_selected_level_actors() if isinstance(a,unreal.Landscape)]
if len(landscapes)!=1:
    raise RuntimeError("Select exactly one Landscape")
landscape = landscapes[0]
center,extent = landscape.get_actor_bounds(False)
expected = manifest["extent_cm"]
if abs(2*extent.x-expected[0])>max(200,expected[0]*.01) or abs(2*extent.y-expected[1])>max(200,expected[1]*.01):
    raise RuntimeError("Landscape bounds do not match manifest")
records = json.loads((path.parent/manifest["trees"]).read_text())
origin = landscape.get_actor_location()
locations = [unreal.Vector(t["location_cm"][0]+center.x,t["location_cm"][1]+center.y,t["location_cm"][2]+origin.z) for t in records]
heights = [float(t["height_cm"]) for t in records]
if not unreal.GolfLandscapeLibrary.place_trees(mesh,locations,heights,"AI Golfer - Trees",65000.0):
    raise RuntimeError("Tree placement failed; check for existing tree actor")
unreal.log("Placed "+str(len(records))+" tree instances. Inspect and save manually.")
