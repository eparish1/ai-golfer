"""Install only the Hogan Bridge into an existing Hole12 map. Back up the map first."""
import hashlib
import json
import math
import os
from pathlib import Path
import runpy
import unreal

root=Path(unreal.Paths.project_dir()).resolve().parent
manifest=Path(os.environ.get("AIGOLFER_LANDSCAPE_MANIFEST",str(root/"data/unreal/hole12/landscape.json"))).resolve()
payload=manifest.read_bytes()
m=json.loads(payload)
bundle=json.loads((manifest.parent/"bridge-install.json").read_text())
raw=(manifest.parent/m["heightmap_raw"]).resolve()
if bundle.get("schema_version")!=1 or bundle.get("manifest_sha256")!=hashlib.sha256(payload).hexdigest() or bundle.get("heightfield_sha256")!=hashlib.sha256(raw.read_bytes()).hexdigest():
    raise RuntimeError("Bridge export does not match current terrain data; rerun export_hogan_bridge.py")
levels=unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
if not hasattr(unreal,"GolfBridge"):
    raise RuntimeError("GolfBridge class unavailable; build the editor module")
if not levels.load_level("/Game/Maps/Hole12"):
    raise RuntimeError("Could not load existing Hole12")
scene=actors.get_all_level_actors()
landscapes=[a for a in scene if isinstance(a,unreal.Landscape)]
if len(landscapes)!=1:
    raise RuntimeError("Expected exactly one landscape")
landscape=landscapes[0]
center,extent=landscape.get_actor_bounds(False)
expected=m["extent_cm"]
if abs(2*extent.x-expected[0])>max(200,expected[0]*.01) or abs(2*extent.y-expected[1])>max(200,expected[1]*.01):
    raise RuntimeError("Landscape bounds do not match exported terrain")
actual=landscape.get_actor_scale3d()
if any(not math.isclose(a,b,rel_tol=1e-5,abs_tol=1e-3) for a,b in zip((actual.x,actual.y,actual.z),m["scale"])):
    raise RuntimeError("Landscape scale does not match exported terrain")
if any(isinstance(a,unreal.GolfBridge) or a.get_actor_label()=="AI Golfer - Hogan Bridge" for a in scene):
    raise RuntimeError("Hogan Bridge already exists; refusing duplicate placement")
module=runpy.run_path(str(Path(__file__).with_name("build_hole12_bridge.py")))
bridge=module["place_bridge"](landscape,bundle["bridge"])
try:
    if not unreal.EditorAssetLibrary.save_directory("/Game/AIGolfer/Generated/Hole12",only_if_is_dirty=True,recursive=True):
        raise RuntimeError("Could not save generated bridge materials")
    if not levels.save_current_level():
        raise RuntimeError("Could not save Hole12; restore backup if necessary")
except Exception:
    actors.destroy_actor(bridge)
    raise
unreal.log("AI Golfer: Hogan Bridge installed and saved /Game/Maps/Hole12")
