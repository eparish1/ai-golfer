"""Resumable local Hole12 setup. Invoked through scripts/setup-hole12.sh."""
import argparse
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

ROOT=Path(__file__).resolve().parent.parent
MAP=ROOT/"unreal/Content/Maps/Hole12.umap"
DATA=ROOT/"data"
DETAIL=DATA/"hole12"
EXPORT=DATA/"unreal/hole12"
STATE=DATA/"setup"
PY=sys.executable

def valid_manifest(path,roles):
    try:
        m=json.loads(path.read_text())
        entries=m["assets"]
        if m["schema_version"]!=1 or len(entries)!=len(roles) or {e["role"] for e in entries}!=roles:
            return False
        for e in entries:
            p=(path.parent/e["file"]).resolve()
            if not p.is_relative_to(path.parent.resolve()) or hashlib.sha256(p.read_bytes()).hexdigest()!=e["sha256"]:
                return False
        return True
    except (OSError,ValueError,KeyError,TypeError):
        return False

def valid_materials(folder):
    try:
        m=json.loads((folder/"manifest.json").read_text())
        if m["license"]!="CC0":
            return False
        for label in ("grass","sand","woodland","stone"):
            for kind in ("diff","normal","rough"):
                names=[label+"_"+kind+ext for ext in (".jpg",".png")]
                if sum(name in m["files"] for name in names)!=1:
                    return False
                name=next(name for name in names if name in m["files"])
                if hashlib.sha256((folder/name).read_bytes()).hexdigest()!=m["files"][name]["sha256"]:
                    return False
        return True
    except (OSError,ValueError,KeyError,TypeError):
        return False

def have(*paths):
    return all(p.is_file() and p.stat().st_size>0 for p in paths)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--upgrade",action="store_true")
    parser.add_argument("--prepare-only",action="store_true")
    parser.add_argument("--profile",choices=["realistic","preview"],default="realistic")
    parser.add_argument("--daylight",action="store_true")
    a=parser.parse_args()
    os.chdir(ROOT)
    if a.upgrade and not MAP.is_file():
        parser.error("No existing Hole12 map; use fresh setup")
    if not a.upgrade and MAP.exists():
        parser.error("Existing Hole12 map protected; use --upgrade (archive a failed partial map explicitly before fresh setup)")
    if a.upgrade and not have(EXPORT/"landscape.json",EXPORT/"height.r16",DETAIL/"course.json"):
        parser.error("Existing map requires its original landscape export and course.json; refusing to regenerate terrain")
    env=os.environ.copy()
    # Fixed paths for this integrated workflow, independent of legacy shell overrides.
    for key in ("AUGUSTA_DATA_DIR","HOLE12_DATA_DIR","UNREAL_HOLE12_DATA_DIR","UNREAL_BRIDGE_CONFIG",
                "UNREAL_REBUILD_SURFACES","UNREAL_WATER_LEVELS","AIGOLFER_SKIP_WATER",
                "AIGOLFER_TREE_MESH","AIGOLFER_BROADLEAF_MESH","AIGOLFER_WATER_MATERIAL"):
        env.pop(key,None)
    env.update(PYTHON_BIN=PY,PYTHONUNBUFFERED="1",AIGOLFER_LANDSCAPE_MANIFEST=str(EXPORT/"landscape.json"),
               AIGOLFER_SETUP_MODE="upgrade" if a.upgrade else "fresh",
               AIGOLFER_SETUP_PROFILE=a.profile,AIGOLFER_SETUP_DAYLIGHT="1" if a.daylight else "0",
               AIGOLFER_SAFE_LIGHTING="1",AIGOLFER_POLYGON_WATER="1")
    env.setdefault("UNREAL_LANDSCAPE_SIZE","505" if a.profile=="preview" else "1009")
    env.setdefault("AIGOLFER_SKIP_GENERATED_TURF","1" if a.profile=="preview" else "0")
    env.setdefault("AIGOLFER_SKIP_AMBIENCE","1" if a.profile=="preview" else "0")
    if not a.prepare_only:
        engine=Path(env.get("UE_ROOT","/Users/Shared/Epic Games/UE_5.7"))
        if not (engine/"Engine/Binaries/Mac/UnrealEditor.app/Contents/MacOS/UnrealEditor").is_file():
            parser.error("Install UE 5.7 or set UE_ROOT")
        for command in (["xcodebuild","-version"],["xcrun","--find","clang"]):
            if subprocess.run(command,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode:
                parser.error("Install and select full Xcode before generating")
    STATE.mkdir(parents=True,exist_ok=True)
    lock=STATE/"lock"
    try:
        lock.mkdir()
    except FileExistsError:
        parser.error("Setup lock exists: "+str(lock)+"; remove only after confirming no setup process is running")
    stamp=datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    log=STATE/(stamp+".log")
    marker=STATE/(stamp+".complete")
    env["AIGOLFER_SETUP_MARKER"]=str(marker)
    stage="initialization"
    try:
        with log.open("w",encoding="utf-8") as stream:
            def say(message):
                print(message,flush=True)
                print(message,file=stream,flush=True)
            def run(name,*args):
                nonlocal stage
                stage=name
                say("\n=== "+name+" ===")
                say("Command: "+repr(args))
                with subprocess.Popen(args,cwd=ROOT,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
                                      text=True,errors="replace",bufsize=1) as proc:
                    for line in proc.stdout:
                        say(line.rstrip("\n"))
                    if proc.wait()!=0:
                        raise RuntimeError(name+" exited "+str(proc.returncode))
            def script(name,*args):
                run(name,PY,"course-tools/"+name,*args)
            say("AI Golfer setup log: "+str(log))
            # pip is idempotent; avoid network when the pinned versions are already installed.
            req=ROOT/"course-tools/requirements.txt"
            from importlib.metadata import version,PackageNotFoundError
            def matches(spec):
                name,want=spec.split("==",1)
                try:
                    return version(name)==want
                except PackageNotFoundError:
                    return False
            specs=[s.strip() for s in req.read_text().splitlines() if s.strip() and not s.startswith("#")]+["shapely==2.1.2"]
            if not all(matches(s) for s in specs):
                run("Python dependencies",PY,"-m","pip","install",*specs)
            else:
                say("Using installed Python dependencies")
            aug=DATA/"augusta"
            if not a.upgrade:
                if not have(DETAIL/"course.json",DETAIL/"viewpoint.json",DETAIL/"provenance.json"):
                    if not have(aug/"course.json",aug/"terrain.tif",aug/"provenance.json"):
                        script("build_augusta.py")
                    else:
                        say("Using cached Augusta DEM")
                    script("build_hole12.py")
                else:
                    say("Using cached Hole 12 terrain")
            if not have(*(DETAIL/x for x in ("surface.png","scenery.json","features.geojson","scenery-provenance.json"))):
                args=["--course",str(DETAIL/"course.json"),"--output-dir",str(DETAIL),"--surface-spacing","0.5"]
                if have(DETAIL/"osm-source.json"):
                    args.extend(["--osm-json",str(DETAIL/"osm-source.json")])
                script("build_osm_scenery.py",*args)
            else:
                say("Using cached mapped surfaces")
            if not have(DETAIL/"bridge-config.json"):
                try:
                    script("fetch_hogan_bridge.py")
                except RuntimeError as exc:
                    say("WARNING: Hogan Bridge acquisition failed; continuing without bridge: "+str(exc))
            else:
                say("Using cached Hogan Bridge coordinates")
            bridge_available=have(DETAIL/"bridge-config.json")
            env["AIGOLFER_SETUP_BRIDGE"]="1" if bridge_available else "0"
            if not valid_materials(DATA/"materials"):
                script("fetch_materials.py","--stone")
                if not valid_materials(DATA/"materials"):
                    raise RuntimeError("Material cache incomplete or invalid")
            else:
                say("Using verified photographic material cache")
            vegetation=DATA/"vegetation"/("realistic_v1" if a.profile=="realistic" else "preview")/"assets.json"
            if not valid_manifest(vegetation,{"pine","broadleaf"}):
                if a.profile=="realistic":
                    blender=Path(env.get("BLENDER_BIN","/Applications/Blender.app/Contents/MacOS/Blender"))
                    if not blender.is_file():
                        raise RuntimeError("Install Blender, set BLENDER_BIN, or use --profile preview")
                    script("fetch_tree_models.py")
                    run("Prepare tree models",str(blender),"-b","--python-exit-code","1","--python","course-tools/prepare_tree_models.py")
                else:
                    script("build_preview_trees.py")
                if not valid_manifest(vegetation,{"pine","broadleaf"}):
                    raise RuntimeError("Prepared tree manifest missing or invalid")
            else:
                say("Using verified prepared tree models; skipping Blender")
            env["AIGOLFER_VEGETATION_MANIFEST"]=str(vegetation)
            if not a.upgrade:
                # Never rewrite the source export of an existing map.
                run("Export terrain and course geometry","bash","scripts/prepare-unreal-hole12.sh")
                script("validate_unreal_export.py",str(EXPORT/"landscape.json"))
                if env["AIGOLFER_SKIP_GENERATED_TURF"]!="1":
                    script("build_turf_meshes.py")
                if env["AIGOLFER_SKIP_AMBIENCE"]!="1":
                    script("build_ambience.py")
            elif bridge_available:
                script("export_hogan_bridge.py")
            script("export_smooth_water.py")
            if a.prepare_only:
                say("Preparation complete; Unreal map unchanged.")
                return
            if a.upgrade:
                backup=ROOT/"failed_maps"/("Hole12-before-setup-"+stamp+".umap")
                backup.parent.mkdir(exist_ok=True)
                shutil.copy2(MAP,backup)
                say("Map backup: "+str(backup))
            # The launcher builds the module unless UNREAL_SKIP_BUILD=1.
            run("Unreal scene setup","bash","scripts/run-unreal-hole12.sh","editor","-unattended","-nosound",
                "-ExecutePythonScript="+str(ROOT/"unreal/Content/Python/setup_hole12_editor.py"))
            if not have(MAP,marker) or marker.read_text().strip()!=env["AIGOLFER_SETUP_MODE"]:
                raise RuntimeError("Unreal did not report successful completion; inspect editor log and preserve any partial map")
            if not bridge_available:
                say("WARNING: Bridge coordinates unavailable; rerun --upgrade to retry acquisition. Other requested steps completed.")
            say("COMPLETE. Launch with bash scripts/setup-hole12.sh --play")
    except Exception as exc:
        print(f"Setup failed during {stage}: {exc}\nLog: {log}",file=sys.stderr)
        if MAP.exists() and not a.upgrade:
            print("A partial map may exist; archive it explicitly before retrying fresh setup.",file=sys.stderr)
        raise SystemExit(1)
    finally:
        lock.rmdir()

if __name__=="__main__":
    main()
