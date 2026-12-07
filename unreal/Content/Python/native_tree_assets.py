"""Use locally installed, artist-authored Unreal trees without modifying assets.

Auto-discovery is deliberately limited to named pine and broadleaf static meshes.
An optional local JSON manifest can explicitly select the desired variants.
"""
import json
import os
from pathlib import Path
import re
import runpy
import unreal

ROLES=("pine","broadleaf")
ROOT=Path(unreal.Paths.project_dir()).resolve().parent
CONFIG=ROOT/"data/vegetation/native-trees.json"
GENERATED="/Game/AIGolfer/"
PREFIX="AI Golfer - native "
TAG="AIGolferNativeTree"
EXCLUDED=re.compile(r"dead|leafless|stump|log(?:_|$)|branch|twig|sapling|seedling|billboard|impostor|collision|nanite|winter|snow|lod[1-9]|foliagetype",re.I)
BROAD=re.compile(r"maple|oak|alder|beech|broadleaf",re.I)
PINE=re.compile(r"pine|pinus",re.I)

def identify(path):
    name=path.rsplit("/",1)[-1].split(".")[0]
    if EXCLUDED.search(name):
        return None
    if PINE.search(name):
        return "pine"
    if BROAD.search(name):
        return "broadleaf"
    return None

def approved_root():
    root=os.environ.get("AIGOLFER_NATIVE_TREE_ROOT","/Game").rstrip("/")
    if root!="/Game" and not root.startswith("/Game/"):
        raise RuntimeError("AIGOLFER_NATIVE_TREE_ROOT must be an Unreal /Game content folder")
    if root.startswith(GENERATED.rstrip("/")):
        raise RuntimeError("Choose a third-party asset folder, not generated AIGolfer content")
    return root

def inspect(path,role,explicit=False):
    mesh=unreal.EditorAssetLibrary.load_asset(path)
    if not isinstance(mesh,unreal.StaticMesh):
        return None
    triangle_count=unreal.GolfLandscapeLibrary.count_mesh_triangles(mesh,0)
    editor=unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
    lods=editor.get_lod_count(mesh)
    # Conservative non-Nanite budget on M1. A large mesh needs authored LODs.
    if not (0<triangle_count<=100000 and lods>=1) or (triangle_count>30000 and lods<3):
        unreal.log_warning(f"Skipping {path}: {triangle_count} triangles, {lods} LODs (Mac budget)")
        return None
    if len(mesh.get_editor_property("static_materials"))<1:
        return None
    unreal.log(f"Native candidate {role}: {path}; {triangle_count:,} triangles, {lods} LODs")
    return (mesh,triangle_count,lods,path)

def select():
    root=approved_root()
    explicit=CONFIG.is_file()
    paths={role:[] for role in ROLES}
    if explicit:
        doc=json.loads(CONFIG.read_text())
        if doc.get("schema_version")!=1:
            raise RuntimeError("Invalid native tree manifest schema")
        for role in ROLES:
            vals=doc["roles"][role]
            if not isinstance(vals,list) or not 1<=len(vals)<=8 or len(set(vals))!=len(vals):
                raise RuntimeError("Expected 1-8 unique native tree asset paths for "+role)
            for p in vals:
                if not isinstance(p,str) or not p.startswith("/Game/") or p.startswith(GENERATED):
                    raise RuntimeError("Native tree paths must refer to locally installed third-party assets")
            paths[role]=vals
    else:
        registry=unreal.AssetRegistryHelpers.get_asset_registry()
        registry.wait_for_completion()
        inventory=[]
        for data in registry.get_assets_by_path(root,recursive=True) or []:
            if str(data.asset_class_path.asset_name)!="StaticMesh":
                continue
            p=str(data.package_name)
            if not p.startswith("/Game/") or p.startswith(GENERATED):
                continue
            inventory.append(p)
            role=identify(p)
            if role:
                paths[role].append(p)
        report=ROOT/"data/setup/native-tree-inventory.txt"
        report.parent.mkdir(parents=True,exist_ok=True)
        report.write_text("\n".join(sorted(inventory))+"\n")
        unreal.log(f"Native discovery: {len(inventory)} third-party static meshes, {len(paths['pine'])} pine and {len(paths['broadleaf'])} broadleaf name matches; inventory: {report}")
        for role in ROLES:
            paths[role].sort()
    selected={}
    for role in ROLES:
        candidates=[]
        for p in paths[role]:
            result=inspect(p,role,explicit)
            if result:
                candidates.append(result)
            elif explicit:
                raise RuntimeError("Configured tree could not be used: "+p)
        if not candidates:
            raise RuntimeError("No suitable native "+role+" meshes found. Install the recommended Fab packs or set exact asset paths in "+str(CONFIG))
        # Prefer native LODs, then lower vertex cost. Retain user order for explicit selection.
        if not explicit:
            candidates.sort(key=lambda v:(v[2]<3,v[1]>30000,v[1],v[3]))
            candidates=candidates[:4]
        selected[role]=[v[0] for v in candidates]
        for v in candidates:
            unreal.log(f"Selected native {role}: {v[3]}")
    return selected

def place(landscape,manifest_path,selected,label_prefix=PREFIX,pine_dominant=False):
    manifest_path=Path(manifest_path)
    m=json.loads(manifest_path.read_text())
    center,extent=landscape.get_actor_bounds(False)
    expected=m["extent_cm"]
    if abs(2*extent.x-expected[0])>max(200,expected[0]*.01) or abs(2*extent.y-expected[1])>max(200,expected[1]*.01):
        raise RuntimeError("Landscape bounds do not match existing export")
    origin_z=landscape.get_actor_location().z
    records=[]
    for key in ("trees","planting"):
        if m.get(key):
            records.extend(json.loads((manifest_path.parent/m[key]).read_text()))
    policy=None
    if pine_dominant:
        if m.get("course_id") not in ("augusta-front-nine","augusta-back-nine"):
            raise RuntimeError("Pine-dominant placement requires an Augusta nine-hole export")
        policy=runpy.run_path(str(Path(__file__).with_name("augusta_woodland.py")))
        records=list(policy["pine_dominant"](records))
    added=[]
    actor_system=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    try:
        for role in selected:
            if role not in ROLES or not selected[role]:
                raise RuntimeError("No valid tree variants for "+role)
            items=[t for t in records if t.get("role","pine")==role]
            if not items and pine_dominant and role=="broadleaf":
                continue
            if not items:
                raise RuntimeError("No mapped placements for "+role)
            variants=selected[role]
            for index,mesh in enumerate(variants):
                group=items[index::len(variants)]
                if not group:
                    continue
                positions=[unreal.Vector(t["location_cm"][0]+center.x,t["location_cm"][1]+center.y,t["location_cm"][2]+origin_z) for t in group]
                augusta_pine="/augusta_pine_v" in mesh.get_path_name()
                heights=[float(t["height_cm"]) for t in group]
                if augusta_pine:
                    # The nine-hole OSM/procedural heights are estimates, not survey
                    # measurements. Lift those same placements into a mature stand.
                    if policy is None:
                        policy=runpy.run_path(str(Path(__file__).with_name("augusta_woodland.py")))
                    mixed_age="/augusta_pine_v4_spray_" in mesh.get_path_name()
                    heights=[policy["pine_height_cm"](item,mixed_age) for item in group]
                label=label_prefix+role+" "+str(index+1)
                if augusta_pine:
                    actor=unreal.GolfLandscapeLibrary.place_trees(mesh,positions,heights,label,65000.,True)
                else:
                    actor=unreal.GolfLandscapeLibrary.place_trees(mesh,positions,heights,label,65000.)
                if not actor:
                    raise RuntimeError("Could not place native tree variant "+mesh.get_name())
                added.append(actor)
                actor.set_editor_property("tags",[unreal.Name(TAG)])
                unreal.log(f"Placed {len(group)} native {role}: {mesh.get_name()}")
    except Exception:
        for actor in added:
            actor_system.destroy_actor(actor)
        raise
    return added

def generated_old(a):
    label=a.get_actor_label()
    if label.startswith(PREFIX) and any(str(t)==TAG for t in a.get_editor_property("tags")):
        return True
    if label not in ("AI Golfer - pine","AI Golfer - broadleaf"):
        return False
    role=label.removeprefix("AI Golfer - ")
    component=a.get_component_by_class(unreal.HierarchicalInstancedStaticMeshComponent)
    mesh=component.get_editor_property("static_mesh") if component else None
    p=mesh.get_path_name() if mesh else ""
    return p.startswith(("/Game/AIGolfer/Vegetation/Preview/"+role+"/",
        "/Game/AIGolfer/Vegetation/"+role+"/realistic_v1/",
        "/Game/AIGolfer/Vegetation/"+role+"/canopy_v2/"))
