"""Prepare a protected, separate Hole12_Lidar map and higher-quality turf."""
import argparse
from datetime import datetime
from importlib.metadata import version,PackageNotFoundError
import json
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
from setup_hole12 import valid_manifest,valid_materials

ROOT=Path(__file__).resolve().parent.parent
BASE=ROOT/"data/hole12"
DETAIL=ROOT/"data/hole12-lidar"
EXPORT=ROOT/"data/unreal/hole12-lidar"
BASEMAP=ROOT/"unreal/Content/Maps/Hole12.umap"
MAP=ROOT/"unreal/Content/Maps/Hole12_Lidar.umap"
STATE=ROOT/"data/setup"
TURF=ROOT/"data/vegetation/benchmark_turf/assets.json"

def sha256(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()

def valid_dem():
    try:
        p=json.loads((DETAIL/"provenance.json").read_text())
        return (p["terrain_mode"]=="original_usgs_3dep_1m" and
                p["actual_spacing_m"]==1 and
                p["terrain_sha256"]==sha256(DETAIL/"lidar-terrain.tif") and
                p["course_sha256"]==sha256(DETAIL/"course.json") and
                (DETAIL/"viewpoint.json").is_file() and
                json.loads((DETAIL/"hole-osm.json").read_text())==json.loads((BASE/"hole-osm.json").read_text()))
    except (OSError,ValueError,KeyError,TypeError):
        return False

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--prepare-only",action="store_true")
    p.add_argument("--refresh-dem",action="store_true")
    p.add_argument("--project",help="Restrict catalog selection to one project")
    p.add_argument("--polygon-trees",action="store_true",help="Separate polygon tree map from the existing LiDAR export")
    p.add_argument("--textured-turf",action="store_true",help="Separate textured turf comparison map from existing LiDAR export")
    p.add_argument("--flowers",action="store_true",help="Separate flowering azalea map including textured turf")
    a=p.parse_args()
    if sum((a.polygon_trees,a.textured_turf,a.flowers))>1:
        p.error("Choose one comparison variant")
    comparison=a.polygon_trees or a.textured_turf or a.flowers
    os.chdir(ROOT)
    if not BASEMAP.is_file():
        p.error("A working Hole12 baseline map is required")
    target=MAP.with_name("Hole12_Lidar_Flowers_V2.umap") if a.flowers else MAP.with_name("Hole12_Lidar_Turf.umap") if a.textured_turf else MAP.with_name("Hole12_Lidar_Polygon.umap") if a.polygon_trees else MAP
    if target.exists():
        p.error(target.name+" already exists; archive it explicitly before retrying")
    if comparison and (a.refresh_dem or a.project or not MAP.is_file()):
        p.error("Comparison requires an existing LiDAR map, without a DEM refresh or project override")
    lidar_hash=sha256(MAP) if comparison else None
    vegetation=TURF.parent.parent/"flower_benchmark_v2"/"assets.json" if a.flowers else TURF.parent.parent/"textured_turf_v1"/"assets.json" if a.textured_turf else TURF.parent.parent/"polygon_v1"/"assets.json" if a.polygon_trees else TURF
    if not all((BASE/name).is_file() for name in ("course.json","hole-osm.json","osm-source.json")):
        p.error("Missing original course data or cached OSM geometry; baseline setup required")
    baseline_hash=sha256(BASEMAP)
    STATE.mkdir(parents=True,exist_ok=True)
    lock=STATE/"lock"
    try:
        lock.mkdir()
    except FileExistsError:
        p.error("Setup already running or stale lock; check data/setup/lock")
    stamp=datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    marker=STATE/(stamp+"-lidar.complete")
    logfile=STATE/(stamp+"-lidar.log")
    env=os.environ.copy()
    # Deliberately use separate data paths and material/grass versions.
    for k in ("UNREAL_BUNKER_DEPTH","UNREAL_WATER_LEVELS","UNREAL_BRIDGE_CONFIG",
              "AIGOLFER_TREE_MESH","AIGOLFER_BROADLEAF_MESH","AIGOLFER_ROUGH_GRASS_TYPE","AIGOLFER_FAIRWAY_GRASS_TYPE",
              "AIGOLFER_FRINGE_GRASS_MESH","AIGOLFER_FRINGE_GRASS_TYPE","AIGOLFER_GENERATED_FRINGE",
              "AIGOLFER_ROUGH_GRASS_MESH","AIGOLFER_FAIRWAY_GRASS_MESH","AIGOLFER_SKIP_WATER","AIGOLFER_WATER_MATERIAL",
              "AIGOLFER_BRIDGE_MATERIAL","AIGOLFER_BRIDGE_DECK_MATERIAL",
              "AIGOLFER_AZALEA_PINK_MESH","AIGOLFER_AZALEA_WHITE_MESH","AIGOLFER_AZALEA_MAGENTA_MESH"):
        env.pop(k,None)
    env.pop("AIGOLFER_PLANTING_OVERRIDE",None)
    if a.flowers:
        env["AIGOLFER_PLANTING_OVERRIDE"]=str(DETAIL/"planting-bloom-v2.json")
    env.update(PYTHON_BIN=sys.executable,PYTHONUNBUFFERED="1",
        HOLE12_DATA_DIR=str(DETAIL),UNREAL_HOLE12_DATA_DIR=str(EXPORT),
        UNREAL_LANDSCAPE_SIZE="1009",UNREAL_ART_DIRECTION="1",
        UNREAL_REBUILD_SURFACES="0",UNREAL_REFINE_WATER="1",UNREAL_WATER_SPACING="0.5",
        AIGOLFER_LANDSCAPE_MANIFEST=str(EXPORT/"landscape.json"),
        AIGOLFER_MAP_TARGET="/Game/Maps/"+target.stem,
        AIGOLFER_SETUP_MARKER=str(marker),AIGOLFER_SAFE_LIGHTING="1",
        AIGOLFER_POLYGON_WATER="1",AIGOLFER_BENCHMARK_TURF="1",
        AIGOLFER_TEXTURED_TURF="1" if a.textured_turf or a.flowers else "0",
        AIGOLFER_REQUIRE_FLOWERS="1" if a.flowers else "0",
        AIGOLFER_VEGETATION_MANIFEST=str(vegetation),AIGOLFER_SKIP_GENERATED_TURF="0",
        AIGOLFER_SKIP_AMBIENCE="1")
    env.setdefault("UNREAL_SKIP_BUILD","1")
    try:
        with logfile.open("w",encoding="utf-8") as stream:
            def say(s):
                print(s,flush=True)
                print(s,file=stream,flush=True)
            def run(*args):
                say("\n=== "+repr(args)+" ===")
                with subprocess.Popen(args,cwd=ROOT,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,errors="replace") as proc:
                    for line in proc.stdout:
                        say(line.rstrip("\n"))
                    if proc.wait()!=0:
                        raise RuntimeError("Failed: "+str(args))
            def script(name,*args):
                run(sys.executable,"course-tools/"+name,*args)
            say("LiDAR setup log: "+str(logfile))
            specs=[s.strip() for s in (ROOT/"course-tools/requirements.txt").read_text().splitlines() if s.strip() and not s.startswith("#")]+["shapely==2.1.2"]
            def matches(spec):
                name,want=spec.split("==",1)
                try:
                    return version(name)==want
                except PackageNotFoundError:
                    return False
            if not all(matches(s) for s in specs):
                run(sys.executable,"-m","pip","install",*specs)
            if comparison:
                roles={"rough","fairway","fringe"} if a.textured_turf else {"pine","broadleaf","rough","fairway"}
                marker_value="turf" if a.textured_turf else "polygon"
                play_flag="--textured-turf" if a.textured_turf else "--polygon-trees"
                if a.flowers:
                    roles={"rough","fairway","fringe","azalea_pink","azalea_white","azalea_magenta"}
                    marker_value="flowers"
                    play_flag="--flowers"
                if not valid_dem() or not valid_materials(ROOT/"data/materials"):
                    raise RuntimeError("Existing LiDAR source or materials invalid; comparison inputs will not be rebuilt")
                script("validate_unreal_export.py",str(EXPORT/"landscape.json"))
                if not valid_manifest(vegetation,roles):
                    script("build_azalea_meshes.py" if a.flowers else "build_textured_turf.py" if a.textured_turf else "build_polygon_trees.py")
                if not valid_manifest(vegetation,roles):
                    raise RuntimeError("Invalid comparison vegetation manifest")
                if a.flowers:
                    script("export_azalea_planting.py","--manifest",str(EXPORT/"landscape.json"),
                           "--viewpoint",str(DETAIL/"viewpoint.json"),
                           "--output",env["AIGOLFER_PLANTING_OVERRIDE"])
                if not a.prepare_only:
                    run("bash","scripts/run-unreal-hole12.sh","editor","-unattended","-nosound",
                        "-ExecutePythonScript="+str(ROOT/"unreal/Content/Python/generate_lidar_benchmark.py"))
                    if not target.is_file() or not marker.is_file() or marker.read_text().strip()!=marker_value:
                        raise RuntimeError("Comparison map generation failed; preserve any partial map")
                    say("COMPLETE: bash scripts/setup-hole12.sh --play "+play_flag)
                else:
                    say("Comparison assets prepared; no map created")
                return
            if a.refresh_dem or not valid_dem() or (a.project and json.loads((DETAIL/"provenance.json").read_text())["project"]!=a.project):
                script("acquire_lidar_hole12.py",*(["--project",a.project] if a.project else []))
            else:
                say("Using verified cached original 1 m DEM")
            if not valid_dem():
                raise RuntimeError("Original DEM validation failed")
            # Always re-rasterize cached geometry in the new DEM coordinate frame.
            script("build_osm_scenery.py","--course",str(DETAIL/"course.json"),"--output-dir",str(DETAIL),
                "--osm-json",str(BASE/"osm-source.json"),"--surface-spacing","0.5")
            if (BASE/"bridge-config.json").is_file():
                shutil.copy2(BASE/"bridge-config.json",DETAIL/"bridge-config.json")
            if not valid_materials(ROOT/"data/materials"):
                script("fetch_materials.py","--stone")
                if not valid_materials(ROOT/"data/materials"):
                    raise RuntimeError("Material cache incomplete or invalid")
            if not valid_manifest(TURF,{"rough","fairway"}):
                script("build_benchmark_turf.py")
            run("bash","scripts/prepare-unreal-hole12.sh")
            script("validate_unreal_export.py",str(EXPORT/"landscape.json"))
            script("export_smooth_water.py","--manifest",str(EXPORT/"landscape.json"),"--features",str(DETAIL/"features.geojson"))
            original=json.loads((BASE/"course.json").read_text())
            new=json.loads((DETAIL/"course.json").read_text())
            say(f"Baseline sample spacing: {original['spacing_m']} m (source resolution may be coarser); original LiDAR DEM spacing: {new['spacing_m']} m; UE grid: 1009 x 1009")
            if not a.prepare_only:
                run("bash","scripts/run-unreal-hole12.sh","editor","-unattended","-nosound",
                    "-ExecutePythonScript="+str(ROOT/"unreal/Content/Python/generate_lidar_benchmark.py"))
                if not MAP.is_file() or not marker.is_file() or marker.read_text().strip()!="lidar":
                    raise RuntimeError("LiDAR editor generation did not complete; preserve and inspect any partial benchmark map")
                say("COMPLETE: bash scripts/setup-hole12.sh --play --lidar")
            else:
                say("LiDAR data prepared; no Unreal map created")
    except Exception as exc:
        print(f"LiDAR benchmark failed: {exc}\nLog: {logfile}",file=sys.stderr)
        raise SystemExit(1)
    finally:
        lock.rmdir()
        if lidar_hash is not None and sha256(MAP)!=lidar_hash:
            raise RuntimeError("Existing LiDAR map unexpectedly changed")
        if sha256(BASEMAP)!=baseline_hash:
            raise RuntimeError("Baseline map unexpectedly changed; inspect before continuing")

if __name__=="__main__":
    main()
