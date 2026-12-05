"""Replace only the generated tree groups with installed native Unreal assets."""
import os
from pathlib import Path
import runpy
import unreal

folder=Path(__file__).parent
module=runpy.run_path(str(folder/"native_tree_assets.py"))
root=Path(unreal.Paths.project_dir()).resolve().parent
manifest=Path(os.environ.get("AIGOLFER_LANDSCAPE_MANIFEST",str(root/"data/unreal/hole12/landscape.json")))
levels=unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
if not levels.load_level("/Game/Maps/Hole12"):
    raise RuntimeError("Could not load Hole12")
scene=actors.get_all_level_actors()
landscapes=[a for a in scene if isinstance(a,unreal.Landscape)]
if len(landscapes)!=1:
    raise RuntimeError("Expected exactly one landscape")
selected=module["select"]()
old=[]
for a in scene:
    label=a.get_actor_label()
    if label in ("AI Golfer - pine","AI Golfer - broadleaf") or label.startswith(module["PREFIX"]):
        if not module["generated_old"](a):
            raise RuntimeError("Refusing to replace custom trees: "+label)
        old.append(a)
# Stage the complete new forest before touching the old actors.
prefix="AI Golfer - staged native "
added=module["place"](landscapes[0],manifest,selected,label_prefix=prefix)
for a in old:
    if not actors.destroy_actor(a):
        raise RuntimeError("Could not remove previous tree actors; close without saving and restore backup if necessary")
for a in added:
    a.set_actor_label(module["PREFIX"]+a.get_actor_label().removeprefix(prefix))
if not levels.save_current_level():
    raise RuntimeError("Could not save native tree upgrade; restore map backup")
unreal.log(f"AI Golfer: native trees installed ({len(added)} variant groups); terrain and other scene elements unchanged")
marker=os.environ.get("AIGOLFER_NATIVE_TREE_MARKER")
if marker:
    Path(marker).write_text("complete\n")
