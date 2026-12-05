"""Import local synthesized ambience or artist-supplied looping sound assets."""
import hashlib
import json
import math
import os
from pathlib import Path
import unreal


def place_ambience(landscape,manifest_path):
    root=Path(unreal.Paths.project_dir()).resolve().parent
    folder=root/"data/ambience"
    index=folder/"ambience.json"
    sources=json.loads(index.read_text())["assets"] if index.is_file() else {}
    mpath=Path(manifest_path)
    m=json.loads(mpath.read_text())
    actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    assets=unreal.AssetToolsHelpers.get_asset_tools()
    back_nine=m.get("course_id")=="augusta-back-nine"
    scene=os.environ.get("AIGOLFER_GENERATED_ROOT",
        "/Game/AIGolfer/Generated/" + ("AugustaBackNine" if back_nine else "Hole12"))
    dest=scene+"/Audio"
    def sound(kind):
        override=os.environ.get("AIGOLFER_"+kind.upper()+"_SOUND")
        if override:
            asset=unreal.EditorAssetLibrary.load_asset(override)
            if not isinstance(asset,unreal.SoundBase):
                raise RuntimeError("Invalid audio override "+kind)
            # User-supplied cues/waves must already be looping.
            return asset
        entry=sources.get(kind)
        if not entry:
            return None
        path=(folder/entry["file"]).resolve()
        if not path.is_relative_to(folder.resolve()) or path.suffix.lower()!=".wav" or not path.is_file():
            raise RuntimeError("Missing ambience WAV "+kind)
        if path.stat().st_size>20*1024*1024 or hashlib.sha256(path.read_bytes()).hexdigest()!=entry["sha256"]:
            raise RuntimeError("Ambience file hash/size mismatch "+kind)
        name="SW_"+kind.title()
        target=dest+"/"+name
        if unreal.EditorAssetLibrary.does_asset_exist(target):
            return unreal.EditorAssetLibrary.load_asset(target)
        task=unreal.AssetImportTask()
        for key,value in (("filename",str(path)),("destination_path",dest),("destination_name",name),
            ("automated",True),("replace_existing",False),("save",False)):
            task.set_editor_property(key,value)
        assets.import_asset_tasks([task])
        wave=next((a for a in task.get_objects() if isinstance(a,unreal.SoundWave)),None)
        if not wave:
            raise RuntimeError("Failed ambient sound import "+kind)
        wave.set_editor_property("looping",True)
        return wave
    center,_=landscape.get_actor_bounds(False)
    base=landscape.get_actor_location().z
    existing={a.get_actor_label() for a in actors.get_all_level_actors()}
    def place(label,asset,pos,volume,radius=None,pitch=1.0):
        if not asset or label in existing:
            return
        actor=actors.spawn_actor_from_class(unreal.AmbientSound,
            unreal.Vector(center.x+pos[0],center.y+pos[1],base+pos[2]),unreal.Rotator())
        if not actor:
            raise RuntimeError("Failed ambient actor spawn")
        actor.set_actor_label(label)
        comp=actor.get_editor_property("audio_component")
        comp.set_editor_property("sound",asset)
        comp.set_editor_property("auto_activate",True)
        comp.set_editor_property("volume_multiplier",volume)
        comp.set_editor_property("pitch_multiplier",pitch)
        comp.set_editor_property("allow_spatialization",radius is not None)
        attenuation=unreal.SoundAttenuationSettings()
        attenuation.set_editor_property("attenuate",radius is not None)
        attenuation.set_editor_property("spatialize",radius is not None)
        if radius is not None:
            attenuation.set_editor_property("attenuation_shape_extents",unreal.Vector(350,0,0))
            attenuation.set_editor_property("falloff_distance",radius)
        comp.set_editor_property("override_attenuation",True)
        comp.set_editor_property("attenuation_overrides",attenuation)
    wind=sound("wind")
    place("AI Golfer - Ambient wind",wind,m["player_start"]["location_cm"],.045)
    creek=sound("creek")
    if creek and m.get("water"):
        bodies=json.loads((mpath.parent/m["water"]).read_text())["bodies"]
        tees=([h["tee"]["location_cm"] for h in m["holes"]]
              if back_nine else [m["player_start"]["location_cm"]])
        # Keep the original single-hole sampling while spreading the full
        # round's emitters across distinct water bodies.
        selected=water_audio_sites(bodies,tees,max_sources=12 if back_nine else 9,
            max_tee_distance=26000 if back_nine else 23000,spread=back_nine)
        for i,p in enumerate(selected):
            place(f"AI Golfer - Creek audio {i+1}",creek,[p[0],p[1],p[2]+30],.075,2400,.94+.015*i)
    unreal.log("AI Golfer ambient audio placed; audition and tune levels in-game.")


def water_audio_sites(bodies,tees,max_sources=12,max_tee_distance=26000,spread=True):
    """Pick interior sites, covering distinct water bodies before adding density."""
    walks=[]
    for body in bodies:
        vertices,ids=body["vertices_cm"],body["triangles"]
        candidates=[]
        for i in range(0,len(ids),3):
            corners=[vertices[k] for k in ids[i:i+3]]
            if len(corners)!=3:
                continue
            p=tuple(sum(q[k] for q in corners)/3 for k in range(3))
            distance=min(math.hypot(p[0]-t[0],p[1]-t[1]) for t in tees)
            if distance<max_tee_distance:
                candidates.append((distance,p))
        if candidates:
            walks.append(sorted(candidates))
    selected=[]
    def place(choices):
        for _,p in choices:
            if all(math.hypot(p[0]-q[0],p[1]-q[1])>=2800 for q in selected):
                selected.append(p)
                return
    if spread:
        for bank in sorted(walks,key=lambda choices: choices[0]):
            if len(selected)>=max_sources:
                break
            place(bank)
    ordered=sorted(candidate for bank in walks for candidate in bank)
    while len(selected)<max_sources:
        before=len(selected)
        place(ordered)
        if before==len(selected):
            break
    return selected
